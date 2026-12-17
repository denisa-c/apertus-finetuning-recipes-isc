# Validation runs on node002, 8 December 2026

Short jobs, started with `power/run_states.sbatch`, to validate the scripts and the protocol.
They are **not** results for the paper: two repetitions (one measured), states of 36 to 64 s.
The run folders are on hpcats in `~/apertus-power-validate/runs/`.

## Job 3394: idle

`sbatch --time=00:10:00 --export=ALL,EXP=idle,REPS=2,OTHER=40 power/run_states.sbatch`

`power/check_run.py`: 30 passed, 0 warnings, 0 failed.

- 16 fast counters at 10 Hz, 820 samples, median period 100.0 ms, longest hole 0.10 s.
- No other job and no login session on the node.

| counter | idle (W), last 30 s of repetition 1 |
|---|---|
| SUM gpu_socket | 356.0 |
| amdgpu:0000:02:00.0 PPT | 75.3 |
| amdgpu:0001:02:00.0 PPT | 79.3 |
| amdgpu:0002:02:00.0 PPT | 74.4 |
| amdgpu:0003:02:00.0 PPT | 127.0 (only 2 different values in the whole run) |

## Job 3395: X1 (96 busy processes), protocol states

`sbatch --time=00:25:00 --export=ALL,EXP=x1,REPS=2,WORK=18,OTHER=32 power/run_states.sbatch`
(X1 doubles the lengths: work 36 s, other states 64 s.)

`power/check_run.py`: 57 passed, 0 warnings, 0 failed.

- Sampler: 6036 samples, median period 100.0 ms, longest hole 0.10 s, 640 samples in each pause of 64 s.
- Signals: SIGSTOP 2.03 and 2.04 s after SIGTSTP. The slowest `scancel` took 37 and 41 ms.
- Workload: 96 of 96 processes stood still for the whole pause, in both repetitions.
  The last process stopped 2065 and 2073 ms after SIGTSTP, so the processes stopped at SIGSTOP, not at SIGTSTP.
  The last process ran again 36 and 35 ms after SIGCONT.
- Exit code 0 in both repetitions.

Power, last 30 s of each state, repetition 1 (W):

| counter | idle | loaded | working | paused | freed | share of working | idle gap |
|---|---|---|---|---|---|---|---|
| SUM gpu_socket | 361.4 | 444.0 | 974.4 | 361.3 | 613.2 | 62.9% | -0.1 |
| amdgpu:0000:02:00.0 PPT | 78.6 | 115.9 | 244.6 | 78.7 | 165.9 | 67.8% | 0.1 |
| amdgpu:0001:02:00.0 PPT | 79.3 | 105.5 | 248.1 | 79.2 | 169.0 | 68.1% | -0.1 |
| amdgpu:0002:02:00.0 PPT | 75.5 | 94.5 | 235.4 | 75.4 | 160.0 | 68.0% | -0.1 |
| amdgpu:0003:02:00.0 PPT | 128.0 | 128.0 | 246.3 | 128.0 | 118.3 | 48.0% | 0.0 |

Timing on SUM gpu_socket, repetition 1: 2.62 s from SIGTSTP to 90% of the drop, 24.92 s to within 5 W of the paused level, 0.34 s from SIGCONT back to 90%.

Share of time in the deepest idle state, repetition 1: work 0.0 to 0.2%, paused 96.3%, loaded 99.4%, idle 98.2%.

Slurm accounting (`sacct -j 3395 -o JobID,JobName,State,Elapsed,ConsumedEnergy`):

```
3395         apertus-p+  COMPLETED   00:10:06        735.57K
3395.batch        batch  COMPLETED   00:10:06        891.31K
3395.0              pw0  COMPLETED   00:03:57        367.96K
3395.1              pw1  COMPLETED   00:03:56        367.62K
```

## Job 3396: X1 again, with the changed `cpu_burn.py` and Slurm node power

`sbatch --time=00:15:00 --export=ALL,EXP=x1,REPS=2,WORK=15,OTHER=16,SAMPLER_EXTRA="--cpuidle --slurm" power/run_states.sbatch`
(work 30 s, other states 32 s.)

`power/check_run.py`: 58 passed, 2 warnings, 0 failed. The two warnings are findings 3 and 6 below.

- Workload: 96 of 96 processes stood still for the whole pause. The last process stopped 2060 and 2055 ms after SIGTSTP, and ran again 33 and 36 ms after SIGCONT.

Power, last 30 s of each state, repetition 1 (W):

