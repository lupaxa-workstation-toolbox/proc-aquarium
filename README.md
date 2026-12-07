<p align="center">
  <a href="https://github.com/lupaxa-workstation-toolbox">
    <img src="https://raw.githubusercontent.com/the-lupaxa-project/brand-assets/master/logos/organisations/workstation-toolbox/readme-logo.png" alt="Workstation Toolbox" />
  </a>
</p>

<h1 align="center">Proc Aquarium</h1>

Proc Aquarium is a desktop process monitor. Each process is a pictured sea animal, so a busy or oversized process is easy to spot.

The package is `lupaxa-proc-aquarium`. The command is `proc-aquarium`.

## What it Does

- Draws up to `--max-fish` processes. The default is 80. Which Processes, below, says how those seats are filled. The rest are counted on the bar. A process already shown stays until it exits.
- Picks the animal from the process's own memory, not from its rank in the tank. Thirty small processes are thirty seahorses. CPU sets how fast that animal swims.
- Puts a red glow behind a process over the CPU or memory threshold. Those thresholds are separate from the animal bands.
- Swims every animal toward the left, the way it faces, and uses the full height of the window. Zombies drift belly-up near the top.
- Keeps child processes near their parent.
- Scatters the animals already running when the window opens. New ones enter from the right, and finished ones leave.
- Shows how many processes are running on a bar under the tank and above the process card.
- Click an animal, or move to it with the arrow keys, to open its name, PID, user, status, CPU, memory, and uptime.
- Pauses sampling, and asks before ending a process.

> **Note:** This is a glanceable view. It does not replace htop, and it does not monitor remote machines.

## Animals

| Animal    | Memory                |
| --------- | --------------------- |
| Seahorse  | up to 100 MiB         |
| Goldfish  | over 100 to 200 MiB   |
| Starfish  | over 200 to 300 MiB   |
| Clownfish | over 300 to 400 MiB   |
| Tang      | over 400 to 500 MiB   |
| Jellyfish | over 500 to 600 MiB   |
| Puffer    | over 600 to 700 MiB   |
| Turtle    | over 700 to 850 MiB   |
| Octopus   | over 850 MiB to 1 GiB |
| Shark     | above 1 GiB           |

These are the default upper bounds, in MiB. Change any of them with `--seahorse-mb` through `--octopus-mb`, or with the matching `seahorse_mb` through `octopus_mb` keys in the config file.
A flag wins over the file. Each bound has to be greater than the one before it. A shark is anything above the octopus bound.

A starfish crawls. A shark is quick. The picture follows the current memory, so a process that grows changes animal.

## Which Processes

Hidden names are left out first. `--hide` takes a glob, and `hide` in the config file does the same.

The first sample fills `--max-fish` seats. A process can take only one seat. Everything else is counted on the bar and is not drawn.

`both` is the default. Empty seats alternate between the hottest CPU and the largest memory. Out of 40, 80, or 120 seats that is an even split. An odd count gives the extra seat to CPU.

`cpu` fills every empty seat with the hottest CPU. `memory` fills every empty seat with the largest memory.

A tie on CPU goes to the larger memory, then the higher PID. A tie on memory goes to the higher CPU, then the higher PID.

A process that is already drawn keeps its seat until it exits. An empty seat takes the next turn of the same rule.
The picture is still that process's own memory band, so a `cpu` tank can be full of seahorses when the busy processes are small.

Set this with `--select` or with `select` in the config file.

## Requirements

- Python 3.11 or newer
- macOS or Linux

## Install

```bash
pip install lupaxa-proc-aquarium
```

From a checkout:

```bash
make init
make python-install-dev
```

## Quick Start

```bash
proc-aquarium
```

That opens the window. It refreshes about once a second and samples CPU without a blocking delay.

## Options

