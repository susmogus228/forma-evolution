# FORMA in four frames

[Run locally](../README.md) · [Experiment notes](experiment.md) · [Инструкция на русском](../README.ru.md)

All four captures come from the running application. The top-left label identifies the replay. The narrow strip below the track shows the latest saved generation, which can be newer. In the rubber series the archive had reached generation 222 when the earlier trials were reopened.

## 1. Leaving the lane

The generation 14 leader on flat rubber crossed the side boundary after 5.46 s. Its core advanced 3.62 m. None of the 32 entrants finished. The two wheels had enough traction to move the body, but the path curved out of the lane.

[![Generation 14 on the right edge of the lane](images/drift.png)](images/drift.png)

## 2. Crossing the line

By generation 38 the fastest entrant took 8.28 s. Look at **Финиши · поколение 38** in the bottom right for the 14 finishers. The clock stops on the first sampled crossing, so the core can travel a few millimetres past the line.

[![Generation 38 reaching the ten-metre line with 301.5 energy units left](images/finish.png)](images/finish.png)

[View the generation 38 finish without the interface](images/forma.png). This frame inspired the illustrated banner.

## 3. Where the energy went

**Решения и затраты** opens the selected individual's ledger. This body spent 88 units on assembly and 108.80 on mechanical work. The controller flagged possible slip but kept its mode. No reward is attached to switching modes.

[![Assembly decisions and energy costs of the rubber finisher](images/ledger.png)](images/ledger.png)

## 4. A different kind of failure

On concrete the generation 213 leader reached 2.94 m after 4.80 s. It rolled back, regained roughly the same ground and exhausted its energy at 11.86 s. This trial motivated the progress check. [Replay the two genomes](../README.md#reproduce-the-examples) to compare their current scores.

[![A different body on concrete, leaning with its core near the three-metre mark](images/plateau.png)](images/plateau.png)
