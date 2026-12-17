# How much power can Apertus fine-tuning free on a 4× MI300A node, and how fast?

A step-by-step guide for `node002` of the [hpcats cluster](https://hpc.dmi.unibas.ch/research/hpcats/) (partition `amd`, 4× AMD Instinct MI300A, 96 cores, Slurm).
It measures the power of an Apertus fine-tuning job when it works, when it is paused, when it is loaded without work, and when the node is idle.
The results support the paper *How Much Power and How Fast Can an HPC System Free in Response to Power Grid Demand?* (called "the paper" below).

**To run the campaign for the paper, you need only two things:** the four commands of `power/campaign.sh` (setup, submit, status, process) and the methods document [power/EXPERIMENTAL_SETUP.md](power/EXPERIMENTAL_SETUP.md).
This README is the longer guide: it explains each step, the reasons, and what to do when something fails.

## Campaign status

Last update: 15 December 2026. Update this table whenever a task changes state.
"Doing" means a job is queued or running on `node002`. Check it with `bash power/campaign.sh status campaigns/<name>` on hpcats.

| State | Task | Where, or how |
|---|---|---|
| done | Find the readable power counters on `node002` | `power/probe_node002_2026-12-08.md` |
| done | Get node power without the administrator (Slurm job energy) | Step 1, sampler option `--sstat` |
| done | Find a sampler rate that does not disturb the node (5 Hz) | Step 2 |
| done | Build the fine-tuning environment on the offline node | Step 3, `power/setup/` |
| done | Validate every script and the protocol, locally and on the node | `power/selftest.sh`, `power/validation_node002_2026-12-08.md` |
| done | Rehearse the whole chain with short states (campaign `rehearsal`, jobs 3438 to 3442) | all four runs passed their checks |
| done | Scripts for tables and figures, including the figure for the paper | `power/campaign.sh process`, `power/paper_figure.py` |
| done | Methods document | `power/EXPERIMENTAL_SETUP.md` |
| done | Draft of the mail to the administrators | `power/admin_request.md` |
| done | Campaign `paper_lora` (jobs 3443 to 3446): idle baseline, never-paused LoRA reference, LoRA on 4 GPUs with six repetitions. All checks passed with 0 failures | `campaigns/paper_lora/` |
| done | Fetch and process `paper_lora`. Figure for the paper for LoRA on 4 GPUs | `power/figures_paper/` (figure, caption, traces, summary, environment) |
| done | Campaign `paper_rest` (jobs 3447 to 3455): `x4ref`, `x4`, `x2ref`, `x2`, `x1`, `x5a`, `x5b`, `x5c`. Fetched and processed | [Results of the campaign](#results-of-the-campaign), `power/figures_paper/` |
| done | Campaign `paper_timeout` (job 3471): the pause of 2100 s again, with the timeout of the trainer raised to 10800 s (`x5d`). The job survived. Fetched and processed | [Results of the campaign](#results-of-the-campaign) |
| done | Campaign `paper_repeat` (jobs 3613 to 3618): repeats to reach five runs per experiment (`x5a`, idle run of 600 s, `x5d`, `x5b`, `x5c`). Fetched and processed | `campaigns/paper_repeat/`, `power/figures_paper/repeat_summary.md` |
| done | Campaign `paper_pause` (jobs 3619 to 3623): pause after a hold (`x3hold`, `x4hold`) and 30 pauses at random moments (`x3rate`, `x4rate`). Fetched and processed | `campaigns/paper_pause/`, `power/figures_paper/pauses_hold.md`, `pauses_rate.md`, `pause_summary.md` |
| done | Every pause of every run: where in the training step it fell, how many GPUs stayed busy, freed power | `power/figures_paper/pauses.md` and `.csv`, script `power/pause_phase.py` |
| done | Facts about the jobs: parameters, trainable parameters, tokens, trainer defaults | `power/figures_paper/workload_facts.md`, script `power/workload_facts.py` |
| done | Campaign `paper_repause` (jobs 3650 to 3653, submitted 10 December 2026. A first submission with a check after 4 s, jobs 3646 to 3649, was cancelled: at 4 s the GPUs still finish launched work): pause again when a GPU is busy, without a change to the job. `x3again` and `x4again`: 30 pauses at random moments with a check of the GPUs 10 s after SIGSTOP. `x3fix`: 10 pauses at the point of the step at which a GPU stays busy in most pauses. About 6 h | `REPAUSETEST=1 bash power/campaign.sh submit paper_repause`, options `REPAUSE_CHECK`, `REPAUSE_CONTINUE`, `REPAUSE_MAX` |
| done | Fetch and analyse `paper_repause`. With a check after 10 s and at most three tries, no GPU was busy at the end of any of the 60 random pauses (30 per job) and of the 10 pauses at the fixed point. The "Pending" note P1 in the annex is replaced by the results | `python3 power/repause_summary.py campaigns/paper_repause/x3again campaigns/paper_repause/x4again campaigns/paper_repause/x3fix`, `power/figures_paper/repause.md`, `power/figures_paper/pauses_repause.md` |
| done | Median instead of mean over the repetitions, with lowest and highest, in all tables, figures and the annex (agreed with the co-authors). The prediction for N nodes keeps the mean per node, because the power of nodes adds up | `power/summarize_campaign.py`, `paper_figure.py`, `activity.py`, `pause_phase.py`, `predict_scale.py` |
| done | Statement why the Slurm node power is not in the main text, and all results also at the sockets | annex, section "Node and Power Readings", `power/figures_paper/scale.md` |
| todo | Send the question on the Slurm energy counter to the Slurm user list, if the co-authors agree | draft in `power/slurm_users_question.md` |
| todo | Open experiments: P0 the node fully used, P1 pause again when a GPU is busy, P2 share of jobs paused (all on `node002`). P3 and P4 need `node001`. P5 and P6 need the administrator | table of open experiments in the annex, `power/PLAN_SCALING.md` |
| done | Activity of the GPUs and the cores in each state (GPUs busy, GPU clock, cores not idle), documented in the annex | `python3 power/activity.py --run "label=folder" ... --out power/figures_paper/activity`, result in `power/figures_paper/activity.md` and `.csv` |
| todo | Not queued: the LoRA job on four GPUs together with the CPU job on the free cores (the node fully used). Needs a new `EXP` in `power/run_states.sbatch` | placeholder P0 in the annex |
| todo | Decide with the co-authors how the main text reports the pauses with a busy GPU. The annex reports one value per pause, the rate (5 of 30 and 8 of 30) and the cause | [Results of 10 December](#results-of-10-december-2026), `annex_apertus.tex` |
| todo | Decide with the co-authors how the main text reports the timeout: the job aborts only when the pause is longer than the timeout and an exchange between the GPUs is open | the same section |
| done | Annex for the paper, complete with all runs up to 10 December 2026: node, jobs, experiments, power, activity, busy GPUs (cause and rate), times, long pauses, scaling, open experiments, limits. Two figures (LoRA and full-parameter). Not committed | `annex_apertus.tex` in the repository of the paper, numbers from `power/figures_paper/` (sources listed at the top of the annex) |
| todo | Send the mail to the administrators | `power/admin_request.md` |
| todo | One `scontrol suspend` cycle with the administrator (X6). The procedure is prepared and tested up to the administrator's step | `bash power/x6_suspend_test.sh start`, then send the printed command |
| todo | Put the results into `paper.tex` | Step 7 |
| todo | Commit the new files of this repository | nothing is committed yet |
| optional | Repeat on `node001` when it is back | Slurm showed it as `down` on 9 December and as `drained` on 10 December 2026 |
| optional | Power of a switched-off node, shutdown and boot time | needs the administrator |
| optional | Install DeepSpeed and repeat X4 with it | it has no binary wheel |

## Results of 10 December 2026

Two more campaigns on `node002`: `paper_repeat` and `paper_pause`. They change four statements of the first results below.
Sources: `power/figures_paper/pauses.md`, `pauses_rate.md`, `pauses_hold.md`, `repeat_summary.md`, `pause_summary.md`, `scale.md`, `workload_facts.md`.

**1. "4 of 5 pauses with a busy GPU" was not a rate.** The main protocol pauses after a fixed work time, so all its pauses fall on the same point of a training step.
At random moments of a step (30 pauses of 60 s per job), a GPU stayed busy in:

| Job | Pauses with a busy GPU | 95% interval | Pauses with 0, 1, 2, 3 busy GPUs | Sockets paused, mean [range] (W) | Freed at the sockets, mean (W) | Freed at the node, mean (W) |
|---|---|---|---|---|---|---|
| LoRA, 4 GPUs | 5 of 30 (17%) | 7% to 34% | 25, 0, 1, 4 | 377 [324 to 652] | 610 | 770 |
| Full-parameter, 4 GPUs | 8 of 30 (27%) | 14% to 44% | 22, 2, 2, 4 | 388 [324 to 701] | 569 | 710 |

**2. The cause is known for our jobs.** After the forward pass of every step, the trainer (trl 1.19.0, `sft_trainer.py`, lines 1735 to 1748) collects four numbers from all processes with `gather_for_metrics`.
A process that has sent its number waits on its GPU for the others. A pause during this collection leaves the waiting GPUs busy.
Evidence:
- The 26 pauses of the LoRA job at the fixed point: 0 busy GPUs at 3.7 to 3.9 s after the last step, 1 at 4.1 to 4.4 s, 2 at 4.5 to 4.8 s, 3 at 4.7 to 5.0 s. Sockets 324, 418, 515, 608 W. Never four.
- PyTorch names the open operation in every aborted job: `WorkNCCL(SeqNum=84, OpType=_ALLGATHER_BASE, NumelIn=1, NumelOut=4)`.
- After a hold between two steps, no GPU stayed busy in 5 of 5 pauses of each job. Sockets 320 to 323 W (LoRA) and 318 to 325 W (full-parameter) over pauses of 300 s.
- The job on one GPU has no such exchange: 0 of 6 pauses.

**3. A long pause aborts the job only when an exchange is open.** Five pauses per line, LoRA on 4 GPUs:

| Pause | Timeout | Pauses with a busy GPU | Outcome |
|---|---|---|---|
| 120 s | 1800 s | 5 of 5 | continued, 5 of 5 |
| 2100 s | 1800 s | 4 of 5 | aborted, 4 of 5. The pause without a busy GPU continued |
| 7200 s | 1800 s | 5 of 5 | aborted, 5 of 5 |
| 2100 s | 10800 s | 5 of 5 | continued, 5 of 5 |

**4. Scaling now starts from the 30 random pauses.** 100 nodes with LoRA jobs: working 202 kW, freed 77 kW at the mean, 74 to 79 kW if the nodes behave independently, 25 to 102 kW if all behave alike. One megawatt needs about 1,300 nodes (LoRA), 1,400 (full-parameter) or 1,100 (CPU job).

**Also new:**
- Idle node, five runs of 600 s: sockets 318 W [315 to 321], node 1076 W [1058 to 1093].
- Time to 90% of the drop after a hold: 2.4 s (LoRA) and 2.5 s (full-parameter). The hold itself took 50 s and 12 s, and the job must support it.
- The jobs: Apertus 1.1 has 3,825,361,968 weights. LoRA trains 11,403,264 of them (0.3%). The data have 1,000 examples with 625 tokens on average.

## Results of the campaign

First results. Three campaigns on `node002`, 8 and 9 December 2026: `paper_lora`, `paper_rest` and `paper_timeout` (one run). Read them with the four corrections of the section above. Five measured repetitions per experiment, after one warm-up.
All numbers below are in `power/figures_paper/campaign_summary.md` and `.csv`. Mean, with the lowest and highest repetition in brackets.
The raw data are in `campaigns/` on hpcats and on the laptop that fetched them. They are not in git.

**How much (W).** Sockets: sum of the four socket sensors. Node: the whole node, from the energy counter of Slurm.

| Experiment | Level | Idle | Loaded, no work | Working | Paused | Freed by the pause | Share of working |
|---|---|---|---|---|---|---|---|
| X1 96 busy cores | sockets | 320 [319 to 323] | 323 [322 to 325] | 964 [907 to 981] | 322 [320 to 325] | 642 [582 to 661] | 66.6% |
| | node | 1061 [1043 to 1084] | 1066 [1047 to 1077] | 2003 [1825 to 2057] | 1079 [1060 to 1115] | 923 [765 to 992] | 46.0% |
| X2 LoRA, 1 GPU | sockets | 327 [320 to 353] | 326 [324 to 332] | 507 [503 to 517] | 325 [319 to 336] | 182 [169 to 196] | 36.0% |
| | node | 1085 [1060 to 1128] | 1089 [1068 to 1133] | 1325 [1299 to 1357] | 1109 [1075 to 1144] | 216 [191 to 282] | 16.3% |
| X3 LoRA, 4 GPUs | sockets | 326 [320 to 339] | 488 [459 to 498] | 984 [981 to 985] | 533 [325 to 610] | 450 [374 to 655] | 45.8% |
| | node | 1117 [1070 to 1143] | 1362 [1306 to 1410] | 1993 [1943 to 2040] | 1434 [1131 to 1555] | 559 [389 to 862] | 28.0% |
| X4 full-parameter, 4 GPUs | sockets | 321 [319 to 323] | 484 [457 to 500] | 945 [938 to 953] | 476 [328 to 605] | 469 [348 to 611] | 49.7% |
| | node | 1071 [1062 to 1077] | 1334 [1308 to 1356] | 1952 [1938 to 1973] | 1372 [1153 to 1582] | 581 [366 to 785] | 29.8% |

**How fast (s).** Median, with the range. Measured on the sum of the sockets, at a resolution of 0.2 s.

| Experiment | SIGTSTP to 90% of the drop | SIGCONT back to 90% |
|---|---|---|
| X1 96 busy cores | 2.60 [2.42 to 2.65] | 0.44 [0.42 to 0.47] |
| X2 LoRA, 1 GPU | 2.78 [1.13 to 2.87] | 0.20 [0.15 to 0.29] |
| X3 LoRA, 4 GPUs | 5.13 [4.83 to 5.83] | 0.73 [0.65 to 0.75] |
| X4 full-parameter, 4 GPUs | 3.19 [2.51 to 3.59] | 0.40 [0.18 to 0.41] |

The 90% refers to the paused level of the same repetition. It is the time to reach the plateau, wherever the plateau lies.

**What the results say:**

- **A paused CPU job and a paused one-GPU job bring the sockets back to idle power.** X1: 322 W paused against 320 W idle. X2: 325 W against 327 W.
- **A paused four-GPU job often does not.** In 4 of 5 pauses, for LoRA and for full-parameter training alike, one to three GPUs stayed at 100% busy for the whole pause of 120 s, although no process ran. The sockets then drew 585 W (LoRA) and 513 W (full-parameter), against 325 W and 328 W when all GPUs came to rest. The cause is not investigated.
- **The same holds for long pauses.** In the pauses of 2100 s and 7200 s the sockets still drew 514 W and 513 W in the last 30 s.
- **The whole node frees more watts than the sockets show, but a smaller share.** The node draws about 1060 to 1120 W when idle, of which the four sockets are about 320 W.
- **A loaded four-GPU job that does no work is not at idle.** 488 W (LoRA) and 484 W (full-parameter) at the sockets, against about 325 W idle.
- **The time to free power is set by Slurm's two seconds plus the GPUs.** Processes stop at SIGSTOP, 2 s after SIGTSTP. In the median the drop then takes 0.6 s (X1) to 3.1 s (X3) more.
- **A paused job computes the same.** The loss of every step equals that of the never-paused run, in all five repetitions of X2, X3 and X4. Two never-paused runs are identical too.
- **A multi-GPU job does not survive a pause longer than 1800 s.** After the pauses of 2100 s and 7200 s, the communication watchdog of PyTorch aborted all four processes when the job continued ("Watchdog caught collective operation timeout ... ran for 2098013 milliseconds", timeout 1800000 ms). The pauses of 120 s were survived in 3 of 3 runs. The timeout is the `ddp_timeout` of the trainer.
- **A longer timeout avoids this.** With `--ddp_timeout 10800`, the same job survived the pause of 2100 s (`x5d`, one run): no watchdog message, training went on from step 4 to step 7, exit code 0. A site that pauses jobs must set this timeout above the longest pause it plans.

**Faults of the instruments, to mention:**

- In `x5b`, the energy counter of Slurm went wrong from about 1986 s into the run, 1859 s into the pause. Its steps grew by about 7 kJ at every reading, which is the normal energy of one reading interval, until they would have meant up to 88 kW. The counter never went down, and the runs `x5c` and `x1` passed the same counter values without a fault, so it is not an overflow. It looks as if each reading added the energy since a fixed earlier moment. The analysis leaves out all node readings from one minute before the first reading above 5000 W, and `check.txt` reports it. The socket power of that run is not affected. The cause is a question to the administrators.
- The checker warns where repetitions differ by more than 5%. For the paused state of X3 and X4 this is the effect described above, not a fault.

**Figures** in `power/figures_paper/`, each with a caption file that holds its numbers:

| File | Content |
|---|---|
| `x3_lora_4gpu.pdf`, `x4_full_4gpu.pdf`, `x2_lora_1gpu.pdf`, `x1_96_cores.pdf` | One figure per experiment: how much (a), how fast at the pause (b) and at the continuation (c), with mean and variation |
| `fig_campaign.pdf` | Power per state for the four experiments, sockets next to the whole node |
| `x3_lora_4gpu_trace_*.pdf` | The traces of the LoRA run with every stage marked |
| `campaign_summary.md`, `.csv`, `.tex`, `campaign_timing.csv` | The tables |
| `paper_lora_environment.md`, `paper_rest_environment.md`, `paper_timeout_environment.md` | Hardware and software of each campaign |

## Run the campaign and get the results

Everything for the paper goes through one script. The details of the setup are in [power/EXPERIMENTAL_SETUP.md](power/EXPERIMENTAL_SETUP.md).

**On hpcats** (login node, in the folder of this repository, at the moment `~/apertus-power-validate`):

```bash
bash power/campaign.sh setup                      # once. Already done on 8 December 2026
bash power/campaign.sh submit paper               # all experiments as one chain of jobs, up to 14 h
bash power/campaign.sh status campaigns/paper     # every line should end with "complete"
```

Useful variants of `submit`:

```bash
ONLY="idle x3ref x3" bash power/campaign.sh submit paper_lora    # only some experiments
QUICK=1 bash power/campaign.sh submit                            # rehearsal of about one hour, not for the paper
```

The experiments and their settings are the table at the top of `power/campaign.sh`.

**On your laptop** (in the folder of this repository, on the university network or VPN, with `python3` and matplotlib):

```bash
# 1. is everything done?
ssh hpcats-login-arm.dmi.unibas.ch 'cd ~/apertus-power-validate && bash power/campaign.sh status campaigns/paper_lora'

# 2. copy the campaign folder: raw data, logs and the record of the environment, without the large training logs
mkdir -p campaigns
rsync -a --exclude workload.log "hpcats-login-arm.dmi.unibas.ch:apertus-power-validate/campaigns/paper_lora" campaigns/

# 3. check, analyse and draw everything
bash power/campaign.sh process campaigns/paper_lora
```

Keep the quotes around the `host:path` argument of `rsync`. zsh misreads it without them.
You can also run step 3 on hpcats. It then goes through `srun` to the node, so it waits while other jobs use the node.

**What you get** in `campaigns/<name>/`:

| What | Where |
|---|---|
| Tables for the paper: power per state, timing, quality of the runs, long pauses | `summary.md`, `summary.csv`, `summary.tex`, `timing.csv` |
| Overview figure, all experiments | `fig_campaign.pdf` |
| Figure for the paper for one experiment (how much, how fast, mean and variation), with its caption | `<key>/analysis/fig_paper.pdf`, `fig_paper.caption.txt` |
| Traces of one run: whole run, repetitions over each other, seconds around pause and continue | `<key>/analysis/trace_full.pdf`, `trace_repetitions.pdf`, `trace_transitions.pdf` |
| All counters of one run | `<key>/analysis/summary.md` |
| Protocol checks of one run. Do not use a run with a FAIL line | `<key>/check.txt` |
| Hardware, software versions, model revisions, checksums of the scripts | `environment.md` |
| Experiment, settings and job id of every run | `manifest.tsv` |

`<key>` is the experiment: `idle`, `x1`, `x2`, `x3`, `x4`, `x5a`, `x5b`, `x5c`, and `x2ref`, `x3ref`, `x4ref` for the never-paused runs.

To draw one figure again, for example with another title:

```bash
python3 power/paper_figure.py campaigns/paper_lora/x3 --label "Apertus 1.1 4B, LoRA fine-tuning on 4 GPUs"
python3 power/plot_traces.py campaigns/paper_lora/x3
```

The folder `campaigns/` is in `.gitignore`. Copy the figures you want into the repository of the paper.
Processing is repeatable: the raw data stay in the folder, and `process` computes everything again from them.

## Contents

- [Campaign status](#campaign-status)
- [Results of the campaign](#results-of-the-campaign)
- [Run the campaign and get the results](#run-the-campaign-and-get-the-results)

1. [What we want to find out](#1-what-we-want-to-find-out)
2. [What you need to know about the node](#2-what-you-need-to-know-about-the-node)
3. [The files](#3-the-files)
4. [Step 0: get on the node](#step-0-get-on-the-node)
5. [Step 1: which power counters can I read?](#step-1-which-power-counters-can-i-read)
6. [Step 2: how often do the counters update, and how fine are they?](#step-2-how-often-do-the-counters-update-and-how-fine-are-they)
7. [Step 3: set up the fine-tuning environment](#step-3-set-up-the-fine-tuning-environment)
8. [Validate before you measure](#validate-before-you-measure)
9. [Step 4: idle baseline](#step-4-idle-baseline)
10. [Step 5: the experiments](#step-5-the-experiments)
11. [Step 6: analysis](#step-6-analysis)
12. [Step 7: what goes into the paper](#step-7-what-goes-into-the-paper)
13. [Troubleshooting](#troubleshooting)

## 1. What we want to find out

The paper tested the MI300A with one GPU, a ResNet-50 training job and a synthetic benchmark (paper, Table I and Section IV-C).
Its limitations section names what is missing.
This guide closes four of these gaps with a real language-model workload.

| Question | Why the paper needs it | Experiment |
|---|---|---|
| Which power counters can a normal user read on this node? At what rate and resolution? | The paper reads "the built-in power sensor, once per second". A reviewer can ask what the sensor covers and how fast it is. | Steps 1 and 2 |
| What are the idle, loaded, working and paused power, per socket and for the node? | The paper reports one socket. It says "we use one GPU of each type" as a limitation. | X2, X3, X4 |
| What does the whole node draw, not only the sockets? | A request from the power grid is about the power of the node. The paper reads socket sensors on the MI300A (Table III). | Step 1 (BMC), all experiments |
| Does a paused job on four GPUs fall to idle power, and how fast? | "We did not test jobs with GPUs on several nodes", and all GPU jobs used one GPU except one NCCL test (paper, Section V). | X3, X4 |
| Does a multi-GPU job on AMD survive a long pause? | The paper tested the library timeout only with NCCL on two NVIDIA A100 (Section IV-C). | X5 |
| Does the job continue correctly? | The paper compares the loss step by step with a run that was never paused. | X2 to X4 with a reference run |

The three numbers the paper needs from every experiment:

- **How much:** working power minus paused power. This is what a pause frees.
- **The idle gap:** paused power minus idle power. If it is zero, the pause frees all it can.
- **How fast:** seconds from the stop signal until the power is down, and from the continue signal until it is back.

## 2. What you need to know about the node

**An MI300A is an APU.**
One socket holds processor cores and a GPU, and both share the same memory.
`node002` has four such sockets.
There is no separate "host CPU": the 96 cores are the processor part of the four sockets.

**We measure at the level of the socket and of the node.**
For demand response, what counts is the power of the whole node, because this is what the site frees.
A finer split between the GPU and the cores of one socket is not needed.
So the two levels that matter are:

1. **Socket:** four values, one per MI300A, each with its cores and its GPU. The paper already reports the MI300A this way ("the power is that of the whole socket", Table III).
2. **Node:** one value from the BMC, at the power supply. It adds what the sockets do not show, for example fans, drives and the network card. On hpcats you get it without the administrator, from Slurm: `sstat` on the batch step of your own job (sampler option `--sstat`, on by default).

The sum of the four sockets is the fast counter for the timing. The node energy from Slurm is the level that matters for the power grid.
It is lower than the node power, so say which one a number is.

**Never add two counters before you know what each one covers.**
A GPU sensor and a CPU energy counter of the same socket may both include the cores.
The analysis script reports counters side by side and adds only the four sockets of one counter type.

**Where power can be read.** From the fastest and finest to the slowest and coarsest:

| Layer | Counter | Typical access | What it covers |
|---|---|---|---|
| GPU driver (`amdgpu`) | `/sys/class/hwmon/hwmon*/power1_average` or `power1_input`, in microwatts | readable by users | GPU, or the whole socket on an APU |
| GPU tools | `amd-smi metric -p`, `rocm-smi --showpower` | users, some fields need root | same sensor, slower to call |
| CPU energy (RAPL) | `/sys/class/powercap/*/energy_uj`, or hwmon `amd_energy` | often root only | processor cores and package, as an energy counter |
| CPU management (HSMP) | `/dev/hsmp`, through `amd-smi` | root or a group | socket power from the firmware |
| Node (BMC) | `ipmitool dcmi power reading`, Redfish | admin, or a read-only account | the whole node at the power supply, including fans and memory |
| Slurm | `scontrol show node` (`CurrentWatts`), `sstat` | users, if the site enabled it | whatever source the site configured |

An energy counter gives joules, not watts.
Power is the difference between two readings divided by the time between them.

## 3. The files

| File | What it does |
|---|---|
| `power/probe_counters.sh` | Step 1. Lists every counter and whether you can read it |
| `power/power_sampler.py` | Records all readable counters to a CSV. Also runs the rate test of step 2 |
| `power/run_states.sbatch` | One Slurm job per experiment. Starts the sampler and the driver |
| `power/run_states.py` | The driver. Starts the workload and walks it through the states |
| `power/train_instrumented.py` | Apertus fine-tuning as in `sft_train.py`, with step and loss logs and a control file |
| `power/cpu_burn.py` | CPU-only workload for X1 |
| `power/check_run.py` | Checks that a run followed the protocol. Run it after every job |
| `power/analyze.py` | Turns a run folder into tables, timing numbers and a figure |
| `power/plot_traces.py` | Draws the power traces of a run with every stage marked: the whole run, the repetitions over each other, and the seconds around pause and continue |
| `power/paper_figure.py` | The figure for the paper for one run: how much and how fast, mean and variation, with a caption file |
| `power/pause_phase.py` | Every pause of a run: time in the training step, GPUs that stayed busy, power of the sockets |
| `power/activity.py` | What the GPUs and the cores do in each state: GPUs busy, clocks, cores not idle |
| `power/predict_scale.py` | From one socket to one node to many nodes: the scaling table for the paper |
| `power/PLAN_SCALING.md` | Plan of the experiments that turn the prediction for many nodes into a measurement |
| `power/figures_paper/` | Results of the campaign `paper_lora`: the figure for the paper with its caption, the trace figures, the summary tables and the record of the environment |
| `power/figures_validation/` | Example figures from the validation runs on `node002` |
| `power/pause.sh`, `power/resume.sh` | Pause and continue a job step by hand |
| `power/x6_suspend_test.sh` | X6: starts the two jobs for the test with `scontrol suspend` and prints the command for the administrator |
| `power/admin_suspend_cycle.sh` | For the administrator: six cycles of `scontrol suspend` and `scontrol resume` on one job |
| `power/admin_request.md` | Template to request the permissions you miss |
| `power/campaign.sh` | Entry point for the whole campaign: setup, submit, status, process |
| `power/EXPERIMENTAL_SETUP.md` | The experimental setup in detail, for the paper and for repeating the runs |
| `power/summarize_campaign.py` | Tables and overview figure of a whole campaign |
| `power/capture_env.sh` | Records hardware, software versions and checksums of a campaign |
| `power/selftest.sh` | Validates every script on your laptop with a simulated counter |
| `power/tests/test_analysis.py` | Tests `analyze.py` on a made-up run whose answer is known |
| `power/tests/fake_train.py` | Stand-in for the training job, for tests without PyTorch |
| `power/tests/gpu_check.py` | Times each ingredient of a training step on the GPU. For the case that training is slow or hangs |
| `power/setup/get_wheels.sh`, `get_model.sh`, `install_node.sh` | Step 3. Download on the login node, install on `node002` without internet |
| `power/validation_node002_2026-12-08.md` | Record of the validation runs on `node002` |
| `configs/power_lora.yaml`, `configs/power_full.yaml` | The repo configs, adapted for ROCm and for the tests |
| `configs/ddp4.yaml` | 4 GPUs without DeepSpeed |

`sft_train.py`, `README.md` and the original configs are unchanged.

**How a run works.**
The Slurm job has two parts.
The sampler and the driver run in the batch script.
The workload runs as its own job step, started with `srun`.
To pause, the driver sends the stop signals only to the workload step.
The sampler keeps running and sees the power fall.

Each repetition passes through the states of the paper (Table I):

```
startup -> work1 -> paused -> work2 -> to_loaded -> loaded -> work3 -> ending -> idle
            60 s    120 s     60 s                  120 s     60 s               120 s
```

- **work:** the job trains.
- **paused:** the job got SIGTSTP, and SIGSTOP two seconds later. This is what `scontrol suspend` sends (paper, Section III-C). The state starts when the driver gives the SIGTSTP command, so the fall of the power belongs to the paused state and not to the work phase before it.
- **to_loaded:** the driver has asked the job to hold. The job reads the request only between two training steps, and a step takes up to 26 s on this node. With several GPUs, all processes hold after the same step. This state is not analysed.
- **loaded:** the job holds the model on the GPU but does no work. It starts when the job confirms that it holds. It tells us whether the pause or the loaded program causes an idle gap.
- **idle:** the job has ended. No program is on the GPU.

A run has six repetitions. The first one warms the node up and is left out of the results.

## Step 0: get on the node

Log in to a login node. On 8 December 2026 `hpcats-login-arm.dmi.unibas.ch` accepted my key and `hpcats-login-amd.dmi.unibas.ch` did not. Jobs for `node002` can be submitted from either.

```bash
# What does Slurm know about the node?
sinfo -p amd -N -o "%N %T %c %m %G"
scontrol show node node002

# How does this site name GPUs? Look at the Gres line.
scontrol show node node002 | grep -i gres

# How does Slurm stop jobs, and does it collect energy?
scontrol show config | grep -E -i "ProctrackType|AcctGatherEnergyType|JobAcctGatherFrequency"
```

Write down three things:

- **The Gres name.** The scripts assume `--gres=gpu:1` and `--gres=gpu:4`. If the line says something else, for example `gpu:mi300a:4`, change `#SBATCH --gres` in `power/run_states.sbatch` and pass `GRES_ONE` and `GRES_ALL` (see the header of that file).
- **`ProctrackType`.** With `proctrack/cgroup`, `scontrol suspend` freezes the control group of the job. This matters for X6.
- **`AcctGatherEnergyType`.** If it is not `none`, Slurm already reads a power source. Ask which one.

Then open a shell on the node. Use it for steps 1 and 2.

```bash
srun -p amd -w node002 --exclusive --gres=gpu:4 --time=01:00:00 --pty bash
hostname          # must print node002
cd /path/to/apertus-finetuning-recipes-isc
```

`--exclusive` matters for all measurements. Another job on the node changes the idle power.

## Step 1: which power counters can I read?

Run the probe on the node. It only reads.

```bash
bash power/probe_counters.sh | tee probe_node002.md
```

Each line ends in one of three results:

- **OK:** the counter exists and you can read it.
- **MISSING:** the driver or tool is not there.
- **DENIED:** it exists, but your user may not read it.

Then see what the sampler will record:

```bash
python3 power/power_sampler.py --list
```

**What the probe found on `node002` on 8 December 2026.**
The full output is in `power/probe_node002_2026-12-08.md`. Run the probe again before your experiments, because settings change.

| Counter | Level | As a normal user |
|---|---|---|
| `amdgpu` hwmon `power1_input`, label `PPT`, one per MI300A | socket | **Readable.** Resolution 1 W. At idle the value changed every 4 to 10 ms (median, rate test of 6 s per counter), so the sensor is fast enough for sub-second timing |
| `amd-smi metric -p`, `rocm-smi --showpower` (ROCm 7.2.1) | socket | Readable |
| GPU clock (`freq1_input`), `gpu_busy_percent` | socket | Readable |
| CPU idle states (`cpuidle`: POLL, C1, C2) | cores | Readable |
| RAPL `energy_uj` (4 packages), MSR | cores | Denied, root only. Not needed for socket and node level |
| BMC (`/dev/ipmi0`) | node | Denied, root only. `ipmitool` is not installed for users |
| Slurm `CurrentWatts` (`scontrol show node`) | node | Readable but constant. Do not use it |
| Slurm job energy (`sstat -j <jobid>.batch -o ConsumedEnergyRaw`) | node | **Readable, and fresh at every call.** Energy of the whole node in joules since the job started. Slurm reads it from the BMC (`acct_gather_energy/ipmi`). The sampler records it with `--sstat` |

So the socket level works today without any request.
Both levels work without any request. A direct BMC reading would only be a second source for the node level.
`node001`, the other MI300A node, was down on that day (`sinfo -R`: "Node unexpectedly rebooted", since 25 November 2026).
The GPUs are named `gpu:mi300a:4` in Slurm. `--gres=gpu:4` matches them.

**Fill in this table.** It is the answer to "which counters, and at what granularity".

| Counter | Scope (GPU, cores, socket, node) | Readable as user? | Result of the probe |
|---|---|---|---|
| `amdgpu` hwmon `power1_average` / `power1_input`, one per socket | | | |
| `amd-smi metric -p` | | | |
| RAPL `energy_uj` or `amd_energy`, per socket | | | |
| `amd_energy`, per core | | | |
| HSMP socket power (`/dev/hsmp`) | | | |
| BMC node power (`ipmitool dcmi power reading`) | | | |
| Slurm `CurrentWatts` | | | |
| GPU clock (`freq1_input`) | | | |
| CPU idle-state residency (`cpuidle`) | | | |

**The minimum you need:** one socket-level counter for each of the four sockets (the `amdgpu` lines), and, if possible, the node power from the BMC.
Everything else in the table is a bonus.

**Optional: check that the socket sensor includes the cores.**
The paper says it does on this node type. This short test confirms it for `node002`.
It loads only the processor cores and watches the GPU sensor of each socket:

```bash
# sensors once per second for 90 s
python3 power/power_sampler.py --out /tmp/$USER/cover.csv --hz 1 --duration 90 &

# 30 s idle, then 30 s with all cores busy and no GPU work, then 30 s idle
sleep 30; POWER_RUN_DIR=/tmp/$USER/burn python3 power/cpu_burn.py --seconds 30; sleep 30

column -s, -t /tmp/$USER/cover.csv | less
```

If the `amdgpu` power rises in the middle 30 s, the sensor covers the whole socket, cores included.
If it stays flat, it covers only the GPU part. Then the cores need a CPU energy counter as well, so that the socket value is complete.

**If something is DENIED:** open `power/admin_request.md`, keep the matching items, paste the probe lines, and send it.
The typical cases:

| Probe line | What it usually means | What to request |
|---|---|---|
| `powercap ... DENIED` | The kernel makes `energy_uj` root-only | Read access for your user on `node002` |
| `amd_energy hwmon MISSING` | The module is not loaded | Load it, if available for the kernel |
| `perf stat power/energy-pkg/ DENIED` | `perf_event_paranoid` is too strict | A lower value, or `CAP_PERFMON` |
| `HSMP device DENIED` | `/dev/hsmp` is for root | Read access |
| `ipmitool dcmi power reading DENIED` | No access to `/dev/ipmi0` | Read access, or a read-only BMC account |

You can run all experiments with the `amdgpu` counters alone.
None of these requests is needed on hpcats, because Slurm's job energy gives the power of the whole node (`--sstat`).
The CPU counters matter only if the socket sensor turns out not to include the cores.

## Step 2: how often do the counters update, and how fine are they?

A counter can be read a thousand times per second and still change only once per second.
The rate test reads each counter as fast as it can for ten seconds and times the changes.

```bash
python3 power/power_sampler.py --rate-test --out rate_node002.md
```

The table has one line per counter:

| Column | Meaning |
|---|---|
| reads/s, read cost | How fast the file can be read. This limits the sampler, not the sensor |
| update period (median, min, max) | How often the value really changes. **This is the true sampling period of the sensor** |
| smallest step | The resolution. For a power counter in microwatts, the smallest change it shows. For an energy counter, the smallest energy step |

How to use the result:

- **Choose the sampler rate, and stay at 7 Hz or below.** The scripts default to 5 Hz. See the box below.
- **Know your timing resolution.** If the GPU sensor updates once per second, "the power fell within 2 s" has an uncertainty of one second. Report this next to the timing numbers.
- **Energy counters:** at sampling period T, the power resolution is the smallest step divided by T. A counter with coarse steps needs a longer T.
- **Averaging sensors:** `power1_average` is a mean over a window. A window of one second smears a fast drop over one second. If `power1_input` exists as well, it is the instantaneous value. Use it for the timing.

> **The sampler changes what it measures if it reads too fast (found on `node002`, 8 December 2026).**
> A process that reads `amdgpu` sensor files 10 times a second or more keeps its own socket out of deep idle.
> That socket then reads about 46 W more, and its memory clock is 1283 MHz instead of about 900 MHz.
> It does not matter which GPU's file the process reads. Up to 7 Hz there is no effect. Plain wake-ups at 10 Hz without a sensor read have no effect either.
> The record is in `power/validation_node002_2026-12-08.md` (jobs 3430 and 3431).
> At 10 Hz the idle, paused and loaded power of one socket were about 46 W too high, and the freed power of that socket about 46 W too low.
> `power_sampler.py` warns above 7 Hz, and `check_run.py` warns when one socket idles far above the others.
> The rate test of this step reads as fast as it can, so do not take power levels from it.

The slow sources (Slurm node energy, BMC, `amd-smi`) are external commands.
The sampler calls them every five seconds (`--slow-period`).
Time one call to see whether you can go faster:

```bash
time ipmitool dcmi power reading
time amd-smi metric -p --json > /dev/null
```

## Step 3: set up the fine-tuning environment

Two facts about hpcats shape this step (checked on 8 December 2026):

- `node002` has no internet access. The login node has.
- The login node `hpcats-login-arm` is an ARM machine. `node002` is x86_64. An environment built on the login node does not run on `node002`.

So download on the login node, into your home directory, which both machines share. Then install on `node002` without internet.
Do this once, from the folder of this repository on hpcats.

```bash
# on the login node (internet): about 6 GB of wheels, about 8 GB of model
bash power/setup/get_wheels.sh        # PyTorch 2.14.1 for ROCm 7.2, TRL, PEFT, ... as x86_64 wheels into ./wheels
bash power/setup/get_model.sh         # model, chat template, dataset into ./hf_cache

# on node002 (no internet): builds ./apertus and prints the versions and the four GPUs
srun -p amd -w node002 --gres=gpu:4 --cpus-per-task=24 --time=00:30:00 power/setup/install_node.sh
```

`install_node.sh` must end with a line like this one (8 December 2026):

```
torch 2.14.1+rocm7.2 hip 7.2.53211 gpus 4
```

If the node gets another ROCm version (`amd-smi version`), set `TORCH` and `INDEX` for `get_wheels.sh`. The builds are listed on <https://download.pytorch.org/whl/>.
`run_states.sbatch` activates `./apertus` and uses `./hf_cache` by itself.

**Four settings that this node needs.** `run_states.sbatch` sets the three variables. For commands that you type yourself, export them first:

```bash
source apertus/bin/activate
export HF_HOME=$PWD/hf_cache HF_HUB_OFFLINE=1 USE_HUB_KERNELS=NO TORCH_BLAS_PREFER_HIPBLASLT=0
```

| Setting | Why | What happens without it |
|---|---|---|
| `TORCH_BLAS_PREFER_HIPBLASLT=0` | PyTorch then uses rocBLAS for matrix products. With the default library (hipBLASLt), each linear layer needed about one second in the bfloat16 backward pass | The training looks hung: one busy core, GPU at 0%, no step in six minutes |
| `USE_HUB_KERNELS=NO` | The model code wants optimized kernels from the Hugging Face hub. The node can't download them | The job ends with "Version 3 of 'kernels-community/aiter-rope' is not available in the local cache" |
| `HF_HUB_OFFLINE=1`, `HF_HOME` | No internet on the node | The job waits for the network and fails |
| Tokenizer of the Instruct model | `swiss-ai/Apertus-v1.1-4B` is a base model. Its tokenizer has no chat template, but the dataset is a chat dataset. `train_instrumented.py` therefore loads the tokenizer of `swiss-ai/Apertus-v1.1-4B-Instruct`. Both have the same vocabulary file. The model weights stay those of the base model | The job ends with "tokenizer.chat_template is not set" |

The last point also applies to `sft_train.py` of this repository with the base model.
`deepspeed` has no wheel and is not installed. X4 therefore uses `FULL_LAUNCH=ddp4` until someone builds it on the node.

**If the training seems to hang:** `power/tests/gpu_check.py` times each ingredient of a training step and names the slow one.
`pkill -USR1 -f train_instrumented.py` on the node prints into the log where the job stands.

**Smoke test: 20 steps on one GPU.** It also tells you how long the model takes to load.

```bash
srun -p amd -w node002 --gres=gpu:1 --cpus-per-task=24 --time=00:30:00 \
  env POWER_RUN_DIR=runs/smoke python power/train_instrumented.py \
  --config configs/power_lora.yaml --max_steps 20
cat runs/smoke/loss_rank0.csv         # 20 lines with a loss
```

On 8 December 2026 this took 325 s: 20 steps of 7 to 24 s each (LoRA, batch of 4, up to 4096 tokens, one MI300A).
A step is long, so two things follow for the protocol. The job reads the control file only between steps, so it enters the loaded state up to one step late. And a work phase of 60 s holds only a few steps.

The script prints lines that start with `[power]`: the PyTorch and ROCm versions, the GPUs it sees, whether a multi-GPU backend is available, and the timeout `ddp_timeout`. Keep them. X5 needs the timeout.

**Three differences to the main README, and why:**

- **Attention:** the configs use `attn_implementation: sdpa`. The repo default, `vllm-flash-attn3`, is a CUDA kernel.
- **No end:** `max_steps` is very large. The driver ends the job when the states are done.
- **No saving:** nothing is written to disk during a run, so disk activity does not disturb the power.

**Check that the loss is repeatable.** The comparison "paused run equals never-paused run" only means something if two never-paused runs are equal.

```bash
for i in a b; do
  srun -p amd -w node002 --gres=gpu:1 --cpus-per-task=24 --time=00:30:00 \
    env POWER_RUN_DIR=runs/det_$i python power/train_instrumented.py \
    --config configs/power_lora.yaml --max_steps 50
done
diff runs/det_a/loss_rank0.csv runs/det_b/loss_rank0.csv && echo "identical"
```

If the two differ in the last digits, see [Troubleshooting](#troubleshooting).

## Validate before you measure

Do this once before the first experiment, and again after every change to a script.
It costs about 20 minutes and protects hours of node time.

**1. On your laptop (3 minutes, no cluster, no GPU, no PyTorch).**

```bash
bash power/selftest.sh
```

It must end with `SELF-TEST PASSED`. It does four things:

| Part | What it proves |
|---|---|
| Syntax | Every script and config can be read |
| `tests/test_analysis.py` | `analyze.py` returns the right numbers. The test builds a run with known power levels and a known shape of the fall, and compares every result: power per state, freed power, share, idle gap, the three timing numbers, and that repetition 0 is left out |
| Chain with a simulated counter | The sampler, the driver and the workloads work together for every protocol (`states`, `reference`, `longpause`, `idle`). The stand-in training job uses the real callback of `train_instrumented.py`. The paused run must log the same loss as the reference run |
| A broken run | `check_run.py` rejects a run whose sampler stood still during the pause |

**2. On `node002` (15 minutes, no GPU work, no PyTorch).**
Two short jobs with real counters and real Slurm signals:

```bash
mkdir -p logs runs
sbatch --time=00:10:00 --export=ALL,EXP=idle,REPS=2,OTHER=40 power/run_states.sbatch
sbatch --time=00:25:00 --export=ALL,EXP=x1,REPS=2,WORK=18,OTHER=32 power/run_states.sbatch
# when they have finished:
python3 power/check_run.py runs/idle_idle_<jobid>
python3 power/check_run.py runs/x1_states_<jobid>
```

Both must end with `0 failed`.

**3. After the environment of step 3 exists (10 minutes plus one model load).**
The same for the training job, on one GPU and on four:

```bash
sbatch --time=00:30:00 --export=ALL,EXP=x2,REPS=2,WORK=45,OTHER=45 power/run_states.sbatch
sbatch --time=00:40:00 --export=ALL,EXP=x3,REPS=2,WORK=45,OTHER=60 power/run_states.sbatch
sbatch --time=00:40:00 --export=ALL,EXP=x4,FULL_LAUNCH=ddp4,REPS=2,WORK=45,OTHER=60 power/run_states.sbatch
python3 power/check_run.py runs/x2_states_<jobid>      # and the same for x3 and x4
```

**4. After every real experiment.**
Run `check_run.py` before `analyze.py`. Do not use a run with a FAIL line.

**What `check_run.py` checks:**

- **Sampler:** the requested rate, no holes, values of every counter, and a full set of samples during each pause.
- **Protocol:** the same states in every repetition, state lengths, all three signals sent and successful, the delay of the signal command.
- **Workload:** no training step (or busy process) between SIGSTOP and SIGCONT, steps in every work phase, no work during the whole loaded state, all processes at the same step, exit code 0.
- **Power levels:** working above paused, paused not below idle, work phases alike, repetitions alike, no socket far from the others.
- **Node:** no other job and no login session.

PASS and FAIL are facts about the protocol. WARN is a hint to look at, for example a state shorter than the averaging window in a short test.

**What the validation on `node002` found on 8 December 2026.**
The full record is in `power/validation_node002_2026-12-08.md`. These are validation runs with one measured repetition and short states. Do not quote their numbers in the paper.

| Finding | Consequence |
|---|---|
| The idle job passed 30 of 30 checks. The two X1 jobs passed 57 of 57 and 58 of 60, with two warnings and no failure | Counters, job steps, signals, logs and analysis work on the real node |
| The one-GPU fine-tuning job (X2) passed 65 of 66 checks, with one warning (socket 3) and no failure | The training script, the callback and the pause work with the real model on the GPU |
| The four-GPU jobs passed with no failure: LoRA (X3, 107 checks passed) and full-parameter (X4 with `FULL_LAUNCH=ddp4`, 107 checks passed) | Multi-GPU training, the pause and the loaded state work on the node |
| **In the full-parameter four-GPU jobs, some GPUs did not fall to idle in the pause.** They stayed at 100% busy and about 172 to 177 W for the whole pause of 60 s, although no process ran: two GPUs in the first job, one GPU in the second. The pause freed 47.0% and 56.1% of the working power, against 66.1% for LoRA | A paused job does not always bring the GPUs to idle, and the result varies between runs. This is the most important effect to measure in the real runs. Look at the per-socket rows, at `gpu_busy_percent` and at `trace_transitions` |
| A loaded four-GPU job that does no work kept every socket at about 125 W (501.0 W in total, against 322.0 W idle). A loaded one-GPU job did not | The "loaded" state costs power for a multi-GPU job. The pause removed it for LoRA |
| The sampler held its rate with no hole, also during the pause and while 96 processes were busy | The sampler is not disturbed by the workload |
| **At 10 Hz the sampler raised the idle power of its own socket by about 46 W.** This was the "high idle socket" of the first runs | The default is now 5 Hz. All four sockets then idle at 78 to 85 W |
| **Slurm gives the energy of the whole node to a normal user** (`sstat` on the batch step). In the CPU job the node drew about 1980 W working and about 1020 W paused, the sockets 975 W and 325 W | Node power needs no administrator. The parts outside the sockets also free power in a pause |
| All 96 processes stopped about 2.07 s after SIGTSTP, so at SIGSTOP and not at SIGTSTP | The time to free power includes the two seconds that Slurm waits. Report it this way |
| `node002` has `python3` but no `python` outside a virtual environment | `run_states.sbatch` now finds the interpreter itself |
| In the first four-GPU job the "loaded" level was 170 W above idle. The four processes read the control file at different times, so some started a step and waited for the others | All processes now hold after the same step, and the loaded state starts when the job confirms it |
| In the three four-GPU LoRA jobs the power needed about 13 s from SIGTSTP to 90% of the drop. In the one-GPU job it needed 2.63 s | Possibly the GPUs finish queued work after the processes are frozen. Look at `gpu_busy_percent` after the pause in the real runs |
| The "loaded" level of X1 was 83 W above idle in the first job, because each process woke five times a second | `cpu_burn.py` now sleeps on an event in the loaded state. The second job confirms it: loaded 369.0 W, idle 365.6 W |
| `CurrentWatts` of Slurm (`scontrol show node`) stayed constant for whole jobs | Use `--sstat`, not `--slurm` |
| The time to within 5 W of the paused level was 24.92 s in one job and 2.77 s in the next | Not stable with one repetition. Judge it over the five repetitions of the real runs |

Flaws in the scripts that these tests found, all fixed:

- The driver logged the time of a signal after the `scancel` command had returned. It now logs the time before the command (`signal_tstp`) and after it (`signal_tstp_done`). The time to fall counts from the first one.
- The paused state started at SIGSTOP. The last two seconds of the work phase then already contained falling power, which lowered the working power. The paused state now starts at SIGTSTP.
- The job script called `python`, which does not exist on `node002`.
- The sampler read the sensors at 10 Hz and raised the power of its own socket (see step 2).
- With several GPUs, the processes entered the loaded state at different steps, and the loaded state was counted before the job held (see the table).

## Step 4: idle baseline

Everything else is compared with the idle power, so measure it first and measure it long.
The node must be exclusive, with no program on the GPUs.

```bash
sbatch --export=ALL,EXP=idle,REPS=1,OTHER=600 power/run_states.sbatch
# when it has finished:
python power/analyze.py runs/idle_idle_<jobid> --keep-warmup --tail 600
```

The default `SAMPLER_EXTRA` is `--cpuidle --sstat`, so the run also records the energy of the whole node.
The node value comes every 5 s (`--slow-period`) and follows a change about 5 s late. This is fine for the level of a 120 s state. Take the timing from the socket counters.

Look at three things:

- **The level** per socket and for the node.
- **The spread.** Repeat the job at another time of day. In the paper, the idle power of this node type was 349 W in one repetition and 321 to 325 W in the other four (Section IV-C). Your numbers need the same honesty.
- **The idle states.** The section "Share of time the cores spend in their deepest idle state" should be close to 100%. If it is not, something else runs on the node. `runs/.../conditions.txt` lists other users and jobs.

## Step 5: the experiments

One `sbatch` line per experiment. Create the folders for logs and results once: `mkdir -p logs runs`.
Each run writes a folder `runs/<experiment>_<protocol>_<jobid>/`.

| | Workload | GPUs | What it shows |
|---|---|---|---|
| X1 | all processor cores busy, no GPU work | 0 | A paused CPU job brings the node to idle power. Repeats the CPU result of the paper on this node |
| X2 | Apertus 1.1 4B, LoRA | 1 | One socket works, three stay idle. Shows the per-socket granularity |
| X3 | Apertus 1.1 4B, LoRA | 4 | The whole node under a multi-GPU job |
| X4 | Apertus 1.1 4B, full-parameter | 4 | The heavier case, with DeepSpeed as in the main README |
| X5 | X3 or X4 with long pauses | 4 | Does the job survive pauses longer than the library timeouts? |
| X6 | X3 paused by the administrator | 4 | The production pause, `scontrol suspend`. Optional |

**Run time.** One repetition of the standard protocol takes 9 minutes plus the startup and the ending (60+120+60+120+60+120 s).
Six repetitions take about an hour plus six model loads.
You know the load time from the smoke test.
X1 uses phases twice as long, as in the paper, so it takes about two hours.

### X1: processor cores only

```bash
sbatch --export=ALL,EXP=x1 power/run_states.sbatch
```

The job keeps all cores busy and records the moment each process stood still.
Compare with the paper: on its MI300A node, the four sockets drew 675 W with busy cores, 324 W paused and 328 W idle (Section IV-C).

### X2: LoRA on one GPU

```bash
# never-paused reference first: two repetitions are enough
sbatch --export=ALL,EXP=x2,PROTOCOL=reference,REPS=2 power/run_states.sbatch
# the pause test
sbatch --export=ALL,EXP=x2 power/run_states.sbatch
```

Look at which socket works (`workload.log` prints the visible device).
The other three sockets are your control group: their power should not move.

### X3: LoRA on four GPUs

```bash
sbatch --export=ALL,EXP=x3,PROTOCOL=reference,REPS=2 power/run_states.sbatch
sbatch --export=ALL,EXP=x3 power/run_states.sbatch
```

This uses `configs/ddp4.yaml`: four processes, one per GPU, which exchange gradients after every step.

### X4: full-parameter training on four GPUs

```bash
sbatch --export=ALL,EXP=x4,PROTOCOL=reference,REPS=2 power/run_states.sbatch
sbatch --export=ALL,EXP=x4 power/run_states.sbatch
```

The default launches DeepSpeed ZeRO-3 (`configs/zero3.yaml`), as the main README does.
If DeepSpeed does not run on ROCm, add `FULL_LAUNCH=ddp4` to both lines. Note in your results which one you used.

### X5: long pauses

A request from the power grid can last hours (paper, Section I).
The paper found that a PyTorch job on two NVIDIA GPUs crashed after a pause longer than a library timeout of 10 minutes, and that a longer timeout set at job start prevented this (Section IV-C).
X5 repeats this on four AMD GPUs.

```bash
# 2 minutes: must survive
sbatch --export=ALL,EXP=x3,PROTOCOL=longpause,PAUSE_SECONDS=120,REPS=3 power/run_states.sbatch
# 15 minutes: longer than the 10 minutes of the paper
sbatch --export=ALL,EXP=x3,PROTOCOL=longpause,PAUSE_SECONDS=900,REPS=3 power/run_states.sbatch
# longer than ddp_timeout (take the value from the [power] line of the smoke test, add 5 minutes)
sbatch --export=ALL,EXP=x3,PROTOCOL=longpause,PAUSE_SECONDS=<ddp_timeout+300>,REPS=3 power/run_states.sbatch
# two hours, once
sbatch --export=ALL,EXP=x3,PROTOCOL=longpause,PAUSE_SECONDS=7200,REPS=1 --time=04:00:00 power/run_states.sbatch
```

Each repetition writes `repNN/result.json` with `alive_after_pause` and `continued`.
If a pause kills the job, `repNN/workload.log` shows the error. Keep it: the error message names the timeout.
Then repeat that pause length with a longer timeout. Append `--ddp_timeout <seconds>` to the `x3` command in `power/run_states.sbatch`.

Raise `#SBATCH --time` when the pauses do not fit into six hours.

### X6 (optional, with the administrator): the production pause

The driver pauses with signals, because only administrators can run `scontrol suspend`.
The paper did the same (Section III-D).
The difference: `scontrol suspend` also freezes the control group of the job, which stops processes that ignore the signals.
It suspends the whole job, so the sampler must run outside of it.

```bash
# 1. You: start the two jobs. They share the node and run for up to 4 hours.
bash power/x6_suspend_test.sh start

# 2. The script prints one command for the administrator, with absolute paths, like this:
#      bash /users/.../apertus-power-validate/power/admin_suspend_cycle.sh <jobid> /users/.../runs/x6_<date>/admin
#    Send it. The administrator runs it once, at any time while the training job runs. It takes about 18 minutes.

# 3. You, afterwards: stop the jobs and collect the log of the administrator
bash power/x6_suspend_test.sh finish runs/x6_<date>
```

What the two jobs are:

- **`x6-sampler`** records the socket power and the node energy. It is its own job, so the suspend does not stop it.
- **`x6-train`** is LoRA fine-tuning on 4 GPUs, with the settings of step 3 and a trainer timeout of one day. It trains until its time limit.

What the administrator's command does: six times `scontrol suspend` and `scontrol resume` on the training job (60 s of work, 120 s paused), and it writes the time of each command into the folder `admin`, which `start` made writable for everybody.
It changes nothing else, and it resumes the job if it is interrupted.
The folder of the repository on hpcats is readable for other users, so the administrator can read both scripts before running anything.

Tested on 9 December 2026 without administrator rights (jobs 3611 and 3612): both jobs ran side by side, the training made steps, the sampler recorded socket power and node energy, and the administrator's command wrote its log and stopped cleanly at "Access/permission denied".
Two things had to be fixed for this, and both matter if you write such jobs by hand:

- **Ask for memory explicitly** (`--mem`). Without it the first job gets all memory of the node and the second waits.
- **`sbatch --wrap` runs `sh`, not `bash`.** Use `. apertus/bin/activate`, not `source`.

Two more things to ask while the administrator is there. Both replace an assumption of the paper with a measurement:

- **The power of a switched-off node.** The paper assumes 20 W (Section III-B). `ipmitool -H <bmc of node001> dcmi power reading` while the node is off gives the value for this hardware.
- **Shutdown and boot time.** The paper takes these from other systems (Section IV-B). Time from `scontrol power down node001` until the BMC power is flat, and from power up until the node is `idle` in `sinfo`.

## Step 6: analysis

```bash
python3 power/check_run.py runs/x3_states_<jobid>      # the run followed the protocol?
python power/analyze.py runs/x3_states_<jobid> --reference runs/x3_reference_<jobid>
python power/plot_traces.py runs/x3_states_<jobid>     # the traces, one set of figures per run
```

**The traces.** `plot_traces.py` takes one or more run folders and writes three figures per run into `runs/.../analysis/`, as PDF and PNG.
It needs matplotlib. The `apertus` environment has it, but that environment only runs on `node002`, not on the ARM login node. So draw on the node, or copy the run folder to your laptop and draw there:

```bash
srun -p amd -w node002 --time=00:05:00 bash -c "source apertus/bin/activate; python power/plot_traces.py runs/x3_states_<jobid>"
# or, on your laptop:
rsync -a --exclude workload.log "hpcats-login-arm.dmi.unibas.ch:apertus-power-validate/runs/x3_states_<jobid>" runs/
python3 power/plot_traces.py runs/x3_states_<jobid>
```

| Figure | What it shows |
|---|---|
| `trace_full` | The whole run over time. Top: the sum of the four sockets and the whole node. Bottom: each socket. A strip above the plot names every stage (starting, working, paused, to loaded, loaded, ending, idle), and each stage has its own shade. Dashed lines mark SIGTSTP and SIGCONT. |
| `trace_repetitions` | The variation. All repetitions lie over each other, aligned at the start of the first work phase. Thin lines are the single repetitions, the thick line is their mean, and the band reaches from the lowest to the highest. The warm-up repetition is dashed and not part of the mean. |
| `trace_transitions` | How fast. The seconds around SIGTSTP (with SIGSTOP marked) and around SIGCONT, for the sum and for each socket. |

Examples from the validation runs are in `power/figures_validation/`. For instance `x4_states_3436_trace_transitions.png` shows one socket that stays at about 172 W through the pause.
The mean and the band appear only with two or more measured repetitions. The validation runs have one.

It prints a report and writes it to `runs/.../analysis/`:

| File | Content |
|---|---|
| `summary.md` | The whole report |
| `states.csv`, `states.tex` | Power per state and counter. `states.tex` is a LaTeX table |
| `timing.csv` | Seconds to fall and to return, per repetition |
| `fig_states.pdf` | Power over time, one line per repetition, in the style of Fig. 4 of the paper |

**How to read the report.**

*Power per state.* One line per counter, and a `SUM` line over the four sockets.
Each cell is the mean over the last 30 seconds of the state, averaged over the five measured repetitions, with the lowest and highest repetition in brackets.
The last three columns are the numbers for the paper:

- **freed by pause** = working minus paused, in watts.
- **share of working** = freed divided by working.
- **idle gap** = paused minus idle. Compare it with the spread of the idle power from step 4. A gap inside that spread is no gap.

*How fast.* Three times per repetition, with the definitions of the paper:

- `s_to_within_band`: from SIGTSTP until the power is within 5 W of its paused level.
- `s_to_90pct_drop`: from SIGTSTP until 90% of the drop has happened.
- `s_back_to_90pct`: from SIGCONT until the power is back at 90% of the drop.

The sensor update period from step 2 is the uncertainty of these times.
For four GPUs, 5 W on the sum is strict. Use `--band 20` for the sum, or `--timing-source "<one socket counter>"` for a single socket.

*Workload.*

- `steps during pause` must be 0. Otherwise the pause did not stop the job.
- `steps/s` in work1, work2 and work3 should agree. A lower rate after the pause is a cost of pausing.
- `loss compared`, `identical`, `max abs diff`: the loss of each repetition against the reference run, step by step. "Identical" for all steps is the result of the paper.
- For X1: how long after SIGTSTP the last process stood still.

*Share of time in the deepest idle state.* For X1 and the paused states, this is the evidence that the cores are really idle (the paper reports 99.8% on its MI300A node).

**The summary table for the node.** Fill it from the `SUM` lines (sockets) and the `slurm:node_energy` lines (whole node):

| | Idle | Loaded | Working | Paused | Freed by pause | Idle gap | Time to fall | Time to return |
|---|---|---|---|---|---|---|---|---|
| X1 cores only | | | | | | | | |
| X2 LoRA, 1 GPU (working socket) | | | | | | | | |
| X3 LoRA, 4 GPUs (sum) | | | | | | | | |
| X4 full, 4 GPUs (sum) | | | | | | | | |
| X1 whole node | | | | | | | from sockets | from sockets |
| X3 whole node | | | | | | | from sockets | from sockets |
| X4 whole node | | | | | | | from sockets | from sockets |

## Step 7: what goes into the paper

Each result maps to a place in `paper.tex`. Replace `<...>` with your measurement.

| Result | Where in the paper | Sentence |
|---|---|---|
| Counter table of step 1, rate table of step 2 | Table I, row "Power", and Section III-D | "On the MI300A node we read `<counter>`, which updates every `<period>` and covers `<GPU / the whole socket>`." |
| X3, X4 state table | Table III (new column or a second table), Section IV-C | "On a node with four MI300A, a paused fine-tuning job of a `<size>` language model draws `<paused>` W against `<idle>` W when idle, and `<working>` W while it trains." |
| Idle gap on four sockets | Section IV-C, the MI300A sentence, and the conclusion | Confirms or corrects "The AMD MI300A stayed close to idle power without any setting." |
| Timing of X3, X4 | Section IV-B | "The summed power of the four sockets shows 90% of its drop within `<t>` s." |
| X5 | Section IV-C, "What Can Make a Pause Fail", and Table IV | "On four AMD GPUs, the job `<continued / crashed>` after a pause of `<length>`." |
| Loss comparison | Section IV-C, "Paused Jobs Continue Correctly" | "The loss values equal those of a run that was never paused, at every step." |
| X6 | Limitations, Second | Removes "Our tests do not cover ..." for the `scontrol suspend` path on GPU jobs |
| Switched-off power, boot time | Section III-B, Section IV-B | Replaces "20 W, assumed" for this hardware, and adds one measured shutdown and boot time |

It also weakens two limitations: "We use one GPU of each type" (First) and "We did not test jobs with GPUs on several nodes" stays, but jobs on several GPUs are now covered for AMD (Second).

**Caveats that stay, and that the paper must state:**

- One node, one hardware type, one model family.
- The values are per socket and per node. We do not split a socket into GPU and cores.
- The sum of the four sockets leaves out fans, drives and the network card. The node line (`slurm:node_energy`) includes them.
- Built-in sensors, not a calibrated meter. The BMC value is the closest to a wall measurement.
- The driver pauses with signals. Only X6 uses `scontrol suspend`.

**Rule for every number:** it goes into the paper with its run folder (`runs/<...>_<jobid>`) noted in the LaTeX comment next to it, so that anyone can trace it.

## Troubleshooting

**One socket idles about 46 W above the others.**
The sampler, or another process of yours, reads GPU sensor files 10 times a second or more. Keep `SAMPLER_HZ` at 7 or below. Do not run `amd-smi` or `watch` loops on the node during a measurement.

**The node power (`slurm:node_energy`) is missing.**
The sampler must run inside a Slurm job, because it asks `sstat` for the batch step of `SLURM_JOB_ID`. Try `sstat -j $SLURM_JOB_ID.batch -n -P -o ConsumedEnergyRaw` in the job.

**The sampler stops when the job pauses.**
The sampler must not be part of the paused step.
`run_states.sbatch` starts it in the batch script and pauses only the workload step.
If you pause the whole job by hand (`scancel -s STOP <jobid>` without a step, or `scontrol suspend`), the sampler stops too. Use `power/pause.sh <jobid>.<step>`, or the setup of X6.

**`steps during pause` is not 0.**
The signals did not reach all processes.
Check on the node while the job is paused. Every process of the step should show the state `T`:

```bash
srun --jobid <jobid> --overlap ps -u $USER -o pid,stat,etime,cmd | grep -E "train_instrumented|cpu_burn"
```

**The power does not fall after the pause.**
The GPU finishes the work that is already launched (paper, Section IV-C).
With short training steps this takes well under a second.
Check `gpu_busy_percent` in `power.csv`: if it stays high, a process still runs.

**A counter is DENIED.** See step 1 and `power/admin_request.md`.

**DeepSpeed fails on ROCm (X4).** Use `FULL_LAUNCH=ddp4`.

**Multi-GPU training fails at start (X3).**
Look at the `[power] NCCL-compatible backend available` line in `workload.log`.
If it says `False`, this PyTorch build has no multi-GPU backend for ROCm.
The power test then still works with four independent single-GPU jobs. Replace the `x3` command in `run_states.sbatch` with:

```bash
SRUN_ARGS="--ntasks=4 --cpus-per-task=$((NCPU / 4)) --gpus-per-task=1"
CMD=(python power/train_instrumented.py --config configs/power_lora.yaml)
```

Each task writes its own `steps_rank<n>.csv`. X5 then tests no library timeout, so say so in the results.

**The loss differs between two never-paused runs.**
Some GPU operations are not bit-reproducible.
Add `--full_determinism true` to the training command and repeat the check of step 3.
If a small difference remains, report it as the noise level: a paused run is correct when it differs from the reference by no more than two reference runs differ from each other.

**Out of memory.** Lower `per_device_train_batch_size` or `max_length` in `configs/power_*.yaml`. Use the same values for the reference run.

**Other users on the node.**
`runs/.../conditions.txt` records who was logged in and which jobs ran.
Discard a run if another job shared the node.

**The first repetition looks different.** It is the warm-up and is left out by default. `--keep-warmup` shows it.

**Check the scripts without the cluster.**

```bash
bash power/selftest.sh
```

See [Validate before you measure](#validate-before-you-measure). It takes about three minutes.
The processes stop at SIGSTOP, not at SIGTSTP, because a process group without a controlling shell ignores SIGTSTP. The validation run on `node002` showed the same for processes started by `srun`.
