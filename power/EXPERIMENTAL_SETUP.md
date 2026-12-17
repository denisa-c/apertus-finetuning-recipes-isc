# Experimental setup: power of a paused fine-tuning job on a 4× MI300A node

This document describes the measurement campaign precisely enough to repeat it.
It covers the hardware, the software, the workloads, the counters, the protocol, the metrics, the quality checks and the known limits.
`README_POWER.md` is the longer guide with the reasons and the troubleshooting. `power/validation_node002_2026-12-08.md` holds the evidence for the statements marked "validation".

Every fact about the node below was read on `node002` on 8 December 2026.
Each campaign records these facts again in its own `environment.md`, so check that file for your run.

## 1. Reproduce in four commands

Run them from the root of this repository, on a login node of hpcats.

```bash
bash power/campaign.sh setup                      # once: about 14 GB of downloads, then install on the node
bash power/campaign.sh submit paper               # queues 13 jobs as one chain, up to 15 hours on the node
bash power/campaign.sh status campaigns/paper     # any time
bash power/campaign.sh process campaigns/paper    # when all jobs have ended
```

A rehearsal with short states takes about one hour: `QUICK=1 bash power/campaign.sh submit`. Its numbers are not for the paper.
A subset: `ONLY="idle x3ref x3" bash power/campaign.sh submit name`.

Requirements: an account on hpcats with access to partition `amd`, about 30 GB in the home directory, `python3` and `pip3` on the login node. No administrator rights.

The result is one folder, `campaigns/paper/`:

| File | Content |
|---|---|
| `summary.md` | The tables for the paper: power per state, timing, quality of the runs, long pauses |
| `summary.csv`, `timing.csv`, `summary.tex` | The same as data and as a LaTeX table |
| `fig_campaign.pdf` | Power per state for every experiment, sockets next to the whole node |
| `<key>/analysis/fig_paper.pdf`, `.caption.txt` | The figure for the paper for one experiment: how much and how fast, with mean and variation |
| `environment.md` | Hardware, kernel, ROCm, Slurm settings, every Python package, model revisions, checksums of the scripts |
| `manifest.tsv` | Experiment, settings and Slurm job id of every run |
| `<key>/` | One folder per experiment: raw samples (`power.csv`), stage log (`states.csv`), step and loss logs (`repNN/`), `conditions.txt`, `check.txt`, and `analysis/` with tables and three trace figures |
| `logs/` | The Slurm logs |

The raw data stay in the folder, so every number can be recomputed with `bash power/campaign.sh process`.
`process` runs on the node through `srun`, because the login node has no matplotlib. While the node is busy, copy the campaign folder to a laptop with `python3` and matplotlib and run the same command there.

## 2. Hardware

| Item | Value | Source |
|---|---|---|
| Node | `node002`, partition `amd`, hpcats cluster of the University of Basel | `sinfo` |
| Processors | 4 sockets, "AMD Instinct MI300A Accelerator", 24 cores per socket, 1 thread per core, 96 cores | `lscpu` |
| GPUs | 4, one per socket, "AMD Instinct MI300A", 228 compute units each | `amd-smi static` |
| Memory | 502 GB seen by the operating system. Each GPU reports 64288 MB of HBM | `free -g`, `amd-smi static --vram` |
| Network and storage | 4 InfiniBand cards (Slurm resource `nic:ib:4`), local NVMe disk of 2.9 TB | `scontrol show node`, `df` |
| Layout | 4 NUMA nodes. Cores 0 to 23, 24 to 47, 48 to 71, 72 to 95. GPU `000N:02:00.0` belongs to socket N | `lscpu`, sysfs `numa_node` |

The MI300A is an APU: cores and GPU share one package, one memory and one power sensor.
Power can therefore be reported per socket and for the node, but not for "the GPU" and "the CPU" of a socket apart.

## 3. Software