| counter | idle | loaded | working | paused | freed | share of working | idle gap |
|---|---|---|---|---|---|---|---|
| SUM gpu_socket | 365.6 | 369.0 | 974.9 | 367.4 | 607.4 | 62.3% | 1.8 |
| amdgpu:0000:02:00.0 PPT | 79.7 | 81.4 | 243.9 | 77.3 | 166.6 | 68.3% | -2.4 |
| amdgpu:0001:02:00.0 PPT | 80.9 | 82.2 | 248.2 | 82.8 | 165.5 | 66.7% | 1.9 |
| amdgpu:0002:02:00.0 PPT | 77.0 | 77.4 | 235.8 | 78.6 | 157.2 | 66.7% | 1.6 |
| amdgpu:0003:02:00.0 PPT | 128.0 | 128.0 | 247.0 | 128.7 | 118.3 | 47.9% | 0.7 |
| slurm:CurrentWatts | 1078.0 | 1078.0 | 1078.0 | 1078.0 | 0.0 | 0.0% | 0.0 |

Timing on SUM gpu_socket, repetition 1: 2.37 s from SIGTSTP to 90% of the drop, 2.77 s to within 5 W of the paused level, 0.38 s from SIGCONT back to 90%.

`slurm:CurrentWatts`: 75 readings, all 1078.

Slurm accounting (`sacct -j 3396 -o JobID,JobName,State,Elapsed,ConsumedEnergy`):

```
3396         apertus-p+  COMPLETED   00:06:18        509.38K
3396.batch        batch  COMPLETED   00:06:18        588.54K
3396.0              pw0  COMPLETED   00:02:35        245.99K
3396.1              pw1  COMPLETED   00:02:35        263.38K
```

## Environment and smoke test

Environment built with `power/setup/` (PyTorch 2.14.1+rocm7.2, HIP 7.2.53211, transformers 5.27.0, trl 1.19.0, peft 0.22.0, accelerate 1.16.0, datasets 5.2.0). PyTorch saw four "AMD Instinct MI300A".

Smoke test: `train_instrumented.py --config configs/power_lora.yaml --max_steps 20` on one GPU, with `USE_HUB_KERNELS=NO TORCH_BLAS_PREFER_HIPBLASLT=0`.
Exit code 0, 325 s in total, 20 steps of 6.7 to 23.7 s, training loss between 1.38 and 2.68.

Three failures came before it, each with its fix (README, step 3):

| Failure | Cause | Fix |
|---|---|---|
| "tokenizer.chat_template is not set" | `swiss-ai/Apertus-v1.1-4B` is a base model | Tokenizer of `swiss-ai/Apertus-v1.1-4B-Instruct` (same `tokenizer.json`, checked by checksum) |
| "Version 3 of 'kernels-community/aiter-rope' is not available in the local cache" | No internet on the node | `USE_HUB_KERNELS=NO` |
| No training step in six minutes, one busy core, GPU at 0% | hipBLASLt in the bfloat16 backward pass. With a batch of 2 x 64 tokens: about 1 s per linear layer, 15 s for the output layer. With rocBLAS: 1.1 s for the whole backward pass | `TORCH_BLAS_PREFER_HIPBLASLT=0` |

## Job 3413: X2 (LoRA, one GPU), protocol states

`sbatch --time=00:30:00 --export=ALL,EXP=x2,REPS=2,WORK=45,OTHER=45 power/run_states.sbatch`

`power/check_run.py`: 65 passed, 1 warning (socket 3, finding 3), 0 failed.

- Sampler: 6448 samples, median period 100.0 ms, longest hole 0.10 s, 450 samples in each pause of 45 s.
- Signals: SIGSTOP 2.03 s after SIGTSTP in both repetitions. The slowest `scancel` took 32 and 33 ms.
- Workload: 0 training steps between SIGSTOP and SIGCONT. Steps in every work phase (2, 4 and 2). The job entered the loaded state on request. Exit code 0.

Power, last 30 s of each state, repetition 1 (W):

| counter | idle | loaded | working | paused | freed | share of working | idle gap |
|---|---|---|---|---|---|---|---|
| SUM gpu_socket | 359.0 | 359.3 | 546.1 | 360.9 | 185.2 | 33.9% | 1.9 |
| amdgpu:0000:02:00.0 PPT (the working GPU) | 77.6 | 77.6 | 264.1 | 78.2 | 186.0 | 70.4% | 0.6 |
| amdgpu:0001:02:00.0 PPT | 79.0 | 79.2 | 79.3 | 79.2 | 0.2 | 0.2% | 0.2 |
| amdgpu:0002:02:00.0 PPT | 75.3 | 75.5 | 75.3 | 76.1 | -0.8 | -1.0% | 0.8 |
| amdgpu:0003:02:00.0 PPT | 127.1 | 127.1 | 127.3 | 127.5 | -0.2 | -0.2% | 0.4 |

