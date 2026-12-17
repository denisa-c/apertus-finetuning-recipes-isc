# Environment of the campaign

Captured by power/capture_env.sh on node002, 2026-12-10T05:47:46+01:00, job 3619.

## Node

```
CPU(s):                                  96
Model name:                              AMD Instinct MI300A Accelerator
Thread(s) per core:                      1
Core(s) per socket:                      24
Socket(s):                               4
CPU(s) scaling MHz:                      47%
NUMA node(s):                            4
NUMA node0 CPU(s):                       0-23
NUMA node1 CPU(s):                       24-47
NUMA node2 CPU(s):                       48-71
NUMA node3 CPU(s):                       72-95
               total        used        free      shared  buff/cache   available
Mem:             502          12         404           0          87         489
```

## Operating system and kernel

```
PRETTY_NAME="Ubuntu 24.04.4 LTS"
6.8.0-147-generic
```

## CPU power management

```
cpufreq driver: acpi-cpufreq
cpufreq governor: schedutil
idle states: POLL C1 C2 
```

## GPUs and ROCm

```
AMDSMI Tool: 26.2.2+e1a6bc5663 | AMDSMI Library version: 26.2.2 | ROCm version: 7.2.1 | amdgpu version: Linuxv
GPU: 0
        MARKET_NAME: AMD Instinct MI300A
        NUM_COMPUTE_UNITS: 228
GPU: 1
        MARKET_NAME: AMD Instinct MI300A
        NUM_COMPUTE_UNITS: 228
GPU: 2
        MARKET_NAME: AMD Instinct MI300A
        NUM_COMPUTE_UNITS: 228
GPU: 3
        MARKET_NAME: AMD Instinct MI300A
        NUM_COMPUTE_UNITS: 228
GPU: 0
        TYPE: HBM
        SIZE: 64288 MB
GPU: 1
        TYPE: HBM
        SIZE: 64288 MB
GPU: 2
        TYPE: HBM
        SIZE: 64288 MB
GPU: 3
        TYPE: HBM
        SIZE: 64288 MB
/opt/rocm-7.2.1
```

## Slurm

```
AcctGatherEnergyType = acct_gather_energy/ipmi
AcctGatherNodeFreq = 0 sec
JobAcctGatherFrequency = 30
JobAcctGatherType = jobacct_gather/cgroup
KillWait = 30 sec
ProctrackType = proctrack/cgroup
SelectType = select/cons_tres
SLURM_VERSION = 23.11.4
TaskPlugin = task/cgroup,task/affinity
Gres=gpu:mi300a:4(S:0-3),nic:ib:4
RealMemory=512000
CfgTRES=cpu=96,mem=500G,billing=96
```

## Power counters that the sampler reads

```
readable  unit     scope            source
yes       uW       gpu_socket       amdgpu:0002:02:00.0:power1_input:PPT
yes       Hz       gpu_clock        amdgpu:0002:02:00.0:freq1_input:sclk
yes       Hz       gpu_clock        amdgpu:0002:02:00.0:freq2_input:mclk
yes       uW       gpu_socket       amdgpu:0003:02:00.0:power1_input:PPT
yes       Hz       gpu_clock        amdgpu:0003:02:00.0:freq1_input:sclk
yes       Hz       gpu_clock        amdgpu:0003:02:00.0:freq2_input:mclk
yes       uW       gpu_socket       amdgpu:0000:02:00.0:power1_input:PPT
yes       Hz       gpu_clock        amdgpu:0000:02:00.0:freq1_input:sclk
yes       Hz       gpu_clock        amdgpu:0000:02:00.0:freq2_input:mclk
yes       uW       gpu_socket       amdgpu:0001:02:00.0:power1_input:PPT
yes       Hz       gpu_clock        amdgpu:0001:02:00.0:freq1_input:sclk
yes       Hz       gpu_clock        amdgpu:0001:02:00.0:freq2_input:mclk
yes       percent  gpu_util         amdgpu:0000:02:00.0:gpu_busy_percent
yes       percent  gpu_util         amdgpu:0002:02:00.0:gpu_busy_percent
yes       percent  gpu_util         amdgpu:0003:02:00.0:gpu_busy_percent
yes       percent  gpu_util         amdgpu:0001:02:00.0:gpu_busy_percent
NO        uJ       cpu_socket       rapl:intel-rapl:0:package-0    <- PermissionError: [Errno 13] Permission denied: '/sys/class/powercap/intel-rapl:0/energy_uj'  (/sys/class/powercap/intel-rapl:0/energy_uj)
NO        uJ       cpu_sub          rapl:intel-rapl:0:0:core    <- PermissionError: [Errno 13] Permission denied: '/sys/class/powercap/intel-rapl:0:0/energy_uj'  (/sys/class/powercap/intel-rapl:0:0/energy_uj)
NO        uJ       cpu_socket       rapl:intel-rapl:1:package-1    <- PermissionError: [Errno 13] Permission denied: '/sys/class/powercap/intel-rapl:1/energy_uj'  (/sys/class/powercap/intel-rapl:1/energy_uj)
NO        uJ       cpu_sub          rapl:intel-rapl:1:0:core    <- PermissionError: [Errno 13] Permission denied: '/sys/class/powercap/intel-rapl:1:0/energy_uj'  (/sys/class/powercap/intel-rapl:1:0/energy_uj)
NO        uJ       cpu_socket       rapl:intel-rapl:2:package-2    <- PermissionError: [Errno 13] Permission denied: '/sys/class/powercap/intel-rapl:2/energy_uj'  (/sys/class/powercap/intel-rapl:2/energy_uj)
NO        uJ       cpu_sub          rapl:intel-rapl:2:0:core    <- PermissionError: [Errno 13] Permission denied: '/sys/class/powercap/intel-rapl:2:0/energy_uj'  (/sys/class/powercap/intel-rapl:2:0/energy_uj)
NO        uJ       cpu_socket       rapl:intel-rapl:3:package-3    <- PermissionError: [Errno 13] Permission denied: '/sys/class/powercap/intel-rapl:3/energy_uj'  (/sys/class/powercap/intel-rapl:3/energy_uj)
NO        uJ       cpu_sub          rapl:intel-rapl:3:0:core    <- PermissionError: [Errno 13] Permission denied: '/sys/class/powercap/intel-rapl:3:0/energy_uj'  (/sys/class/powercap/intel-rapl:3:0/energy_uj)
```