| Item | Value |
|---|---|
| Operating system, kernel | Ubuntu 24.04.4 LTS, Linux 6.8.0-147-generic |
| CPU power management | cpufreq driver `acpi-cpufreq`, governor `schedutil`, idle states POLL, C1, C2 |
| GPU stack | ROCm 7.2.1, `amd-smi` 26.2.2 |
| Scheduler | Slurm 23.11.4, `proctrack/cgroup`, `task/cgroup,task/affinity`, `acct_gather_energy/ipmi`, `JobAcctGatherFrequency = 30` |
| Python | 3.12 |
| PyTorch | 2.14.1+rocm7.2 (HIP 7.2.53211) |
| Training libraries | transformers 5.27.0, trl 1.19.0, peft 0.22.0, accelerate 1.16.0, datasets 5.2.0, kernels 0.19.1 |
| All 61 packages, pinned | `power/setup/requirements.lock.txt` |

The node has no internet access and the reachable login node is an ARM machine.
The setup therefore downloads x86_64 wheels and the model on the login node and installs them on the node offline (`power/setup/`).

Three settings are fixed for every job by `power/run_states.sbatch`:

| Setting | Reason |
|---|---|
| `TORCH_BLAS_PREFER_HIPBLASLT=0` | PyTorch uses rocBLAS for matrix products. With the default library, hipBLASLt, the backward pass in bfloat16 needed about one second per linear layer, and training made no step in six minutes (validation) |
| `USE_HUB_KERNELS=NO` | The model code would fetch optimized kernels from the Hugging Face hub, which the node cannot reach. The model runs on plain PyTorch operations |
| `HF_HUB_OFFLINE=1`, `HF_HOME=./hf_cache` | Model and dataset come from the local cache |

DeepSpeed is not installed, because it has no binary wheel. Multi-GPU training uses the plain multi-GPU mode of `accelerate` (`configs/ddp4.yaml`).

## 4. Workloads

All fine-tuning runs use the script `power/train_instrumented.py`.
It builds the same model, dataset and `SFTTrainer` as `sft_train.py` of this repository, and adds logging and a control file. It saves no model.

| Item | Value |
|---|---|
| Model | `swiss-ai/Apertus-v1.1-4B`, revision `5e18f2c64c9d49fd441977e01c14e667b34374e8`, bfloat16, attention `sdpa` |
| Tokenizer | of `swiss-ai/Apertus-v1.1-4B-Instruct`, revision `0d004ae50a03fda815ff7a091a89ab0baec94f3d`. The base model has no chat template. Both repositories have the same `tokenizer.json` (same checksum, validation) |
| Dataset | `HuggingFaceH4/Multilingual-Thinking`, revision `f423949d2726f5a5633ea10ac45bc1ea1e0de6e7`, 1000 examples, sequences cut at 4096 tokens |
| Common settings | seed 42, gradient checkpointing, cosine schedule with warm-up ratio 0.03, no checkpoints, no reporting |
| LoRA (`configs/power_lora.yaml`) | rank 8, alpha 16, dropout 0, all linear layers, learning rate 2e-4, batch of 4 per GPU |
| Full-parameter (`configs/power_full.yaml`) | learning rate 2e-5, batch of 2 per GPU |

The experiments:

| Key | Workload | Resources of the job step | Launch |
|---|---|---|---|
| `idle` | none | none | the node is exclusive and runs only the sampler |
| `x1` | 96 processes, each keeps one core busy with floating-point work (`power/cpu_burn.py`) | 96 cores | `python cpu_burn.py --procs 96` |
| `x2` | LoRA | 1 GPU, 24 cores | `python train_instrumented.py` |
| `x3` | LoRA | 4 GPUs, 96 cores, 4 processes | `accelerate launch --config_file configs/ddp4.yaml` |
| `x4` | full-parameter | 4 GPUs, 96 cores, 4 processes | the same |
| `x5a`, `x5b`, `x5c` | `x3` with one pause of 120 s, 2100 s and 7200 s | as `x3` | the same |
| `x5d` | `x3` with one pause of 2100 s and `--ddp_timeout 10800` | as `x3` | the same |
| `x2ref`, `x3ref`, `x4ref` | the same job, never paused, two repetitions | as above | as above |

The pause of 2100 s is longer than the timeout of the trainer for multi-GPU start-up (`ddp_timeout`, 1800 s, printed by the job).

## 5. What is measured

