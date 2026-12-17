# Question for the Slurm user list (draft, not sent)

To: slurm-users@lists.schedmd.com (subscribe first through slurm-users-request@lists.schedmd.com)

Subject: Which sensor does acct_gather_energy/ipmi read, and how can a user verify ConsumedEnergyRaw?

Hello,

we measure the power of single nodes while jobs run, are suspended and continue, on Slurm 23.11.4 with
`AcctGatherEnergyType = acct_gather_energy/ipmi`. We read the energy of the batch step of a running job with

    sstat -j <jobid>.batch -n -P -o ConsumedEnergyRaw

every 5 s and take differences. Three observations make us unsure whether we can publish these numbers:

1. On one node type the readings follow the state of the job and repeat well. An idle node gives about 1,077 W, with the four accelerator sockets at about 319 W by their own sensors.
2. On another node type of the same cluster the readings are constant (8 W on one node, 0 W on another), also while a job runs.
3. In one long job the energy went wrong after 33 minutes: every reading added about 7 kJ more than the reading before, until the differences meant several kilowatts. `CurrentWatts` in `scontrol show node` stayed constant during whole jobs.

Questions:

- Which IPMI sensor or command does the plugin use by default (DCMI power reading, or a sensor chosen with `EnergyIPMIPowerSensors`), and how can a user see which one is in use?
- Is observation 3 a known behaviour, for example when a BMC reading times out?
- Is there a recommended way to check the readings against the BMC without administrator rights?

Thank you.