## Python packages

```
Python 3.12.3
accelerate==1.16.0
annotated-doc==0.0.7
annotated-types==0.8.0
anyio==4.16.0
click==8.5.1
contourpy==1.4.0
cycler==0.12.1
datasets==5.2.0
dill==0.4.1
filelock==4.3.3
fonttools==4.69.1
fsspec==2026.9.0
h11==0.16.0
hf-xet==1.8.0
httpcore2==2.18.1
httpx2==2.18.1
huggingface_hub==2.6.0
idna==3.21
Jinja2==3.1.6
kernels==0.19.1
kiwisolver==1.5.1
markdown-it-py==4.3.0
MarkupSafe==3.0.4
matplotlib==3.11.2
mdurl==0.1.2
mpmath==1.3.0
multiprocess==0.70.19
networkx==3.7
numpy==2.5.5
packaging==26.4
pandas==3.1.2
peft==0.22.0
pillow==13.0.0
psutil==7.2.2
pyarrow==26.0.1
pydantic==2.14.4
pydantic_core==2.50.5
Pygments==2.21.0
pyparsing==3.3.3
python-dateutil==4.0.0
PyYAML==6.0.4
regex==2026.12.6
rich==15.0.0
safetensors==0.8.0
setuptools==84.2.1
shellingham==1.5.4
sympy==1.14.0
tokenizers==0.23.3
tomlkit==0.15.3
torch==2.14.1+rocm7.2
tqdm==4.70.1
transformers==5.27.0
triton-rocm==3.8.0
trl==1.19.0
truststore==0.10.5
typer==0.29.3
typing-inspection==0.4.5
typing_extensions==4.16.0
tzdata==2026.6
wheel==0.48.0
xxhash==4.1.0
```

## PyTorch

```
torch 2.14.1+rocm7.2 hip 7.2.53211 gpus 4 ['AMD Instinct MI300A', 'AMD Instinct MI300A', 'AMD Instinct MI300A', 'AMD Instinct MI300A']
```

## Settings of the jobs

```
TORCH_BLAS_PREFER_HIPBLASLT=set by power/run_states.sbatch: see that file
USE_HUB_KERNELS=set by power/run_states.sbatch: see that file
HF_HUB_OFFLINE=set by power/run_states.sbatch: see that file
```

## Model, tokenizer and dataset revisions in the cache

```
datasets--HuggingFaceH4--Multilingual-Thinking f423949d2726f5a5633ea10ac45bc1ea1e0de6e7
models--swiss-ai--Apertus-v1.1-4B-Instruct 0d004ae50a03fda815ff7a091a89ab0baec94f3d
models--swiss-ai--Apertus-v1.1-4B 5e18f2c64c9d49fd441977e01c14e667b34374e8
```

## Scripts and configs (sha256, first 16 characters)

```
305b75c6f72771ed power/activity.py
c49cfea1f7bb3836 power/analyze.py
ce788394237974a7 power/check_run.py
299a97a6d93ed20a power/cpu_burn.py
0b82d2a884338a6b power/paper_figure.py
efbbe3317446fd2f power/pause_phase.py
5f715ea10b6f131c power/plot_traces.py
055cbf271e06b4d2 power/power_sampler.py
fa655167bdb2a3c1 power/predict_scale.py
6a2712d5d2052af1 power/run_states.py
aba88e5e6884725a power/summarize_campaign.py
d48ab7ef3ad035de power/train_instrumented.py
7fbec4ec72f4b041 power/admin_suspend_cycle.sh
657652ac542016df power/campaign.sh
69a242d5a574933c power/capture_env.sh
66a9c87630bd77ad power/pause.sh
0df62a99c3833d94 power/probe_counters.sh
ea7a6428f6d55cfc power/resume.sh
6418fb2bf9e717e7 power/selftest.sh
ecdd92f120662915 power/x6_suspend_test.sh
072bfc9a409af501 power/run_states.sbatch
6b9fea4cd481e4f9 power/setup/get_model.sh
38a4498804a14b32 power/setup/get_wheels.sh
e5ae03062f65c73d power/setup/install_node.sh
49db2df35101518f power/setup/requirements.lock.txt
2e4ccc78a0cb6048 configs/power_full.yaml
aab754081d292b94 configs/power_lora.yaml
80435d532f2a1646 configs/ddp4.yaml
```
