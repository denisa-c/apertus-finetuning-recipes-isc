# Plan: from one node to a system

> **Status, 10 December 2026.** This plan was written on 9 December, before the runs `paper_repeat` and `paper_pause`.
> Two of its experiments are done: the 30 pauses at random moments, and the pause after a hold (cause of the busy GPUs).
> The current numbers and the current list of open experiments (P0 to P6) are in the annex of the paper (`annex_apertus.tex`)
> and in the section "Results of 10 December 2026" of `README_POWER.md`. The numbers below are those of 9 December.


Goal: say how much power a system of many MI300A nodes can free, and how fast, at a scale that matters to a utility or a power grid operator.
The numbers behind this plan are in `power/figures_paper/scale.md` and `campaign_summary.md`.

## Where we stand

| Level | Status | Result (LoRA fine-tuning unless noted) |
|---|---|---|
| One socket (one GPU and 24 cores) | measured, 5 repetitions | A pause frees 184 W and brings the socket to idle power |
| One node (four sockets) | measured, 5 repetitions | A pause frees 450 W at the sockets and 559 W at the node, 28% of the node's working power. In 4 of 5 pauses GPUs stay busy |
| Two nodes | not measured | `node001` is down |
| 100 nodes | predicted | 56 kW of 199 kW at the mean. 53 to 59 kW if nodes behave independently, 39 to 86 kW if all behave alike. About 6 s |

One megawatt of freed power needs about 1,800 such nodes with LoRA jobs, and about 1,100 with busy processor cores.

## What the prediction assumes, and what would test it

| Assumption | Why it matters | Test |
|---|---|---|
| Nodes are alike | The prediction multiplies one node by N | P4 |
| Nodes behave independently, or in step | Decides the range for 100 nodes: 53 to 59 kW, or 39 to 86 kW | P4, P5 |
| GPUs stay busy in 4 of 5 pauses | Five pauses are few. The true share sets the mean | P1 |
| The pause reaches all nodes at once | Measured on 20 nodes without GPUs (25 ms). Not with GPUs | P5 |
| The slowest node is no slower than our slowest pause | The time for a system is the time of its slowest node | P1 gives 30 pauses instead of 5 |
| The node counter of Slurm is right | The node level rests on it | question to the administrators |

## Would `node001` help?

Yes, and for the prediction it is the most useful single thing.

- It is the only way to learn whether nodes behave independently or in step. This is the largest unknown in the range for 100 nodes.
- It gives the difference between two nodes of one type: idle power, working power, power outside the sockets.
- It gives the time for a pause to reach GPUs on two nodes, and whether a job across nodes survives a pause.
- With the administrator, it gives the power of a switched-off node and its boot time, for the second step of the paper.

Two nodes do not prove the behaviour of 100. They test the model once: predict two nodes from one, measure, compare.

## Experiments, in order

**Now, on `node002`:**

| | Experiment | Node time | What it settles |
|---|---|---|---|
| P1 | 30 pauses of the LoRA job on four GPUs, 120 s each, standard protocol without the loaded state | about 3 h | How often GPUs stay busy, with a usable uncertainty. The spread of the time to fall |
| P2 | Pauses at chosen points of a training step: right after a step, in the forward pass, in the backward pass, in the exchange between the GPUs. Then the same with the job waiting for its GPUs before it stops (it catches SIGTSTP) | about 4 h | Why GPUs stay busy, and whether a job can prevent it. If it can, the freed power rises from 559 W to about 862 W per node |
| P3 | Four LoRA jobs on one GPU each on one node. Pause one, two, three and four of them | about 2 h | Freed power against the share of jobs paused, for one node. Links to the open experiment on that share in the paper |

**When `node001` is back:**

| | Experiment | Node time | What it settles |
|---|---|---|---|
| P4 | The idle run and the LoRA run on four GPUs on `node001` alone. Then both nodes at once, one job each, paused by one `scancel` command | about 3 h | Difference between two nodes. Whether nodes behave independently |
| P5 | One LoRA job on eight GPUs across both nodes | about 2 h | Whether the nodes of one job pause in step. Time to reach both nodes. Survival of the pause across nodes |

**With the administrator:**

| | Experiment | What it settles |
|---|---|---|
| P6 | `scontrol suspend` on a running job (`power/x6_suspend_test.sh`, prepared) | The pause as a site runs it |
| P7 | Power of a switched-off node, and the time to shut down and boot | The second step of the paper for this node type |

## How to turn this into the number for 100 nodes

1. From P1, take the share of pauses with busy GPUs and the freed node power in both cases.
2. Predict two nodes: mean and range, for independent nodes and for nodes in step.
3. Measure two nodes in P4 and P5 and see which prediction holds.
4. Apply the model that held to 100 nodes and state its range and its assumptions.
5. If P2 finds a way to bring the GPUs to rest, repeat step 1 with it. The prediction then has one outcome instead of two.

What still limits the answer after all of this: one node type, one model, node power from one counter, and two nodes as the largest measured system.
