"""Desktop aquarium. Each process is a pictured animal."""

from __future__ import annotations

import math
import os
import time
import warnings
from collections.abc import Callable
from pathlib import Path

from lupaxa.proc_aquarium.collect import ProcessSource
from lupaxa.proc_aquarium.config import Settings
from lupaxa.proc_aquarium.fish import CREATURES, Fish, select_visible
from lupaxa.proc_aquarium.motion import Spot, animal_at, arrange, lane_y, scale_spots
from lupaxa.proc_aquarium.report import format_memory, format_uptime, process_count
from lupaxa.proc_aquarium.sample import ProcessSample
from lupaxa.proc_aquarium.session import Session

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
# A real audio driver asks macOS for a latency task policy and prints
# "Task Policy set failed: 4 ((os/kern)) invalid argument". This app is silent.
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_AUDIO_DRIVER"] = "dummy"
warnings.filterwarnings("ignore", message=r"pkg_resources is deprecated", category=UserWarning)

import pygame  # noqa: E402

ASSETS = Path(__file__).resolve().parent / "assets"
PANEL = 156
WINDOW = (1280, 800)

PALETTE = {
    "reef": {
        "top": (8, 72, 108),
        "bottom": (3, 22, 40),
        "glow": (186, 230, 238),
        "panel": (7, 20, 34),
        "line": (96, 178, 198),
        "text": (236, 246, 250),
        "muted": (154, 190, 202),
        "alert": (255, 96, 96),
        "paused": (242, 196, 96),
    },
    "dusk": {
        "top": (64, 32, 98),
        "bottom": (16, 10, 36),
        "glow": (214, 186, 240),
        "panel": (18, 12, 32),
        "line": (176, 136, 214),
        "text": (246, 238, 252),
        "muted": (190, 168, 210),
        "alert": (255, 120, 140),
        "paused": (242, 196, 96),
    },
    "mono": {
        "top": (52, 56, 62),
        "bottom": (18, 20, 24),
        "glow": (210, 210, 210),
        "panel": (24, 26, 30),
        "line": (128, 132, 138),
        "text": (238, 238, 238),
        "muted": (168, 172, 176),
        "alert": (220, 220, 220),
        "paused": (210, 210, 210),
    },
}


def run(settings: Settings, source: ProcessSource, killer: Callable[[int], None]) -> None:
    """Open the aquarium window and run until it is closed."""
    from lupaxa.proc_aquarium.dock import prepare, show

    prepare()
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_caption("Proc Aquarium")
    screen = pygame.display.set_mode(WINDOW, pygame.RESIZABLE)
    show()
    screen.fill(PALETTE.get(settings.theme, PALETTE["reef"])["top"])
    pygame.display.flip()
    clock = pygame.time.Clock()
    aquarium = _Window(settings, source, killer, screen)
    aquarium.place()
    clock.tick(60)
    running = True
    while running:
        dt = min(clock.tick(60) / 1000, 0.05)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                aquarium.on_event(event)
        aquarium.tick(dt)
        aquarium.draw()
        pygame.display.flip()
    pygame.quit()


