# Re-pause test

## x3again

- pauses with a check: 30
- no GPU busy at the first check: 18
- a GPU busy at the first check: 12
- of these, no GPU busy after pausing again: 10 (pauses again needed: 1, 1, 1, 2, 1, 1, 1, 2, 1, 1)
- of these, still a GPU busy at the last check: 2

| pause | busy GPUs at each check |
|---|---|
| 1 | 1 then 0 |
| 2 | 0 |
| 3 | 0 |
| 4 | 2 then 0 |
| 5 | 0 |
| 6 | 2 then 0 |
| 7 | 0 |
| 8 | 0 |
| 9 | 2 then 4 then 0 |
| 10 | 3 then 0 |
| 11 | 0 |
| 12 | 3 then 3 then 4 |
| 13 | 4 then 0 |
| 14 | 4 then 0 |
| 15 | 0 |
| 16 | 0 |
| 17 | 0 |
| 18 | 3 then 4 then 0 |
| 19 | 0 |
| 20 | 0 |
| 21 | 2 then 0 |
| 22 | 0 |
| 23 | 0 |
| 24 | 0 |
| 25 | 0 |
| 26 | 0 |
| 27 | 0 |
| 28 | 1 then 4 then 2 |
| 29 | 3 then 0 |
| 30 | 0 |

## x4again

- pauses with a check: 30
- no GPU busy at the first check: 22
- a GPU busy at the first check: 8
- of these, no GPU busy after pausing again: 7 (pauses again needed: 1, 1, 1, 1, 1, 1, 1)
- of these, still a GPU busy at the last check: 1

| pause | busy GPUs at each check |
|---|---|
| 1 | 0 |
| 2 | 3 then 0 |
| 3 | 3 then 0 |
| 4 | 0 |
| 5 | 0 |
| 6 | 1 then 0 |
| 7 | 0 |
| 8 | 0 |
| 9 | 2 then 0 |
| 10 | 0 |
| 11 | 0 |
| 12 | 0 |
| 13 | 0 |
| 14 | 0 |
| 15 | 0 |
| 16 | 0 |
| 17 | 0 |
| 18 | 4 then 0 |
| 19 | 0 |
| 20 | 0 |
| 21 | 0 |
| 22 | 0 |
| 23 | 3 then 4 then 1 |
| 24 | 1 then 0 |
| 25 | 0 |
| 26 | 0 |
| 27 | 0 |
| 28 | 0 |
| 29 | 0 |
| 30 | 1 then 0 |

## x3fix

- pauses with a check: 10
- no GPU busy at the first check: 0
- a GPU busy at the first check: 10
- of these, no GPU busy after pausing again: 10 (pauses again needed: 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
- of these, still a GPU busy at the last check: 0

| pause | busy GPUs at each check |
|---|---|
| 1 | 3 then 0 |
| 2 | 3 then 0 |
| 3 | 3 then 0 |
| 4 | 3 then 0 |
| 5 | 2 then 0 |
| 6 | 2 then 0 |
| 7 | 2 then 0 |
| 8 | 2 then 0 |
| 9 | 2 then 0 |
| 10 | 1 then 0 |

