| job | state | repetitions | gpus_busy | gpu_busy_pct | gpu_clock_MHz | mem_clock_MHz | cores_not_idle | sockets_W |
|---|---|---|---|---|---|---|---|---|
| CPU job, 96 cores | idle | 5 | 0.0 [0.0 to 0.0] | 0.0 [0.0 to 0.0] | 94 [94 to 94] | 928 [925 to 933] | 0.5 [-7.1 to 2.6] | 320 [319 to 323] |
| CPU job, 96 cores | loaded | 5 | 0.0 [0.0 to 0.0] | 0.0 [0.0 to 0.0] | 94 [94 to 94] | 934 [932 to 939] | -2.2 [-3.8 to 2.2] | 323 [322 to 325] |
| CPU job, 96 cores | work | 5 | 0.0 [0.0 to 0.0] | 0.0 [0.0 to 0.1] | 94 [94 to 94] | 1300 [1300 to 1300] | 96.0 [95.6 to 96.0] | 978 [907 to 980] |
| CPU job, 96 cores | paused | 5 | 0.0 [0.0 to 0.0] | 0.0 [0.0 to 0.0] | 94 [94 to 94] | 929 [925 to 934] | 0.3 [-2.6 to 2.0] | 322 [321 to 325] |
| LoRA, 1 GPU | idle | 5 | 0.0 [0.0 to 0.0] | 0.0 [0.0 to 0.4] | 94 [94 to 94] | 927 [926 to 995] | 2.0 [-3.9 to 2.1] | 321 [320 to 353] |
| LoRA, 1 GPU | loaded | 5 | 0.0 [0.0 to 0.0] | 0.0 [0.0 to 0.0] | 448 [447 to 448] | 935 [933 to 950] | -1.1 [-3.7 to 1.8] | 325 [324 to 332] |
| LoRA, 1 GPU | work | 5 | 1.0 [1.0 to 1.0] | 24.5 [24.4 to 24.5] | 591 [590 to 592] | 1018 [1015 to 1029] | 3.7 [-2.4 to 5.2] | 505 [503 to 508] |
| LoRA, 1 GPU | paused | 5 | 0.0 [0.0 to 0.0] | 0.0 [0.0 to 0.2] | 447 [447 to 448] | 925 [922 to 958] | 1.7 [0.2 to 2.0] | 321 [319 to 336] |
| LoRA, 4 GPUs | idle | 5 | 0.0 [0.0 to 0.0] | 0.0 [0.0 to 0.2] | 94 [94 to 94] | 931 [926 to 969] | 1.8 [-2.7 to 2.5] | 322 [320 to 339] |
| LoRA, 4 GPUs | loaded | 5 | 0.0 [0.0 to 0.0] | 0.0 [0.0 to 0.0] | 447 [94 to 448] | 1300 [1209 to 1300] | 5.3 [2.6 to 5.4] | 498 [459 to 498] |
| LoRA, 4 GPUs | work | 5 | 4.0 [4.0 to 4.0] | 99.8 [98.9 to 99.8] | 2099 [2083 to 2099] | 1300 [1300 to 1300] | 9.3 [8.2 to 9.6] | 971 [965 to 974] |
| LoRA, 4 GPUs | paused | 5 | 3.0 [0.0 to 3.0] | 75.0 [0.0 to 75.0] | 1954 [1506 to 1955] | 1205 [929 to 1209] | 1.8 [-3.5 to 2.5] | 608 [325 to 610] |
| Full, 4 GPUs | idle | 5 | 0.0 [0.0 to 0.0] | 0.0 [0.0 to 0.0] | 94 [94 to 94] | 927 [922 to 931] | 0.5 [-4.0 to 2.3] | 321 [319 to 323] |
| Full, 4 GPUs | loaded | 5 | 0.0 [0.0 to 0.0] | 0.0 [0.0 to 0.0] | 95 [94 to 1154] | 1285 [1206 to 1300] | 1.5 [1.0 to 5.4] | 493 [457 to 500] |
| Full, 4 GPUs | work | 5 | 4.0 [4.0 to 4.0] | 99.7 [98.6 to 99.9] | 2097 [2074 to 2099] | 1300 [1300 to 1300] | 8.6 [6.3 to 9.4] | 947 [938 to 953] |
| Full, 4 GPUs | paused | 5 | 2.0 [0.0 to 3.0] | 50.0 [0.0 to 75.0] | 1806 [1506 to 1955] | 1112 [934 to 1207] | -0.3 [-3.7 to 2.6] | 507 [328 to 605] |

Mean of the last 30 s of a state. Median over the measured repetitions, lowest and highest in brackets.
cores_not_idle: 96 minus the mean number of cores in an idle state.
