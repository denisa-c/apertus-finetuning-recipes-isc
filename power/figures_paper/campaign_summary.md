# Campaign `paper_all`

campaign=paper_all quick=0 node=node002 partition=amd. Combines paper_lora (submitted 2026-12-08T22:49:02+01:00), paper_rest (submitted 2026-12-09T01:12:47+01:00) and paper_timeout (submitted 2026-12-09)

Power of a state: mean of its last 30 s. Each cell: median over the measured repetitions, with the lowest and highest repetition in brackets. Repetition 0 warms the node up and is left out.
Sockets: sum of the four socket sensors. Node: the whole node, from the energy counter of Slurm.

## Power per state (W)

| Experiment | Level | n | Idle | Loaded, no work | Working | Paused | Freed by the pause | Share of working | Idle gap (paused - idle) |
|---|---|---|---|---|---|---|---|---|---|
| Idle node, no job | sockets | 1 | 318 | - | - | - | - | - | - |
| Idle node, no job | node | 1 | 1065 | - | - | - | - | - | - |
| X3 LoRA, 4 GPUs | sockets | 5 | 322 [320 to 339] | 498 [459 to 498] | 984 [981 to 985] | 608 [325 to 610] | 377 [374 to 655] | 38.3 [38.0 to 66.8]% | 268 [5 to 289] |
| X3 LoRA, 4 GPUs | node | 5 | 1136 [1070 to 1143] | 1368 [1306 to 1410] | 1993 [1943 to 2040] | 1527 [1131 to 1555] | 509 [389 to 862] | 25.0 [20.0 to 43.2]% | 412 [-4 to 457] |
| X4 full-parameter, 4 GPUs | sockets | 5 | 321 [319 to 323] | 493 [457 to 500] | 944 [938 to 953] | 507 [328 to 605] | 444 [348 to 611] | 46.7 [36.5 to 65.1]% | 186 [5 to 286] |
| X4 full-parameter, 4 GPUs | node | 5 | 1073 [1062 to 1077] | 1336 [1308 to 1356] | 1948 [1938 to 1973] | 1407 [1153 to 1582] | 552 [366 to 785] | 28.2 [18.8 to 40.5]% | 345 [76 to 510] |
| X2 LoRA, 1 GPU | sockets | 5 | 321 [320 to 353] | 325 [324 to 332] | 505 [503 to 517] | 321 [319 to 336] | 184 [169 to 196] | 36.5 [33.5 to 38.0]% | -1 [-25 to 16] |
| X2 LoRA, 1 GPU | node | 5 | 1080 [1060 to 1128] | 1082 [1068 to 1133] | 1317 [1299 to 1357] | 1121 [1075 to 1144] | 196 [191 to 282] | 14.9 [14.3 to 20.8]% | 41 [-46 to 64] |
| X1 96 busy cores | sockets | 5 | 320 [319 to 323] | 323 [322 to 325] | 978 [907 to 981] | 321 [320 to 325] | 657 [582 to 661] | 67.2 [64.1 to 67.4]% | 1 [-3 to 6] |
| X1 96 busy cores | node | 5 | 1060 [1043 to 1084] | 1069 [1047 to 1077] | 2049 [1825 to 2057] | 1074 [1060 to 1115] | 948 [765 to 992] | 46.7 [41.9 to 48.2]% | 13 [4 to 39] |
| X5a LoRA, 4 GPUs, short pause | sockets | 2 | 339 [323 to 355] | - | 972 [969 to 975] | 467 [419 to 514] | 505 [461 to 550] | 52.0 [47.2 to 56.8]% | 128 [96 to 160] |
| X5a LoRA, 4 GPUs, short pause | node | 2 | 1139 [1119 to 1160] | - | 1905 [1869 to 1942] | 1353 [1292 to 1414] | 553 [528 to 577] | 29.0 [27.2 to 30.9]% | 214 [173 to 254] |
| X5b pause past the timeout | sockets | 1 | 320 | - | 971 | 514 | 457 | 47.1% | 194 |
| X5b pause past the timeout | node | 1 | - | - | 1982 | - | - | - | - |
| X5c pause of 2 h | sockets | 1 | 320 | - | 971 | 513 | 457 | 47.1% | 193 |
| X5c pause of 2 h | node | 1 | 1065 | - | 1926 | 1414 | 513 | 26.6% | 349 |
| X5d pause past the default timeout, timeout raised | sockets | 1 | 320 | - | 973 | 513 | 460 | 47.3% | 192 |
| X5d pause past the default timeout, timeout raised | node | 1 | 1085 | - | 1960 | 1370 | 590 | 30.1% | 285 |

## How fast (s)

