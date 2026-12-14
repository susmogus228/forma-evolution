[![FORMA. A wheel lines up with the drive hub of a modular robot](docs/images/forma-banner.png)](docs/gallery.md)

# FORMA · Evolution of mechanical creatures

**Can a machine evolve a useful body when every part costs energy?** In FORMA, 32 creatures start each generation with a core and a limited budget. Their genomes influence which modules they attach, where they attach them and how they drive the resulting body. MuJoCo simulates the race. A local Three.js viewer lets you inspect a run, its family history and its energy bill.

[Русская версия](README.ru.md) · [Four screenshots](docs/gallery.md) · [Experiment notes](docs/experiment.md) · [Blender source](blender/README.md)

## Two runs worth comparing

On flat rubber, 14 of 32 creatures finished in generation 38. The leader covered 10 m in **8.28 seconds**. On flat concrete, another lineage spent almost seven seconds losing and regaining ground. It exhausted its energy at **2.95 m**.

| Recorded individual | Outcome | Time | Score before → after the stall penalty |
|---|---|---:|---:|
| [Rubber · generation 38](engine/examples/rubber.json) | Crossed the line | 8.28 s | 91.7200 → 91.7200 |
| [Concrete · generation 213](engine/examples/concrete.json) | Energy exhausted | 11.86 s | 3.0329 → 2.4161 |

Both genomes came from runs with seed 41 before the new stall rule. Replaying them checks how the rule scores the same movements. The comparison cannot tell us whether future populations will improve or whether rubber is generally easier.

## Run locally

Tested with Python 3.10 on Windows, MuJoCo 3.17.0, NumPy 2.2.6 and Chrome with WebGL 2. The viewer includes its geometry and Three.js. Blender is optional.

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r engine/requirements.txt
.\.venv\Scripts\python.exe engine/server.py --port 0 --open
```

After installation you can also double-click [Start-Forma.cmd](engine/Start-Forma.cmd). On a POSIX shell use `python3 -m venv .venv` and `.venv/bin/python` for the last two commands. Keep the terminal open. The server listens on the loopback interface.

### First race

The controls are in Russian. A fresh checkout opens a **recorded 2 m pilot**. Select a track and a surface, then start a **new 10 m run**. There is no generation cap.

| Control | What it does |
|---|---|
| **Трасса / Покрытие** | Choose flat, uphill or ridged terrain and concrete, rubber or ice. Try **Ровная / Резина** first. |
| **Новый отбор · 10 м** | Start an independent population. The first result appears after all 32 trials finish. |
| **Пауза отбора / Продолжить отбор** | Finish the active generation, save it and pause, or resume a saved series. |
| **Показать / К лидеру** | Inspect a completed generation or follow the latest leader. |
| **Решения и затраты** | Inspect assembly choices, controller reactions and energy costs. |
| **Серии** | Switch between saved runs and the pilot archive. |

The playback button only pauses the replay. Closing the browser leaves selection running. Pause selection before closing the server. SQLite checkpoints live in `engine/sessions-adaptive/`. Run one writer per data directory.

## Reproduce the examples

These commands use the environment created above. The first one rebuilds the two bodies from their genomes and checks the physical traces and energy balances. It needs no saved database.

```powershell
.\.venv\Scripts\python.exe engine/reproduce.py
.\.venv\Scripts\python.exe -m unittest discover -s engine/tests -p "test_*.py"
```

To run two new generations without a browser and then add one more, use a separate directory. Relative data paths resolve under `engine/`.

```powershell
.\.venv\Scripts\python.exe engine/train.py --data sessions-demo --worlds flat-rubber --seed 41 --steps 2 --workers 2
.\.venv\Scripts\python.exe engine/train.py --data sessions-demo --resume latest --steps 1 --workers 2
.\.venv\Scripts\python.exe engine/server.py --data sessions-demo --port 0 --open
```

## Inside a generation

1. [Assembly](engine/growth.py) scores affordable proposals at available sockets. The catalog has [44 entries](engine/logic/parts.json), including the core and three beam lengths.
2. [Physics](engine/rig.py) and [actuator feedback](engine/adaptive.py) drive a single creature for up to 20 seconds. It can attempt additional construction twice. The controller has no map name, finish coordinates or global position.
3. [Selection](engine/selection.py) ranks finishers by time and evaluates unfinished attempts by progress, drift and [stalls](engine/progress.py). Four parents normally contribute eight offspring each. Prolonged stagnation changes those shares and introduces new founders.
4. [Storage](engine/archive.py) commits a complete generation at once. A requested replay runs the physics again and checks it against the stored result.

[Verification commands and limits](docs/experiment.md) · [Third-party software](THIRD_PARTY.md)

This is a simulation study. Contact shapes approximate the visible models. Some catalog entries only contribute physical and energy costs in a solitary race. No physical robot was tested.