| Level | Counter | Unit | Rate | Notes |
|---|---|---|---|---|
| Socket | `power1_input` of the `amdgpu` hwmon device, label `PPT`, one per socket | µW, 1 W steps | 5 Hz | Power of the whole package, cores and GPU together. The value changes every 4 to 10 ms (validation) |
| Node | Energy of the batch step of the job, `sstat -j <job>.batch -o ConsumedEnergyRaw` | J | every 5 s | Slurm reads it from the BMC through IPMI. Power is the difference of two readings over their time. It follows a change about 5 s late (validation) |
| GPU activity | `gpu_busy_percent`, `freq1_input` (core clock), `freq2_input` (memory clock) | %, Hz | 5 Hz | Evidence that a GPU works or rests |
| Core idle | Time of all cores in their deepest idle state (cpuidle) | µs | every 5 s | Evidence that the cores rest |
| Workload | Time of every training step per process, loss of every step, gaps of every busy process | | every step | Evidence that the job stood still, and that it computed the same |

One program, `power/power_sampler.py`, reads all counters and writes one file with wall-clock and monotonic time stamps.
It uses only the standard library.

**The sampling rate is 5 Hz, on purpose.**
A process that reads `amdgpu` sensor files 10 times a second or more keeps its own socket out of deep idle.
That socket then reads about 46 W more, and its memory clock is 1283 MHz instead of about 900 MHz.
Up to 7 Hz there is no effect (validation, jobs 3430 and 3431).
The time resolution of all timing results is therefore 0.2 s.

**What the counters do not give.**
These are built-in sensors, not a calibrated meter. Which BMC sensor Slurm reads, and where in the power path it sits, is an open question to the administrators.
RAPL counters and the BMC itself are readable by root only. They are not needed.

## 6. Protocol

The protocol follows Table I of the paper.

One Slurm job runs one experiment on the exclusive node. The job has two parts:

- **The batch step** runs the sampler and the driver (`power/run_states.py`). It is never paused.
- **The workload step** is started with `srun` inside the job. Only this step is paused.

Each repetition starts the workload anew and passes these stages:

| Stage | Length | What happens |
|---|---|---|
| starting | as needed | The job loads the model. The stage ends after the first training step |
| working 1 | 60 s | The job trains |
| paused | 120 s | The driver sends SIGTSTP to the workload step with `scancel -s TSTP`, and SIGSTOP 2 s later. These are the signals of `scontrol suspend` (paper, Section III-C). The stage starts at the SIGTSTP command |
| working 2 | 60 s | The driver sends SIGCONT. The stage starts at the SIGCONT command |
| to loaded | as needed | The driver asks the job to hold. The job reads the request after its current training step. With several GPUs, all processes hold after the same step. Not analysed |
| loaded, no work | 120 s | The job holds the model on the GPU and does nothing. The stage starts when the job confirms that it holds |
| working 3 | 60 s | The job trains again |
| ending | as needed | The job ends without saving |
| idle | 120 s | No program is loaded |

Other protocols:

- **`x1`** uses stages twice as long (work 120 s, others 240 s), as in the paper.
- **Reference runs** (`x2ref`, `x3ref`, `x4ref`): working for 180 s, then idle, never paused, two repetitions with the same seed.
- **Long pauses** (`x5`): working 60 s, one pause, working 60 s, idle.
- **Idle run:** one stage of 600 s.

**Repetitions.** Six per experiment. Repetition 0 warms the node up and is left out of every result. Five are measured.
The long pauses have three repetitions (120 s) or one (2100 s and 7200 s).

**Order and time.** The jobs run one after another in this order: environment record, `idle`, `x3ref`, `x3`, `x4ref`, `x4`, `x2ref`, `x2`, `x1`, `x5a`, `x5b`, `x5c`, `x5d`.
The time limits of the jobs add up to 15 h 5 min. The table is at the top of `power/campaign.sh`.

**Conditions recorded per run** (`conditions.txt`): job id, host, date, the command, other jobs on the node, login sessions on the node, ROCm and PyTorch versions.

## 7. Metrics

All definitions are implemented in `power/analyze.py` and tested against a made-up run with a known answer (`power/tests/test_analysis.py`).