Measured on the sum of the four sockets. From SIGTSTP until 90% of the drop and until within 5 W of the paused level. From SIGCONT until back at 90%. Median over the repetitions, with the range.

| Experiment | n | To 90% of the drop | To within the band | Back to 90% |
|---|---|---|---|---|
| X3 LoRA, 4 GPUs | 5 | 5.13 [4.83 to 5.83] | 6.53 [5.91 to 23.93] | 0.73 [0.65 to 0.75] |
| X4 full-parameter, 4 GPUs | 5 | 3.19 [2.51 to 3.59] | 5.78 [2.96 to 19.71] | 0.40 [0.18 to 0.41] |
| X2 LoRA, 1 GPU | 5 | 2.78 [1.13 to 2.87] | 2.84 [2.54 to 6.33] | 0.20 [0.15 to 0.29] |
| X1 96 busy cores | 5 | 2.60 [2.42 to 2.65] | 4.24 [2.63 to 27.00] | 0.44 [0.42 to 0.47] |
| X5a LoRA, 4 GPUs, short pause | 2 | 5.21 [5.18 to 5.25] | 5.82 [5.65 to 5.98] | 0.64 [0.60 to 0.67] |
| X5b pause past the timeout | 1 | 5.74 | 6.54 | - |
| X5c pause of 2 h | 1 | 5.74 | 7.94 | - |
| X5d pause past the default timeout, timeout raised | 1 | 5.35 | 13.35 | 0.76 |

## Quality of the runs

| Run | Job | Checks (`check.txt`) | Loss compared with the never-paused run | Two never-paused runs against each other |
|---|---|---|---|---|
| idle | 3444 | 34 passed, 0 warnings, 0 failed | - | - |
| x3ref | 3445 | 50 passed, 0 warnings, 0 failed | - | 10 of 10 identical, largest difference 0 |
| x3 | 3446 | 250 passed, 2 warnings, 0 failed | rep 1: 10 of 10 identical, largest difference 0<br>rep 2: 10 of 10 identical, largest difference 0<br>rep 3: 10 of 10 identical, largest difference 0<br>rep 4: 10 of 10 identical, largest difference 0<br>rep 5: 10 of 10 identical, largest difference 0 | - |
| x4ref | 3448 | 51 passed, 0 warnings, 0 failed | - | 15 of 15 identical, largest difference 0 |
| x4 | 3449 | 252 passed, 1 warnings, 0 failed | rep 1: 15 of 15 identical, largest difference 0<br>rep 2: 15 of 15 identical, largest difference 0<br>rep 3: 15 of 15 identical, largest difference 0<br>rep 4: 15 of 15 identical, largest difference 0<br>rep 5: 15 of 15 identical, largest difference 0 | - |
| x2ref | 3450 | 43 passed, 0 warnings, 0 failed | - | 14 of 14 identical, largest difference 0 |
| x2 | 3451 | 130 passed, 3 warnings, 0 failed | rep 1: 14 of 14 identical, largest difference 0<br>rep 2: 14 of 14 identical, largest difference 0<br>rep 3: 14 of 14 identical, largest difference 0<br>rep 4: 14 of 14 identical, largest difference 0<br>rep 5: 14 of 14 identical, largest difference 0 | - |
| x1 | 3452 | 108 passed, 1 warnings, 0 failed | - | - |
| x5a | 3453 | 117 passed, 3 warnings, 0 failed | - | - |
| x5b | 3454 | 55 passed, 2 warnings, 6 failed | - | - |
| x5c | 3455 | 56 passed, 1 warnings, 6 failed | - | - |
| x5d | 3471 | 67 passed, 0 warnings, 0 failed | - | - |

A paused run computes correctly when its loss differs from the never-paused run by no more than two never-paused runs differ from each other.

## Long pauses

For these runs, "working" in the first table is the phase before the pause.

| Run | Rep | Pause (s) | Alive after the pause | Training continued | Step before the pause | Step at the end | Exit code |
|---|---|---|---|---|---|---|---|
| x5a | 0 | 120 | True | True | 4 | 7 | 0 |
| x5a | 1 | 120 | True | True | 4 | 7 | 0 |
| x5a | 2 | 120 | True | True | 4 | 7 | 0 |
| x5b | 0 | 2100 | True | False | 4 | 4 | 1 |
| x5c | 0 | 7200 | True | False | 4 | 4 | 1 |
| x5d | 0 | 2100 | True | True | 4 | 7 | 0 |

## Files

Per run: `<key>/analysis/summary.md` (all counters), `trace_full`, `trace_repetitions`, `trace_transitions` (figures), `check.txt` (protocol checks), `conditions.txt`.
Environment of the campaign: `environment.md`.
Overview figure: `fig_campaign.pdf`.
