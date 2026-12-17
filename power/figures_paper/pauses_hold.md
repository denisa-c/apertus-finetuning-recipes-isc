| run | rep | pause | paused_from | pause_s | time_in_step_s | step_s | busy_gpus | which | sockets_W | sockets_without_first_60s_W | work_sockets_W | freed_sockets_W | node_W | work_node_W | freed_node_W |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| campaigns/paper_pause/x3hold | 0 | 0 | hold between steps | 300 | 62.1 | 21.8 | 0 | - | 320 | 326 | 987 | 666 | 1109 | 1980 | 870 |
| campaigns/paper_pause/x3hold | 1 | 1 | hold between steps | 300 | 62.1 | 22.0 | 0 | - | 322 | 320 | 991 | 669 | 1062 | 2059 | 997 |
| campaigns/paper_pause/x3hold | 2 | 2 | hold between steps | 300 | 62.1 | 21.8 | 0 | - | 322 | 322 | 985 | 662 | 1091 | 2113 | 1022 |
| campaigns/paper_pause/x3hold | 3 | 3 | hold between steps | 300 | 62.1 | 21.7 | 0 | - | 323 | 324 | 985 | 662 | 1113 | 2069 | 956 |
| campaigns/paper_pause/x3hold | 4 | 4 | hold between steps | 300 | 62.1 | 22.0 | 0 | - | 323 | 322 | 988 | 666 | 1146 | 2059 | 913 |
| campaigns/paper_pause/x3hold | 5 | 5 | hold between steps | 300 | 62.2 | 22.0 | 0 | - | 320 | 327 | 990 | 670 | 1137 | 2117 | 981 |
| campaigns/paper_pause/x4hold | 0 | 0 | hold between steps | 300 | 62.1 | 11.3 | 0 | - | 327 | 334 | 964 | 638 | 1115 | 2075 | 960 |
| campaigns/paper_pause/x4hold | 1 | 1 | hold between steps | 300 | 62.1 | 11.3 | 0 | - | 323 | 321 | 959 | 636 | 1080 | 1843 | 763 |
| campaigns/paper_pause/x4hold | 2 | 2 | hold between steps | 300 | 62.1 | 11.7 | 0 | - | 318 | 319 | 960 | 642 | 1104 | 1873 | 769 |
| campaigns/paper_pause/x4hold | 3 | 3 | hold between steps | 300 | 62.1 | 11.2 | 0 | - | 322 | 322 | 959 | 637 | 1054 | 1935 | 881 |
| campaigns/paper_pause/x4hold | 4 | 4 | hold between steps | 300 | 62.1 | 10.9 | 0 | - | 325 | 326 | 958 | 633 | 1112 | 2055 | 943 |
| campaigns/paper_pause/x4hold | 5 | 5 | hold between steps | 300 | 62.1 | 11.2 | 0 | - | 321 | 322 | 960 | 640 | 1144 | 1888 | 744 |

Pauses with at least one busy GPU, per run (with the 95% interval of the share, Wilson):
- campaigns/paper_pause/x3hold: 0 of 6 (0%, 95% interval 0% to 39%)
  - by number of busy GPUs: 0 busy: 6 pauses, sockets 322 W
  - paused, sockets: median 322 W, lowest 320, highest 323, mean 322 W (n = 6)
  - freed, sockets: median 666 W, lowest 662, highest 670, mean 666 W (n = 6)
  - paused, node: median 1111 W, lowest 1062, highest 1146, mean 1110 W (n = 6)
  - freed, node: median 968 W, lowest 870, highest 1022, mean 956 W (n = 6)
- campaigns/paper_pause/x4hold: 0 of 6 (0%, 95% interval 0% to 39%)
  - by number of busy GPUs: 0 busy: 6 pauses, sockets 323 W
  - paused, sockets: median 322 W, lowest 318, highest 327, mean 323 W (n = 6)
  - freed, sockets: median 638 W, lowest 633, highest 642, mean 638 W (n = 6)
  - paused, node: median 1108 W, lowest 1054, highest 1144, mean 1102 W (n = 6)
  - freed, node: median 825 W, lowest 744, highest 960, mean 843 W (n = 6)