| Argument             | Default | Description                                                     |
| -------------------- | ------- | --------------------------------------------------------------- |
| `--cpu-threshold`    | 50      | CPU percent that puts a glow behind an animal                   |
| `--memory-threshold` | 512     | Memory, in MiB, that puts a glow behind an animal               |
| `--refresh`          | 1       | Seconds between samples                                         |
| `--theme`            | reef    | `reef`, `dusk`, or `mono`                                       |
| `--max-fish`         | 80      | How many processes to draw. The rest are only counted           |
| `--select`           | both    | How empty seats are filled: `both`, `cpu`, or `memory`          |
| `--hide`             |         | Glob of process names to leave out. Repeat the flag             |
| `--seahorse-mb`      | 100     | Upper MiB for a seahorse. The next animal starts above this     |
| `--goldfish-mb`      | 200     | Upper MiB for a goldfish                                        |
| `--starfish-mb`      | 300     | Upper MiB for a starfish                                        |
| `--clownfish-mb`     | 400     | Upper MiB for a clownfish                                       |
| `--tang-mb`          | 500     | Upper MiB for a tang                                            |
| `--jellyfish-mb`     | 600     | Upper MiB for a jellyfish                                       |
| `--puffer-mb`        | 700     | Upper MiB for a puffer                                          |
| `--turtle-mb`        | 850     | Upper MiB for a turtle                                          |
| `--octopus-mb`       | 1024    | Upper MiB for an octopus. Anything above this is a shark        |
| `--config`           |         | TOML file. `~/.config/proc-aquarium/config.toml` when it exists |
| `--version`          |         | Print the version and exit                                      |
| `--help`             |         | Print usage and exit                                            |

## Config File

If `~/.config/proc-aquarium/config.toml` exists, it is read on startup. `--config` points at a different file. Omit a key to keep its default. When a flag and the file both set a value, the flag wins.

The checkout includes [examples/config.toml](examples/config.toml). From that directory:

```bash
mkdir -p ~/.config/proc-aquarium
cp examples/config.toml ~/.config/proc-aquarium/config.toml
```

```toml
# Copy this file to ~/.config/proc-aquarium/config.toml, or pass it with --config.
# Omit a key to keep its default. A command-line flag wins over the file.

# CPU percent that puts a glow behind an animal. From 0 to 100.
cpu_threshold = 50

# Resident memory, in MiB, that puts a glow behind an animal.
memory_threshold_mb = 512

# Seconds between samples.
refresh_seconds = 1

# reef, dusk, or mono. mono draws the photographs in grey.
theme = "reef"

# How many processes to draw. The rest are only counted.
max_fish = 80

# Which processes fill empty seats: both, cpu, or memory.
# both rotates the hottest CPU and the largest memory.
# cpu keeps the hottest CPU. memory keeps the largest memory.
select = "both"

# Process names to leave out of the tank. A string or a list. Globs are allowed.
hide = ["kernel_task"]

# Upper memory bound for each animal, in MiB, in this order.
# Each bound must be greater than the one before it.
# A shark is anything above octopus_mb.
seahorse_mb = 100
goldfish_mb = 200
starfish_mb = 300
clownfish_mb = 400
tang_mb = 500
jellyfish_mb = 600
puffer_mb = 700
turtle_mb = 850
octopus_mb = 1024
```

`hide` is a string or a list of strings. `theme` is `reef`, `dusk`, or `mono`. `select` is `both`, `cpu`, or `memory`.

## Controls

| Key       | Action                                         |
| --------- | ---------------------------------------------- |
| Up / Down | Select the previous or next animal             |
| Mouse     | Show the process for the animal you click      |
| `p`       | Pause or resume sampling                       |
| `k`       | End the selected process, after a confirmation |
| `q`       | Quit                                           |

## Themes

`reef` is a blue-green tank. `dusk` is purple. `mono` draws the photographs in grey.

<a href="https://github.com/the-lupaxa-project">
  <img src="https://raw.githubusercontent.com/the-lupaxa-project/brand-assets/master/logos/components/footer-for-child-orgs.svg" alt="The Lupaxa Project Footer" width="100%" />
</a>