`gpu_busy_percent` of the working GPU: 99.23 while working, 0 in the three other states.

Timing on SUM gpu_socket, repetition 1: 2.63 s from SIGTSTP to 90% of the drop, 2.73 s to within 5 W of the paused level, 0.36 s from SIGCONT back to 90%.

## Jobs 3415, 3423, 3424: X3 (LoRA, four GPUs, plain multi-GPU training), protocol states

| Job | Command options | `check_run.py` | State of the scripts |
|---|---|---|---|
| 3415 | `EXP=x3,REPS=2,WORK=45,OTHER=45` | 103 passed, 1 warning, 0 failed | Processes entered the loaded state at different steps |
| 3423 | `EXP=x3,REPS=2,WORK=45,OTHER=90` | 105 passed, 1 warning, 0 failed | Same step for all, but the loaded state was counted from the request. The job held only for the last 22.6 s |
| 3424 | `EXP=x3,REPS=2,WORK=45,OTHER=60` | 107 passed, 1 warning, 0 failed | Current scripts: the loaded state starts when the job confirms that it holds |

The warning is the high idle socket (finding 3) in each job.
In all three jobs: four processes, each saw four GPUs, 0 training steps between SIGSTOP and SIGCONT in every process, all processes at the same step at the end, exit code 0.

Job 3424, power, last 30 s of each state, repetition 1 (W):

| counter | idle | loaded | working | paused | freed | share of working | idle gap |
|---|---|---|---|---|---|---|---|
| SUM gpu_socket | 361.8 | 503.9 | 973.7 | 370.6 | 603.1 | 61.9% | 8.9 |
| amdgpu:0000:02:00.0 PPT | 123.4 | 123.7 | 223.1 | 125.0 | 98.1 | 44.0% | 1.6 |
| amdgpu:0001:02:00.0 PPT | 80.2 | 127.0 | 262.9 | 83.2 | 179.6 | 68.3% | 3.0 |
| amdgpu:0002:02:00.0 PPT | 75.8 | 122.7 | 253.8 | 78.1 | 175.8 | 69.2% | 2.3 |
| amdgpu:0003:02:00.0 PPT | 82.4 | 130.5 | 233.9 | 84.3 | 149.5 | 63.9% | 2.0 |

The job needed 43.8 s to enter the loaded state in both repetitions (state `to_loaded`).

Timing on SUM gpu_socket, repetition 1, seconds from SIGTSTP to 90% of the drop: 12.88 (job 3415), 12.82 (job 3423), 13.29 (job 3424). Back to 90% after SIGCONT: 0.30, 0.35, 0.31.

## Job 3425: X4 (full-parameter, four GPUs, `FULL_LAUNCH=ddp4`), protocol states

`sbatch --time=00:40:00 --export=ALL,EXP=x4,FULL_LAUNCH=ddp4,REPS=2,WORK=45,OTHER=60 power/run_states.sbatch`

`power/check_run.py`: 107 passed, 1 warning (high idle socket), 0 failed.

SUM gpu_socket, last 30 s of each state, repetition 1: idle 364.4 W, loaded 509.6 W, working 962.3 W, paused 510.0 W. Freed 452.2 W (47.0% of working), idle gap 145.6 W.
Timing: 4.57 s to 90% of the drop, 0.6 s back to 90%. The job needed 16.4 and 16.6 s to enter the loaded state.

Mean per 5 s during the pause, repetition 1. GPU busy in percent and socket power in W. No process ran: 0 training steps in every process.

| seconds after SIGTSTP | GPU 0 busy | W | GPU 1 busy | W | GPU 2 busy | W | GPU 3 busy | W |
|---|---|---|---|---|---|---|---|---|
| -5 | 100 | 191 | 100 | 255 | 100 | 268 | 100 | 216 |
| 0 | 100 | 192 | 88 | 235 | 57 | 179 | 100 | 206 |
| 5 | 100 | 173 | 0 | 84 | 0 | 77 | 100 | 177 |
| 30 | 100 | 172 | 0 | 83 | 0 | 80 | 100 | 176 |
| 55 | 100 | 172 | 0 | 81 | 0 | 78 | 100 | 176 |
| 60 (after SIGCONT) | 100 | 225 | 98 | 274 | 98 | 258 | 100 | 249 |

