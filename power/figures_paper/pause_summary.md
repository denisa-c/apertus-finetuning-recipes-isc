# Campaign `paper_pause`

campaign=paper_pause quick=0 node=node002 partition=amd submitted=2026-12-09T17:22:25+01:00

Power of a state: mean of its last 30 s. Each cell: median over the measured repetitions, with the lowest and highest repetition in brackets. Repetition 0 warms the node up and is left out.
Sockets: sum of the four socket sensors. Node: the whole node, from the energy counter of Slurm.

## Power per state (W)

| Experiment | Level | n | Idle | Loaded, no work | Working | Paused | Freed by the pause | Share of working | Idle gap (paused - idle) |
|---|---|---|---|---|---|---|---|---|---|
| x3hold | sockets | 5 | 322 [320 to 369] | 504 [496 to 514] | 995 [994 to 996] | 322 [320 to 323] | 672 [671 to 675] | 67.6 [67.5 to 67.8]% | 0 [-48 to 3] |
| x3hold | node | 5 | 1156 [1086 to 1172] | 1381 [1369 to 1472] | 2013 [2001 to 2044] | 1113 [1062 to 1146] | 918 [859 to 953] | 45.2 [42.9 to 47.3]% | -17 [-94 to 5] |
| x3rate | sockets | 1 | 321 | - | 981 | 382 | 599 | 61.0% | 62 |
| x3rate | node | 1 | 1117 | - | 2000 | 1254 | 746 | 37.3% | 137 |
| x4hold | sockets | 5 | 328 [324 to 369] | 500 [463 to 511] | 953 [950 to 954] | 322 [318 to 325] | 630 [625 to 636] | 66.2 [65.8 to 66.7]% | -6 [-51 to -1] |
| x4hold | node | 5 | 1153 [1127 to 1186] | 1372 [1336 to 1423] | 1922 [1879 to 1972] | 1104 [1054 to 1144] | 825 [735 to 871] | 43.3 [39.1 to 45.2]% | -55 [-100 to -9] |
| x4rate | sockets | 1 | 321 | - | 955 | 388 | 567 | 59.4% | 68 |
| x4rate | node | 1 | 1079 | - | 1968 | 1255 | 713 | 36.2% | 176 |

## How fast (s)

Measured on the sum of the four sockets. From SIGTSTP until 90% of the drop and until within 5 W of the paused level. From SIGCONT until back at 90%. Median over the repetitions, with the range.

| Experiment | n | To 90% of the drop | To within the band | Back to 90% |
|---|---|---|---|---|
| x3hold | 5 | 2.42 [2.33 to 2.45] | 2.64 [2.53 to 9.22] | 0.56 [0.46 to 0.67] |
| x3rate | 1 | 10.93 | 16.53 | 0.33 |
| x4hold | 5 | 2.52 [2.45 to 2.69] | 2.73 [2.65 to 6.45] | 0.51 [0.47 to 0.55] |
| x4rate | 1 | 7.25 | 7.45 | 0.25 |

## Quality of the runs

| Run | Job | Checks (`check.txt`) | Loss compared with the never-paused run | Two never-paused runs against each other |
|---|---|---|---|---|
| x3hold | 3620 | 225 passed, 2 warnings, 0 failed | - | - |
| x3rate | 3621 | 94 passed, 0 warnings, 1 failed | - | - |
| x4hold | 3622 | 225 passed, 2 warnings, 0 failed | - | - |
| x4rate | 3623 | 94 passed, 0 warnings, 1 failed | - | - |

A paused run computes correctly when its loss differs from the never-paused run by no more than two never-paused runs differ from each other.

## Files

Per run: `<key>/analysis/summary.md` (all counters), `trace_full`, `trace_repetitions`, `trace_transitions` (figures), `check.txt` (protocol checks), `conditions.txt`.
Environment of the campaign: `environment.md`.
