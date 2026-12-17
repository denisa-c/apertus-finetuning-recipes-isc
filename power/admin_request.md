# Request to the hpcats administrators

Short version of the request. Most of the earlier list is solved without administrator rights.
"Solved without the administrator" at the end records how, so nobody asks again.

---

Hello,

I am measuring how much power the MI300A node `node002` frees when a fine-tuning job is paused, and how fast.
The results go into our ISC paper on demand response for HPC systems.
I only read counters and pause my own jobs. I change no power setting.

Everything I need to measure works with my normal account.
Three things remain that only you can do, and two questions.

**1. One pause with `scontrol suspend` (about 20 minutes of your time)**

My tests pause a job step with the signals that Slurm sends for a suspend (SIGTSTP, then SIGSTOP).
A site would use `scontrol suspend`, which also freezes the control group of the job.
As a normal user I get "Access/permission denied" for `scontrol suspend` on my own job (job 3435), and `cgroup.freeze` of the job is writable by root only.

- [ ] Could you run one command for me, at a time we agree on? I start two jobs of my own on `node002` beforehand: a training job and a job that records the power. Your command calls `scontrol suspend` and `scontrol resume` on my training job six times (60 s of work, 120 s suspended, about 18 minutes in total). It changes nothing else, and it resumes the job if it is interrupted.

  ```
  bash /users/staff/dmi-dmi/consta0004/apertus-power-validate/power/admin_suspend_cycle.sh <jobid> /users/staff/dmi-dmi/consta0004/apertus-power-validate/runs/x6_<date>/admin
  ```

  I send you the exact line, with the job id and the folder, once the jobs run. The script has 40 lines and is readable for you at that path. It writes only the times of its commands, into the folder at the end of the line.

**2. `node001`**

- [ ] `node001` is out of service since 25 November 2026 ("Node unexpectedly rebooted", shown as `down` on 9 December and as `drained` on 10 December). The machine itself answers over ssh. `scontrol update nodename=node001 state=resume` should return it to service if the hardware is healthy. If it comes back, I can repeat the tests on a second node of the same type.

**3. Power of a switched-off node, and the time to shut down and boot (optional)**

- [ ] The power that the BMC reports for `node001` or `node002` while the node is switched off, and the time the node needs to shut down and to boot. The paper assumes 20 W for a switched-off node (Section III-B) and uses reported times from other systems (Section IV-B).

**Five questions**

- [ ] Slurm gives me the energy of the node for my jobs (`sstat -j <jobid>.batch -o ConsumedEnergyRaw`, `AcctGatherEnergyType = acct_gather_energy/ipmi`). Which BMC sensor does it read, and where is it measured (at the power supplies, before or after conversion)? I would like to state this in the paper.
- [ ] In job 3454 (9 December 2026, about 06:26 to 06:35) the energy of the batch step from `sstat` went wrong, 33 minutes into the job. Each reading, 5 s apart, added about 7 kJ more than the reading before (26.7, 33.6, 41.0 kJ and so on), up to steps that would mean 88 kW. The socket sensors showed a steady 530 W at that time. The counter never decreased, and other jobs passed the same counter values without a fault. It looks as if the IPMI energy plugin added the energy since a fixed earlier moment at each update. Does the log of `slurmd` on `node002` show IPMI errors or timeouts at that time? Can frequent `sstat` calls (I call it every 5 s) cause this?
- [ ] `scontrol show node node002` shows `CurrentWatts` as a constant (1049, 1078 and 1086 on 8 December 2026, unchanged during whole jobs), while the job energy above is live. Is this intended (`AcctGatherNodeFreq = 0`)? I do not need it changed.
- [ ] On the GH200 nodes (`node003`, `node004`) the same Slurm energy readings are a constant 8 W and 0 W, also while a job runs. Is the energy plugin configured for these nodes, and which BMC sensor does it read on each node type? Without this we can't use the node power in the paper.
- [ ] Is there a setting for the MI300A that lowers the power of a GPU that has a program loaded but does no work? On the NVIDIA GPUs the variable `CUDA_DISABLE_PERF_BOOST=1` at job start does this. On the MI300A I see that the GPU clock stays at about 1,508 MHz while a job is paused, against 94 MHz when idle, although the socket then draws idle power. I look for a driver option, a power profile (`power_dpm_force_performance_level`, `pp_power_profile_mode`) or a clock limit, with or without root. We need to know whether such a setting exists, even if we do not use it. The same question goes to sciCORE.

Thank you.

---

## Solved without the administrator (8 December 2026)

| Earlier item | How it was solved | Evidence |
|---|---|---|
| Power of the whole node (BMC, `/dev/ipmi0`, `ipmitool`) | Slurm already reads the BMC. A normal user gets the energy of the node with `sstat` on the batch step of the own job. The value is fresh at every call. The sampler records it with `--sstat`, which is on by default | Job 3426: about 1072 W idle and about 1978 W with 96 busy cores. Jobs 3433 and 3434 |
| One socket idles at 120 to 128 W, about 45 W above the others | My own sampler caused it. A process that reads `amdgpu` sensor files 10 times a second or more keeps its socket out of deep idle (memory clock 1283 MHz instead of about 900 MHz). Up to 7 Hz there is no effect. The sampler now runs at 5 Hz | Jobs 3430 and 3431. At 5 Hz all sockets idle at 78 to 85 W (jobs 3433, 3434) |
| Job energy in `sacct`: the job total is smaller than its batch step | Not needed any more. I read the live counter of the batch step with `sstat` during the job and do not use the totals of `sacct` | Job 3426 |
| `amd-smi` or `rocm-smi` not in the path | They are in the path (ROCm 7.2.1) | `power/probe_node002_2026-12-08.md` |
| `/dev/hsmp`, RAPL `energy_uj`, `amd_energy`, `perf_event_paranoid` | Not needed. The socket sensor of the `amdgpu` driver (`power1_input`, label PPT) gives the socket power, and Slurm gives the node | `power/probe_node002_2026-12-08.md` |
| Exclusive use of `node002` | `sbatch --exclusive` is enough. Every run recorded that no other job and no login session was on the node | `conditions.txt` of every run |
| Software for the tests (the node has no internet) | Wheels and model are downloaded on the login node and installed offline on the node | `power/setup/` |