| Metric | Definition |
|---|---|
| Power of a stage | Mean of the samples in the last 30 s of the stage. The three work phases of one repetition count as one value |
| Value of an experiment | Mean over the five measured repetitions. Reported with the lowest and the highest repetition |
| Sum of the sockets | The four socket readings of the same sample, added |
| Freed power | Working power minus paused power |
| Share | Freed power divided by working power |
| Idle gap | Paused power minus idle power |
| Time to fall | From the SIGTSTP command until the sum of the sockets has made 90% of the drop, and until it is within 5 W of the paused level |
| Time to return | From the SIGCONT command until the sum of the sockets is back at 90% of the drop above the paused level |
| Correct continuation | The loss of each training step of the paused run equals that of the never-paused run. The two never-paused repetitions are compared with each other as the noise level |
| Survival of a long pause | The job is alive after the pause, the step counter rises again, and the exit code is 0 |

The time of a signal is the moment before the `scancel` command, so the delay of Slurm (32 to 49 ms in the validation) is part of the time to fall.
Timing uses the socket counters. The node counter is too slow for it.

## 8. Quality checks

`power/check_run.py` checks every run and writes `check.txt`. A run with a FAIL line is not used.

- **Sampler:** the rate is as requested and not above 7 Hz, no holes, every counter has values, the full number of samples in every pause.
- **Protocol:** the same stages in every repetition, stage lengths within 2 s, all three signals sent and successful.
- **Workload:** no training step and no busy process between SIGSTOP and SIGCONT, steps in every work phase, no work during the whole loaded stage, all processes at the same step, exit code 0.
- **Power:** working above paused, paused not below idle, work phases within 5% of each other, repetitions within 5%, no socket idling more than 20% away from the others.
- **Node:** no other job and no login session.

Before a campaign, `bash power/selftest.sh` checks all scripts on any machine without a GPU in about three minutes.

## 9. Figures

`power/plot_traces.py` draws three figures per run into `<key>/analysis/`:

- **`trace_full`:** the whole run. The sum of the sockets and the node on top, the four sockets below. A strip names every stage, and each stage has its own shade. Dashed lines mark SIGTSTP and SIGCONT.
- **`trace_repetitions`:** all repetitions over each other, aligned at the start of the first work phase, with their mean and a band from the lowest to the highest. The warm-up repetition is dashed.
- **`trace_transitions`:** the 35 s around SIGTSTP and the 13 s around SIGCONT, for the sum and for each socket.

`power/paper_figure.py` draws the figure for the paper, `fig_paper`, for each run with a pause (`x1` to `x4`).
It is 7.16 in wide and 5.5 in high, with text of 8 pt or more at that size, and it can be read without the caption.

- **(a) How much:** power in each stage, for the sum of the four sockets and for the whole node. Bar: mean over the measured repetitions. Dots: single repetitions. Black line: lowest to highest. The freed power and its share are written next to the bars.
- **(b) and (c) How fast:** the sum of the sockets around SIGTSTP and around SIGCONT. Thick line: mean. Band: lowest to highest repetition. The time to 90% is marked with its median and range.
- It also writes `fig_paper.caption.txt` with every number of the figure.

`power/summarize_campaign.py` draws `fig_campaign`: bars for idle, loaded, working and paused, one panel per experiment, sockets next to the node, with the range over the repetitions.

## 10. Limits to state in the paper

- **One node** of this type. `node001` was down.
- **Pause by signals to the job step.** `scontrol suspend` needs operator rights. It sends the same signals and also freezes the control group of the job. That path is not covered.
- **Software path.** No DeepSpeed, no optimized hub kernels, rocBLAS instead of hipBLASLt. Training steps take 7 to 26 s (validation). Power levels hold for this configuration.
- **Sensors.** Built-in socket sensors and the BMC through Slurm, no external meter. The node value comes every 5 s.
- **Timing resolution** of 0.2 s, set by the sampler rate that does not disturb the node.
- **Loaded stage.** The job waits in a Python loop that checks a file five times a second. A job that waits differently may draw differently.
- **One model size and one dataset.**

## 11. Files of the setup

| File | Role |
|---|---|
| `power/campaign.sh` | Entry point: setup, submit, status, process. The table of experiments is at its top |
| `power/setup/get_wheels.sh`, `get_model.sh`, `install_node.sh`, `requirements.lock.txt` | Pinned offline installation |
| `power/capture_env.sh` | Writes `environment.md` |
| `power/run_states.sbatch` | One job for one experiment |
| `power/run_states.py` | Driver: stages and signals |
| `power/power_sampler.py` | Reads the counters |
| `power/train_instrumented.py`, `power/cpu_burn.py` | Workloads |
| `configs/power_lora.yaml`, `configs/power_full.yaml`, `configs/ddp4.yaml` | Training settings |
| `power/check_run.py`, `power/analyze.py`, `power/plot_traces.py`, `power/paper_figure.py`, `power/summarize_campaign.py` | Checks, numbers, trace figures, paper figure, summary |
| `power/selftest.sh`, `power/tests/` | Tests of the scripts |