Repetition 0 shows the same picture: GPUs 0 and 3 at 100% busy and 172 to 177 W for the whole pause.

## Jobs 3426, 3430, 3431: node energy from Slurm, and the sampler that disturbs its own socket

**Job 3426** (no sampler, a shell loop every 3 s). `sstat -j <jobid>.batch -n -P -o ConsumedEnergyRaw` rose at every call.
Idle: 95415 J in 89 s, so 1072 W, while the four sockets read 74, 80, 75 and 79 W.
With 96 busy processes: 189933 J in 96 s, so 1978 W, while the sockets read 238, 247, 246 and 250 W.
`CurrentWatts` stayed at 1086 in all 89 readings.
Without the sampler, no socket idled high.

**Job 3430** (idle node, the sampler pinned to one core, mean of the last 25 s, sockets 0 to 3 in W):

| What ran | Socket 0 | 1 | 2 | 3 | Memory clock of the sampler's socket (MHz) |
|---|---|---|---|---|---|
| Sampler 10 Hz on socket 0 | 123.0 | 80.0 | 75.0 | 82.3 | 1300 |
| Sampler 10 Hz on socket 1 | 77.2 | 125.0 | 74.5 | 82.1 | 1300 |
| Sampler 10 Hz on socket 3 | 77.3 | 80.7 | 74.8 | 127.0 | 1300 |
| Sampler 2 Hz on socket 0 | 75.3 | 79.8 | 75.0 | 81.3 | 902 |
| Sampler 1 Hz on socket 0 | 78.2 | 81.4 | 74.0 | 83.4 | 928 |
| Sampler 1 Hz on socket 0, and a process that sleeps and wakes at 5 Hz on socket 2 | 77.4 | 79.8 | 75.2 | 82.3 | 921 |

**Job 3431** (a test process on socket 0, observed by a sampler at 1 Hz on socket 3):

| Test process on socket 0 | Socket 0 (W) | Memory clock of socket 0 (MHz) |
|---|---|---|
| Nothing | 75.2 | 903 |
| Sampler at 3, 4, 5, 7 Hz | 75.3, 78.0, 78.7, 76.3 | 903, 925, 930, 911 |
| 10 Hz wake-ups, no file read | 81.1 | 952 |
| 10 Hz, only `power1_input` of the four GPUs | 121.0 | 1283 |
| 10 Hz, only `freq*_input` | 121.4 | 1283 |
| 10 Hz, only `gpu_busy_percent` | 121.0 | 1284 |
| 50 Hz, only `power1_input` | 120.9 | 1283 |
| 10 Hz, only `power1_input` of the GPU of socket 2 | 121.0 | 1283 |

**Consequence for the jobs above (3394 to 3425, all sampled at 10 Hz):** one socket per job reads about 46 W too high in the idle, paused and loaded states, and its freed power is about 46 W too low. The sums carry the same error. Jobs 3433 and 3434 below are free of it.

## Jobs 3433 and 3434: the current scripts (5 Hz, node energy recorded)

**Job 3433**, X1: `EXP=x1,REPS=2,WORK=15,OTHER=16`. `check_run.py`: 65 passed, 0 warnings, 0 failed.

| counter | idle | loaded | working | paused | freed | share of working |
|---|---|---|---|---|---|---|
| SUM gpu_socket | 324.6 | 327.3 | 971.2 | 329.2 | 642.1 | 66.1% |
| socket 0, 1, 2, 3 | 79.3, 82.4, 78.4, 84.5 | 82.5, 81.9, 78.0, 84.9 | 244.0, 247.7, 234.9, 244.6 | 81.6, 82.9, 78.8, 85.9 | 162.4, 164.8, 156.2, 158.7 | 66.5%, 66.5%, 66.5%, 64.9% |

Node power per 5 s in repetition 1: about 1970 to 2020 W in the work phases, 1007 to 1020 W from 10 s into the pause, 1004 to 1048 W when idle. It follows a change about 5 s late.
The node row of `analyze.py` for this job (paused 1299 W) is not usable: the states of 32 s are as long as the averaging window, so the window contains the transition. Full-length states of 120 s avoid this.

**Job 3434**, X3: `EXP=x3,REPS=2,WORK=45,OTHER=60`. `check_run.py`: 113 passed, 0 warnings, 0 failed.