class _Window:
    """One window: water, animals, and the process card."""

    def __init__(self, settings: Settings, source: ProcessSource, killer: Callable[[int], None], screen: pygame.Surface) -> None:
        self.settings = settings
        self.source = source
        self.killer = killer
        self.screen = screen
        self.session = Session()
        self.samples: tuple[ProcessSample, ...] = ()
        self.fish: tuple[Fish, ...] = ()
        self.total = 0
        self.spots: dict[int, Spot] = {}
        self.placed_width = 0
        self.postures: dict[int, str] = {}
        self.cast: frozenset[int] = frozenset()
        self.since_sample = 0.0
        self.clock = 0.0
        self.gradient: pygame.Surface | None = None
        self.gradient_size = (0, 0)
        self.canvas: pygame.Surface | None = None
        self.seal: pygame.Surface | None = None
        self.cache: dict[tuple[str, str, bool, int], pygame.Surface] = {}
        self.buttons: dict[str, pygame.Rect] = {}
        self._rects: tuple[tuple[int, int, int, int, int], ...] = ()
        self.font = pygame.font.SysFont(["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"], 18)
        self.large = pygame.font.SysFont(["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"], 28, bold=True)
        self.small = pygame.font.SysFont(["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"], 15)
        self.pictures = _load_pictures()
        self._sample()

    def on_event(self, event: pygame.event.Event) -> None:
        """Handle one keyboard or mouse event."""
        if event.type == pygame.KEYDOWN:
            self._key(event.key)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._click(event.pos)
        elif event.type == pygame.VIDEORESIZE:
            self.gradient = None

    def place(self) -> None:
        """Put the opening set somewhere inside the tank before anything swims."""
        width, _height = self.screen.get_size()
        self.spots = arrange({}, self.fish, width, 0.0, lambda item: self._sprite(item).get_width(), inside=True)
        self.placed_width = width

    def tick(self, dt: float) -> None:
        """Sample on the refresh interval and swim the animals."""
        self.clock += dt
        if not self.session.paused:
            self.since_sample += dt
            if self.since_sample >= self.settings.refresh_seconds:
                self.since_sample = 0.0
                self._sample()
        width, _height = self.screen.get_size()
        self.spots = scale_spots(self.spots, self.placed_width, width)
        self.placed_width = width
        self.spots = arrange(self.spots, self.fish, width, dt, lambda item: self._sprite(item).get_width())

    def draw(self) -> None:
        """Paint the water, the animals, and the card."""
        colours = _colours(self.settings)
        width, height = self.screen.get_size()
        canvas = self._opaque_canvas(width, height)
        water_height = max(120, height - PANEL)
        self._water(canvas, colours, width, water_height)
        rects: list[tuple[int, int, int, int, int]] = []
        ordered = sorted(self.fish, key=lambda item: self.spots[item.sample.pid].depth if item.sample.pid in self.spots else 0)
        for item in ordered:
            spot = self.spots.get(item.sample.pid)
            if spot is None:
                continue
            sprite = self._sprite(item)
            y = lane_y(spot.depth, water_height, sprite.get_height())
            bob = int(6 * math.sin(self.clock * 1.4 + item.sample.pid))
            y = max(0, min(water_height - sprite.get_height(), y + bob))
            x = int(spot.x)
            if item.glowing:
                halo = sprite.get_rect(topleft=(x, y)).inflate(28, 18)
                glow = pygame.Surface(halo.size, pygame.SRCALPHA)
                pygame.draw.ellipse(glow, (*colours["alert"], 70), glow.get_rect())
                canvas.blit(glow, halo.topleft)
            shadow = pygame.Surface((sprite.get_width(), 18), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (0, 0, 0, 55), shadow.get_rect())
            canvas.blit(shadow, (x, y + sprite.get_height() - 8))
            canvas.blit(sprite, (x, y))
            if item.sample.pid == self.session.selected_pid:
                ring = sprite.get_rect(topleft=(x, y)).inflate(10, 10)
                pygame.draw.rect(canvas, colours["glow"], ring, width=2, border_radius=16)
            rects.append((item.sample.pid, x, y, sprite.get_width(), sprite.get_height()))
        self._rects = tuple(rects)
        self._card(canvas, colours, width, height)
        self._seal(canvas)
        self.screen.blit(canvas, (0, 0))

    def _key(self, key: int) -> None:
        if key in {pygame.K_q, pygame.K_ESCAPE} and not self.session.confirming:
            pygame.event.post(pygame.event.Event(pygame.QUIT))
            return
        if key == pygame.K_ESCAPE and self.session.confirming:
            self.session.cancel_kill()
        elif key == pygame.K_p:
            self.session.toggle_pause()
        elif key == pygame.K_k:
            self.session.ask_kill()
        elif key == pygame.K_y and self.session.confirming:
            self._confirmed()
        elif key == pygame.K_n and self.session.confirming:
            self.session.cancel_kill()
        elif key in {pygame.K_UP, pygame.K_DOWN}:
            self._move(-1 if key == pygame.K_UP else 1)

    def _click(self, pos: tuple[int, int]) -> None:
        if self.session.confirming:
            if self.buttons.get("yes") and self.buttons["yes"].collidepoint(pos):
                self._confirmed()
            elif self.buttons.get("no") and self.buttons["no"].collidepoint(pos):
                self.session.cancel_kill()
            return
        pid = animal_at(self._rects, pos[0], pos[1])
        if pid is None:
            return
        sprite_hit = self._opaque(pid, pos)
        if sprite_hit:
            self.session.select(pid)

    def _opaque(self, pid: int, pos: tuple[int, int]) -> bool:
        for item_pid, left, top, _width, _height in self._rects:
            if item_pid != pid:
                continue
            fish = next(item for item in self.fish if item.sample.pid == pid)
            sprite = self._sprite(fish)
            local = (pos[0] - left, pos[1] - top)
            if 0 <= local[0] < sprite.get_width() and 0 <= local[1] < sprite.get_height():
                return bool(sprite.get_at(local).a > 24)
        return False

    def _move(self, step: int) -> None:
        if not self.fish:
            return
        pids = [item.sample.pid for item in self.fish]
        index = pids.index(self.session.selected_pid) if self.session.selected_pid in pids else 0
        self.session.select(pids[(index + step) % len(pids)])

    def _confirmed(self) -> None:
        try:
            self.session.confirm_kill(self.killer)
        except (OSError, ProcessLookupError, PermissionError, RuntimeError) as exc:
            self.session.status = str(exc)
            self.session.confirming = False

    def _sample(self) -> None:
        try:
            fresh = self.source.snapshot()
        except (OSError, RuntimeError) as exc:
            self.session.status = str(exc)
            return
        self.samples = fresh
        self.total = len(fresh)
        fish, _plankton = select_visible(fresh, self.settings, keep=self.cast, latched_posture=self.postures)
        self.fish = fish
        self.cast = frozenset(item.sample.pid for item in fish)
        self.postures = {item.sample.pid: item.posture for item in fish}
        alive = {sample.pid for sample in fresh}
        self.spots = {pid: spot for pid, spot in self.spots.items() if pid in self.cast and pid in alive}

    def _sprite(self, fish: Fish) -> pygame.Surface:
        grey = self.settings.theme == "mono"
        water_h = max(120, self.screen.get_height() - PANEL)
        key = (fish.creature, fish.posture, grey, water_h)
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        picture = self.pictures[fish.creature]
        if fish.posture == "zombie":
            picture = pygame.transform.flip(picture, False, True)
        if grey:
            picture = _grey(picture)
        longest = max(picture.get_width(), picture.get_height(), 1)
        factor = max(12, int(fish.scale * water_h)) / longest
        target = (max(1, int(picture.get_width() * factor)), max(1, int(picture.get_height() * factor)))
        scaled = pygame.transform.smoothscale(picture, target)
        self.cache[key] = scaled
        return scaled

    def _opaque_canvas(self, width: int, height: int) -> pygame.Surface:
        if self.canvas is None or self.canvas.get_size() != (width, height):
            self.canvas = pygame.Surface((width, height)).convert()
        return self.canvas

    def _seal(self, canvas: pygame.Surface) -> None:
        """Keep transparent picture pixels from punching black holes in the window."""
        if self.seal is None or self.seal.get_size() != canvas.get_size():
            seal = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
            seal.fill((0, 0, 0, 255))
            self.seal = seal
        canvas.blit(self.seal, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    def _water(self, target: pygame.Surface, colours: dict[str, tuple[int, int, int]], width: int, height: int) -> None:
        if self.gradient is None or self.gradient_size != (width, height):
            self.gradient = _gradient((width, height), colours["top"], colours["bottom"])
            light = pygame.Surface((width, height), pygame.SRCALPHA)
            pygame.draw.ellipse(light, (*colours["glow"], 28), (-width // 5, -height // 3, int(width * 1.4), int(height * 0.7)))
            self.gradient.blit(light, (0, 0))
            self.gradient_size = (width, height)
        target.blit(self.gradient, (0, 0))

    def _card(self, target: pygame.Surface, colours: dict[str, tuple[int, int, int]], width: int, height: int) -> None:
        panel = pygame.Rect(0, height - PANEL, width, PANEL)
        pygame.draw.rect(target, colours["panel"], panel)
        pygame.draw.line(target, colours["line"], (0, panel.top), (width, panel.top), width=2)
        count = process_count(len(self.fish), self.total)
        if self.session.status:
            count = f"{count}    {self.session.status}"
        target.blit(self.small.render(count, True, colours["line"]), (28, panel.top + 16))
        selected = next((item for item in self.fish if item.sample.pid == self.session.selected_pid), None)
        if selected is None:
            target.blit(self.large.render("Click an animal to see its process.", True, colours["text"]), (28, panel.top + 52))
        else:
            sample = selected.sample
            target.blit(self.large.render(_clip(self.large, sample.name, width - 80), True, colours["text"]), (28, panel.top + 46))
            detail = f"PID {sample.pid}    {sample.username or 'unknown'}    {sample.status}    {selected.creature}"
            target.blit(self.font.render(detail, True, colours["muted"]), (28, panel.top + 86))
            stats = f"CPU {sample.cpu_percent:.1f}%    {format_memory(sample.memory_bytes)}    up {format_uptime(sample.uptime(time.time()))}"
            target.blit(self.font.render(_clip(self.font, stats, width - 80), True, colours["text"]), (28, panel.top + 114))
        if self.session.confirming and selected is not None:
            self._confirm(target, colours, width, height, selected)

    def _confirm(self, target: pygame.Surface, colours: dict[str, tuple[int, int, int]], width: int, height: int, fish: Fish) -> None:
        shade = pygame.Surface((width, height), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 120))
        target.blit(shade, (0, 0))
        card = pygame.Rect(0, 0, 520, 180)
        card.center = (width // 2, height // 2)
        pygame.draw.rect(target, colours["panel"], card, border_radius=16)
        pygame.draw.rect(target, colours["line"], card, width=2, border_radius=16)
        title = f"End {fish.sample.name}?"
        target.blit(self.large.render(_clip(self.large, title, 460), True, colours["text"]), (card.x + 28, card.y + 28))
        target.blit(self.font.render("This stops the process. y confirms, n cancels.", True, colours["muted"]), (card.x + 28, card.y + 72))
        yes = pygame.Rect(card.right - 160, card.bottom - 58, 128, 36)
        no = pygame.Rect(card.right - 304, card.bottom - 58, 128, 36)
        pygame.draw.rect(target, colours["alert"], yes, border_radius=8)
        pygame.draw.rect(target, colours["line"], no, width=2, border_radius=8)
        target.blit(self.font.render("End", True, (255, 255, 255)), (yes.x + 44, yes.y + 8))
        target.blit(self.font.render("Cancel", True, colours["text"]), (no.x + 32, no.y + 8))
        self.buttons = {"yes": yes, "no": no}


def _load_pictures() -> dict[str, pygame.Surface]:
    pictures: dict[str, pygame.Surface] = {}
    for creature in CREATURES:
        path = ASSETS / f"{creature.name}.png"
        if not path.is_file():
            raise SystemExit(f"proc-aquarium: error: missing picture {path}")
        pictures[creature.name] = pygame.image.load(path).convert_alpha()
    return pictures


def _colours(settings: Settings) -> dict[str, tuple[int, int, int]]:
    if settings.theme == "mono":
        return PALETTE["mono"]
    return PALETTE.get(settings.theme, PALETTE["reef"])


def _gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> pygame.Surface:
    width, height = size
    surface = pygame.Surface(size)
    for row in range(height):
        blend = row / max(1, height - 1)
        colour = tuple(int(top[channel] + (bottom[channel] - top[channel]) * blend) for channel in range(3))
        pygame.draw.line(surface, colour, (0, row), (width, row))
    return surface


def _grey(picture: pygame.Surface) -> pygame.Surface:
    result = picture.copy()
    width, height = result.get_size()
    for y in range(height):
        for x in range(width):
            red, green, blue, alpha = result.get_at((x, y))
            tone = (red * 30 + green * 59 + blue * 11) // 100
            result.set_at((x, y), (tone, tone, tone, alpha))
    return result


def _clip(font: pygame.font.Font, text: str, width: int) -> str:
    if font.size(text)[0] <= width:
        return text
    trimmed = text
    while trimmed and font.size(trimmed + "…")[0] > width:
        trimmed = trimmed[:-1]
    return trimmed + "…"