## 12. Additions of 10 December 2026

### 12.1 The jobs in detail

Source: `power/figures_paper/workload_facts.md` (written by `power/workload_facts.py` on the node) and the files in `configs/`.

| | LoRA, 1 GPU (x2) | LoRA, 4 GPUs (x3) | Full-parameter, 4 GPUs (x4) |
|---|---|---|---|
| Model | Apertus 1.1 base, 3,825,361,968 weights, 24 layers, width 3072, 24 heads, vocabulary 131,072, bfloat16 | the same | the same |
| Data | 1,000 chat examples, 625 tokens on average (median 508), 2 examples cut at 4,096 tokens, 567,830 tokens per pass | the same | the same |
| Trained weights | 11,403,264 (0.298%) | 11,403,264 (0.298%) | 3,825,361,968 (100%) |
| LoRA | rank 8, alpha 16, dropout 0, all 145 linear layers | the same | none |
| Learning rate | 2e-4 | 2e-4 | 2e-5 |
| Batch per GPU | 4 | 4 | 2 |
| Examples per step | 4 | 16 | 8 |
| Steps per pass over the data | 250 | 63 | 125 |
| Steps in one repetition of the main protocol | 15 | 12 | 16 to 17 |
| Step time in the never-paused run, median [range] | 13.3 s [6.6 to 20.8] | 23.2 s [14.4 to 26.9] | 12.8 s [8.8 to 18.5] |
| Common | AdamW (fused), weight decay 0, gradient clipping 1.0, warm-up ratio 0.03, cosine schedule to 10% of the learning rate, gradient checkpointing, seed 42, loss logged every step, no checkpoint, no evaluation | the same | the same |
| Launch | one process | `accelerate launch`, 4 processes, bf16, no DeepSpeed | the same |

No job runs to its end: `max_steps` is 1,000,000 and the driver ends the job. Every repetition starts the job anew with the same seed.
The CPU job (x1) is `power/cpu_burn.py`: 96 processes, each in a loop of floating-point multiplications and additions.

### 12.2 Two more protocols

| Protocol | What it does | Options |
|---|---|---|
| `manypause` | One job, `CYCLES` pauses. Each work phase lasts `WORK` plus a random time of up to `WORK_JITTER` seconds, so the pauses fall on random moments of a training step | `PROTOCOL=manypause,REPS=1,WORK=40,WORK_JITTER=21,PAUSE_SECONDS=60,CYCLES=30,SEED=1` |
| `holdpause` | work, the job finishes its step and holds (`to_loaded`, `loaded`), paused, work | `PROTOCOL=holdpause,WORK=120,OTHER=60,PAUSE_SECONDS=300` |

Queue both for LoRA and full-parameter training with `PAUSETEST=1 bash power/campaign.sh submit <name>`. `AFTER=<job id>` starts the chain after another job.

### 12.3 More analysis scripts

| Script | Output |
|---|---|
| `power/pause_phase.py <runs> [--tail 20] [--out file]` | One line per pause: time in the training step, busy GPUs, paused, working and freed power at the sockets and at the node. Then the share of pauses with a busy GPU with its 95% interval |
| `power/activity.py --run "label=folder" ... --out file` | GPUs busy, GPU clock, memory clock and cores not idle in each state |
| `power/workload_facts.py` | Parameters, trainable parameters, tokens of the data, defaults of the trainer. Runs on the node |
| `power/predict_scale.py --x1 ... --x4 ... [--x3rate ... --x4rate ...] --out file` | The prediction for N nodes. With the rate runs it starts from the 30 pauses at random moments |

### 12.4 Limits added

- The node power of single pauses of 60 s is less exact than that of pauses of 120 s or more: the counter gives one value every 5 s.
- The rate of pauses with a busy GPU holds for this trainer, which collects numbers from all processes in every step.
- The check `check_run.py` reports one failure for a `manypause` run (the work phases differ in length by design).
