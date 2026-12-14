# What changes when a creature stops making progress?

[Back to FORMA](../README.md) · [Application walkthrough](gallery.md)

## The question

A creature may spend its entire energy budget rolling away from a point and returning to it. How should selection distinguish that loop from a useful retreat before a climb? FORMA records motion along the track independently of the creature's own sensors.

## Two recorded individuals

These observations came from earlier 10 m trials with population seed 41. The checked-in JSON files hold individual genomes and measured outputs. They contain no saved user sessions. Run `python engine/reproduce.py` from the root with the project environment active. It reconstructs each body, reruns its physics and checks the outcome, pose connections and energy balance.

| Surface | Generation | Stop reason | Final x | Time | Energy left | Current penalty |
|---|---:|---|---:|---:|---:|---:|
| [Flat rubber](../engine/examples/rubber.json) | 38 | Finish | 10.012 m | 8.28 s | 301.51 | 0 |
| [Flat concrete](../engine/examples/concrete.json) | 213 | Energy exhausted | 2.949 m | 11.86 s | 0.02 | 0.6168 |

The rubber series first finished in generation 18, in 10.56 s. In generation 38, 14 of 32 finished. The concrete leader retained the same genome from generation 35 through 213. The concrete replay gives 5.12 chargeable seconds and reduces the score from 3.0329 to 2.4161. Its energy bill stays the same.

These are selected cases with different bodies. They demonstrate one success and one failure. A fair test of the new scoring rule would pair multiple independent populations by seed, keep the terrain, budget and evaluation count fixed, and compare finish rate, time to first finish and final best time. Those comparisons remain open.

## What is inherited

A genome contains numerical preferences for module types, orientation, branching, symmetry and actuator control. A sampling seed affects which proposals the builder considers. Every trial assembles a body from the core. Joint state, local controller history and energy left by a parent are discarded.

A trial has a 560-unit energy budget. Assembly, upkeep, control, sensing, mechanical work and growth have separate costs. [The catalog](../engine/logic/parts.json) includes 44 entries, counting three beam lengths separately. Some service modules have a mass and upkeep cost but no active ecosystem function in a solitary trial. Collision and inertia calculations use [simplified solids](../engine/hulls.py).

## What the race measures

- The core must reach x ≥ 10 m while staying inside |y| ≤ 1 m. The trial ends after 20 seconds, a side exit, a retreat beyond x = −2 m or an energy failure.
- MuJoCo advances in 2.5 ms steps. The evaluation interval is 20 ms. Local control considers feedback every 0.5 s. Actual x and the goal stay outside the controller.
- A finish scores 100 minus elapsed seconds. A seeded draw breaks ties at the same sampled time. A stall fee cannot overturn the order of finishers.
- For unfinished trials, [race_score](../engine/selection.py) combines end position, peak position, the time of that peak and lateral drift. Crossing the rear boundary has a separate score.
- [Progress](../engine/progress.py) tracks gains of at least 2 cm. After 2 s without another gain, the charge starts at 0.06 points per second and rises by 0.02 every half-second to 0.14. The total charge is capped at 0.85. Mounting time is exempt. Ending at least 10 cm beyond an episode's prior peak refunds half of that episode's share.

## What changes across generations

The engine preserves one unmodified child per selected parent. Ordinarily each of four parents accounts for eight slots. The plateau counter follows the best race score before the stall charge. An improvement must exceed 0.001 points to reset it.

| Generations without improvement | Change in the next cohort |
|---:|---|
| 5 | Broader mutations for some descendants. |
| 15 | Competing families get priority among alternatives. Where there is competition, the leading family shares four slots. |
| 30 | Eight new founders enter the population of 32. This repeats every 15 further generations of stagnation. |

The historical best genome remains in the checkpoint. A change of assembly seed starts a new design branch while preserving the parent link. [Archive](../engine/archive.py) saves the cohort, scores, parent links, random state and selection plan in a single SQLite transaction.

## Verification

Run the following from the repository root in an activated environment.

```shell
python engine/reproduce.py
python -m unittest discover -s engine/tests -p "test_*.py"
python engine/tests/hull_test.py
python engine/tests/verify_trials.py
python engine/tests/resume.py
```

- The 23 unit tests cover control reactions, contact, energy, distance, ties, stalled progress and offspring quotas. [One steering control](../engine/examples/steering-control.json) fixes the steering input to isolate the distance trigger. It does not enter selection.
- The geometry check exercises 44 module entries and 54 simulated bodies.
- The replay check covers the **historical 2 m pilot** in [runs](../engine/runs) and [proof](../engine/proof). It covers nine settings, 30 generations each and 32 positions per generation. Identical genomes can recur. The 8,640 positions are not independent runs.
- The restart test uses a temporary database, deliberately submits a conflicting request and checks all 32 offspring, ledgers and results after restart. A logged HTTP 409 is expected in this test.

The pilot used an earlier scoring rule. Starting a new series from seed 41 with the current code can produce different descendants. Physics replay can also vary with platform or numerical libraries. Use the pinned versions when comparing the captured results.