| counter | idle | loaded | working | paused | freed | share of working | idle gap |
|---|---|---|---|---|---|---|---|
| SUM gpu_socket | 322.0 | 501.0 | 974.0 | 330.0 | 644.0 | 66.1% | 8.0 |
| socket 0, 1, 2, 3 | 78.0, 82.0, 78.3, 83.7 | 123.6, 127.0, 121.5, 128.9 | 224.9, 258.4, 257.4, 233.3 | 80.2, 85.6, 78.8, 85.3 | 144.7, 172.8, 178.6, 148.0 | | |
| slurm:node_energy (whole node) | 1125.5 | 1387.2 | 1954.9 | 1190.4 | 764.5 | 39.1% | 64.9 |

Timing on SUM gpu_socket: 13.02 s to 90% of the drop, 0.43 s back to 90%. Figures: `power/figures_validation/`.

**Job 3436**, X4 with `FULL_LAUNCH=ddp4`: `EXP=x4,REPS=2,WORK=45,OTHER=60`. `check_run.py`: 113 passed, 0 warnings, 0 failed.

| counter | idle | loaded | working | paused | freed | share of working | idle gap |
|---|---|---|---|---|---|---|---|
| SUM gpu_socket | 321.6 | 485.5 | 962.0 | 422.2 | 539.9 | 56.1% | 100.6 |
| socket 0 | 78.4 | 102.7 | 233.7 | 172.1 | 61.6 | 26.3% | 93.7 |
| socket 1 | 81.6 | 128.9 | 258.7 | 85.6 | 173.0 | 66.9% | 4.0 |
| socket 2 | 77.9 | 125.8 | 219.6 | 79.9 | 139.7 | 63.6% | 2.0 |
| socket 3 | 83.7 | 128.1 | 250.1 | 84.5 | 165.6 | 66.2% | 0.8 |
| slurm:node_energy (whole node) | 1093.2 | 1422.9 | 1973.6 | 1266.8 | 706.8 | 35.8% | 173.6 |

Timing on SUM gpu_socket: 4.92 s to 90% of the drop, 0.54 s back to 90%. Socket 0 stayed at about 172 W through the pause. In job 3425 (10 Hz) sockets 0 and 3 did.

**Job 3435:** `scontrol suspend` on my own job answered "Access/permission denied". `cgroup.freeze` of the job step belongs to root.

## What the runs showed

1. The chain works on the real node: counters, job steps, signals, logs, checker, analysis.
2. Processes started by `srun` do not stop at SIGTSTP. They stop at SIGSTOP, two seconds later. The time to free power therefore includes these two seconds.
3. The socket that idled at 127 to 128 W was the socket that ran the sampler at 10 Hz (jobs 3430 and 3431). Fixed with 5 Hz.
4. The "loaded" level of 444.0 W in job 3395 was an artifact. All 96 processes woke five times a second to read the control file. `power/cpu_burn.py` now lets the processes sleep on an event. Job 3396 confirms the fix: loaded 369.0 W against idle 365.6 W.
5. The totals of `sacct` are not consistent between a job and its batch step. The live counter of the batch step from `sstat` is what the sampler uses.
6. `CurrentWatts` of Slurm is not live, but the job energy from `sstat` is (job 3426).
7. The time to within 5 W of the paused level was 24.92 s in job 3395, 2.77 s in job 3396 and 2.73 s in job 3413. With one measured repetition each, this number is not stable yet. Look at it over the five repetitions of the real runs.
8. The fine-tuning job follows the protocol on one GPU (job 3413). The paused and the loaded job bring the socket back to its idle power.
9. Multi-GPU training works on the node with plain PyTorch multi-GPU training (`configs/ddp4.yaml`), for LoRA and for full-parameter training.
10. The high idle socket moved between jobs because the sampler ran on a different socket each time.
11. A loaded four-GPU job that does no work keeps every socket at about 125 W (job 3434, sampled at 5 Hz: 501.0 W against 322.0 W idle). A loaded one-GPU job does not (job 3413). Pausing the LoRA job brings the sockets back to about 80 W.
12. With four GPUs and LoRA, the power needs about 13 s to fall, against 2.6 s with one GPU. Seen in three jobs.
13. With four GPUs and full-parameter training, some GPUs stay busy at about 172 to 177 W for the whole pause, although no process runs: two GPUs in job 3425, one in job 3436. The pause freed 47.0% and 56.1% of the working socket power, against 66.1% for LoRA. This is the most important thing to measure properly in the real runs.
14. The node as a whole frees more than the sockets show. Job 3434: 764.5 W at the node against 644.0 W at the sockets. Short states, so confirm with full-length runs.
