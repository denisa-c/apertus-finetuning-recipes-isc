# Campaign `paper_repeat`

campaign=paper_repeat quick=0 node=node002 partition=amd submitted=2026-12-09T14:47:16+01:00

Power of a state: mean of its last 30 s. Each cell: median over the measured repetitions, with the lowest and highest repetition in brackets. Repetition 0 warms the node up and is left out.
Sockets: sum of the four socket sensors. Node: the whole node, from the energy counter of Slurm.

## Power per state (W)

| Experiment | Level | n | Idle | Loaded, no work | Working | Paused | Freed by the pause | Share of working | Idle gap (paused - idle) |
|---|---|---|---|---|---|---|---|---|---|
| X5a LoRA, 4 GPUs, short pause | sockets | 1 | 318 | - | 969 | 419 | 550 | 56.8% | 101 |
| X5a LoRA, 4 GPUs, short pause | node | 1 | 1087 | - | 2045 | 1336 | 709 | 34.7% | 249 |
| Idle node, no job | sockets | 5 | 319 [315 to 321] | - | - | - | - | - | - |
| Idle node, no job | node | 5 | 1077 [1058 to 1093] | - | - | - | - | - | - |
| X5d pause past the default timeout, timeout raised | sockets | 3 | 323 [319 to 324] | - | 974 [973 to 974] | 520 [517 to 608] | 454 [365 to 456] | 46.6 [37.5 to 46.9]% | 201 [194 to 285] |
| X5d pause past the default timeout, timeout raised | node | 3 | 1097 [1082 to 1098] | - | 2009 [1897 to 2011] | 1402 [1371 to 1499] | 525 [510 to 609] | 27.7 [25.4 to 30.3]% | 304 [289 to 402] |
| X5b pause past the timeout | sockets | 3 | 320 [318 to 321] | - | 970 [969 to 973] | 416 [322 to 514] | 557 [454 to 648] | 57.3 [46.9 to 66.8]% | 98 [1 to 194] |
| X5b pause past the timeout | node | 3 | 1106 [1074 to 1113] | - | 1940 [1922 to 2030] | 1268 [1151 to 1399] | 762 [541 to 771] | 37.5 [27.9 to 40.1]% | 162 [78 to 286] |
| X5c pause of 2 h | sockets | 3 | 323 [321 to 325] | - | 974 [973 to 976] | 517 [516 to 606] | 457 [370 to 457] | 46.9 [37.9 to 47.0]% | 195 [192 to 283] |
| X5c pause of 2 h | node | 3 | 1101 [1091 to 1110] | - | 2005 [1968 to 2008] | 1399 [1345 to 1509] | 608 [459 to 660] | 30.3 [23.3 to 32.9]% | 289 [254 to 407] |

## How fast (s)

Measured on the sum of the four sockets. From SIGTSTP until 90% of the drop and until within 5 W of the paused level. From SIGCONT until back at 90%. Median over the repetitions, with the range.

| Experiment | n | To 90% of the drop | To within the band | Back to 90% |
|---|---|---|---|---|
| X5a LoRA, 4 GPUs, short pause | 1 | 5.82 | 6.82 | 0.64 |
| X5d pause past the default timeout, timeout raised | 3 | 5.29 [5.15 to 5.32] | 5.75 [5.69 to 19.92] | 0.71 [0.57 to 0.73] |
| X5b pause past the timeout | 3 | 5.64 [5.25 to 6.11] | 6.44 [6.05 to 6.51] | 0.99 [0.72 to 1.26] |
| X5c pause of 2 h | 3 | 5.17 [5.00 to 5.19] | 7.19 [5.57 to 26.80] | - |

## Quality of the runs

| Run | Job | Checks (`check.txt`) | Loss compared with the never-paused run | Two never-paused runs against each other |
|---|---|---|---|---|
| x5a | 3614 | 92 passed, 0 warnings, 0 failed | - | - |
| idle | 3615 | 46 passed, 0 warnings, 0 failed | - | - |
| x5d | 3616 | 144 passed, 1 warnings, 0 failed | - | - |
| x5b | 3617 | 112 passed, 3 warnings, 18 failed | - | - |
| x5c | 3618 | 103 passed, 2 warnings, 24 failed | - | - |

A paused run computes correctly when its loss differs from the never-paused run by no more than two never-paused runs differ from each other.

## Long pauses

For these runs, "working" in the first table is the phase before the pause.

| Run | Rep | Pause (s) | Alive after the pause | Training continued | Step before the pause | Step at the end | Exit code |
|---|---|---|---|---|---|---|---|
| x5a | 0 | 120 | True | True | 4 | 7 | 0 |
| x5a | 1 | 120 | True | True | 4 | 7 | 0 |
| x5d | 0 | 2100 | True | True | 4 | 7 | 0 |
| x5d | 1 | 2100 | True | True | 4 | 7 | 0 |
| x5d | 2 | 2100 | True | True | 4 | 7 | 0 |
| x5d | 3 | 2100 | True | True | 4 | 7 | 0 |
| x5b | 0 | 2100 | True | False | 4 | 4 | 1 |
| x5b | 1 | 2100 | True | True | 4 | 7 | 0 |
| x5b | 2 | 2100 | True | False | 4 | 4 | 1 |
| x5b | 3 | 2100 | True | False | 4 | 4 | 1 |
| x5c | 0 | 7200 | True | False | 4 | 4 | 1 |
| x5c | 1 | 7200 | True | False | 4 | 4 | 1 |
| x5c | 2 | 7200 | True | False | 4 | 4 | 1 |
| x5c | 3 | 7200 | True | False | 4 | 4 | 1 |

## Files

Per run: `<key>/analysis/summary.md` (all counters), `trace_full`, `trace_repetitions`, `trace_transitions` (figures), `check.txt` (protocol checks), `conditions.txt`.
Environment of the campaign: `environment.md`.
