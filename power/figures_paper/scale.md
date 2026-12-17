# From one socket to one node to many nodes

Mean of the last 30 s of a state. Median over the repetitions, with the lowest and highest in brackets. The prediction for N nodes uses the mean per node, because the power of N nodes is a sum.

## Measured: one socket (one GPU and its 24 cores), LoRA on one GPU

Working 264 [263 to 264] W, paused 80 [78 to 81] W, idle 79 [78 to 81] W. The pause frees 184 [182 to 185] W.

## Measured: one node (four sockets)

| Job | Freed at the four sockets (W) | Freed at the whole node (W) | Node working (W) | Node power outside the sockets: idle, working, paused (W) |
|---|---|---|---|---|
| CPU job, 96 cores | 657 [582 to 661] | 948 [765 to 992] | 2049 [1825 to 2057] | 741, 1039, 758 |
| LoRA, 1 GPU | 184 [169 to 196] | 196 [191 to 282] | 1317 [1299 to 1357] | 758, 817, 784 |
| LoRA, 4 GPUs | 377 [374 to 655] | 509 [389 to 862] | 1993 [1943 to 2040] | 791, 1009, 901 |
| Full-parameter, 4 GPUs | 444 [348 to 611] | 552 [366 to 785] | 1948 [1938 to 1973] | 751, 1007, 896 |

## Does one socket predict the node?

Four times the one-GPU socket: 735 W. Measured on four GPUs: 450 W on average, and 655 W in the repetition in which the pause freed the most.
So one socket predicts too much for the node. Each socket draws less while working in the four-GPU job, and GPUs stay busy in most pauses.

## Basis of the prediction

- CPU job, 96 cores: 5 pauses at a fixed moment. Freed at the node: 948 [765 to 992] W.
- LoRA, 4 GPUs: 30 pauses at random moments of a training step, a GPU stayed busy in 5. Freed at the node: 792 [250 to 1020] W.
- Full-parameter, 4 GPUs: 30 pauses at random moments of a training step, a GPU stayed busy in 8. Freed at the node: 756 [264 to 962] W.

## Predicted: N nodes of this type, all with the same kind of job

Freed power at the node level, in kW. Not measured beyond one node.

| Job | N | Working | Freed, every node at the mean | Freed, nodes independent (5% to 95%) | Freed, nodes fully in step (lowest to highest) |
|---|---|---|---|---|---|
| CPU job, 96 cores | 1 | 2.0 | 0.92 | 0.76 to 0.99 | 0.76 to 0.99 |
| CPU job, 96 cores | 2 | 4.0 | 1.85 | 1.70 to 1.97 | 1.53 to 1.98 |
| CPU job, 96 cores | 10 | 20.0 | 9.23 | 8.78 to 9.64 | 7.65 to 9.92 |
| CPU job, 96 cores | 100 | 200.3 | 92.33 | 90.97 to 93.62 | 76.47 to 99.21 |
| CPU job, 96 cores | 1000 | 2002.7 | 923.33 | 919.00 to 927.45 | 764.72 to 992.14 |
| CPU job, 96 cores | nodes for 1 MW freed | | 1083 | | 1008 to 1308 |
| LoRA, 4 GPUs | 1 | 2.0 | 0.77 | 0.58 to 0.98 | 0.25 to 1.02 |
| LoRA, 4 GPUs | 2 | 4.0 | 1.54 | 1.16 to 1.86 | 0.50 to 2.04 |
| LoRA, 4 GPUs | 10 | 20.2 | 7.70 | 6.80 to 8.44 | 2.50 to 10.20 |
| LoRA, 4 GPUs | 100 | 201.7 | 76.99 | 74.39 to 79.39 | 25.00 to 102.00 |
| LoRA, 4 GPUs | 1000 | 2016.8 | 769.93 | 761.67 to 777.90 | 250.00 to 1020.00 |
| LoRA, 4 GPUs | nodes for 1 MW freed | | 1299 | | 980 to 4000 |
| Full-parameter, 4 GPUs | 1 | 2.0 | 0.71 | 0.28 to 0.92 | 0.26 to 0.96 |
| Full-parameter, 4 GPUs | 2 | 3.9 | 1.42 | 0.99 to 1.75 | 0.53 to 1.92 |
| Full-parameter, 4 GPUs | 10 | 19.7 | 7.10 | 6.13 to 7.94 | 2.64 to 9.62 |
| Full-parameter, 4 GPUs | 100 | 196.8 | 70.98 | 68.02 to 73.79 | 26.40 to 96.20 |
| Full-parameter, 4 GPUs | 1000 | 1967.9 | 709.83 | 700.70 to 718.82 | 264.00 to 962.00 |
| Full-parameter, 4 GPUs | nodes for 1 MW freed | | 1409 | | 1040 to 3788 |

## The same prediction at the sockets (sum of the four socket sensors), for 100 nodes

| Job | Working (kW) | Freed, every node at the mean (kW) | Freed, all nodes like the lowest or highest pause (kW) | Freed per node, median [lowest to highest] (W) |
|---|---|---|---|---|
| CPU job, 96 cores | 96.4 | 64.2 | 58.2 to 66.1 | 657 [582 to 661] |
| LoRA, 4 GPUs | 98.7 | 61.0 | 31.6 to 70.0 | 654 [316 to 700] |
| Full-parameter, 4 GPUs | 95.7 | 56.9 | 26.2 to 68.1 | 616 [262 to 681] |

## How fast

| Job | One node: SIGTSTP to 90% of the drop (s), median [range] | One node: SIGCONT back to 90% (s) | Predicted for N nodes (s) |
|---|---|---|---|
| CPU job, 96 cores | 2.6 [2.4 to 2.6] | 0.4 [0.4 to 0.5] | at least 2.7 |
| LoRA, 1 GPU | 2.8 [1.1 to 2.9] | 0.2 [0.1 to 0.3] | at least 2.9 |
| LoRA, 4 GPUs | 5.1 [4.8 to 5.8] | 0.7 [0.7 to 0.8] | at least 5.9 |
| Full-parameter, 4 GPUs | 3.2 [2.5 to 3.6] | 0.4 [0.2 to 0.4] | at least 3.6 |

The prediction is the slowest of the five single-node pauses plus 25 ms for the pause to reach all nodes (measured in the paper on 20 nodes without GPUs). It is a lower bound: more nodes can show a slower node than five pauses did.

