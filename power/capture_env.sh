#!/bin/bash
# Write down everything about the node and the software that a reader needs to repeat the runs.
# Run on the compute node, inside a job:   bash power/capture_env.sh > campaigns/<name>/environment.md
# The user name is replaced by <user>.
cd "$(dirname "$0")/.."
[ -f "${VENV:-apertus}/bin/activate" ] && source "${VENV:-apertus}/bin/activate"
PY=$(command -v python || command -v python3)
sec() { printf '\n## %s\n\n```\n' "$1"; }
end() { printf '```\n'; }
{
echo "# Environment of the campaign"
echo
echo "Captured by power/capture_env.sh on $(hostname -s), $(date -Is), job ${SLURM_JOB_ID:-none}."
sec "Node"; lscpu | grep -E "Model name|^CPU\(s\)|Socket|Core\(s\)|Thread|NUMA node"; free -g | head -2; end
sec "Operating system and kernel"; grep PRETTY /etc/os-release; uname -r; end
sec "CPU power management"
echo "cpufreq driver: $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_driver 2>/dev/null)"
echo "cpufreq governor: $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null)"
echo "idle states: $(cat /sys/devices/system/cpu/cpu0/cpuidle/state*/name 2>/dev/null | tr '\n' ' ')"; end
sec "GPUs and ROCm"; amd-smi version 2>&1 | cut -c1-110; amd-smi static --asic 2>/dev/null | grep -E "GPU:|MARKET_NAME|NUM_COMPUTE"; amd-smi static --vram 2>/dev/null | grep -E "GPU:|TYPE|SIZE"; ls -d /opt/rocm-* 2>/dev/null; end
sec "Slurm"; scontrol show config 2>/dev/null | grep -E "^(SLURM_VERSION|ProctrackType|TaskPlugin |AcctGatherEnergyType|AcctGatherNodeFreq|JobAcctGatherType|JobAcctGatherFrequency|SelectType |KillWait)" | tr -s ' '
scontrol show node "$(hostname -s)" 2>/dev/null | grep -o -E "(Gres|CfgTRES|RealMemory)=[^ ]*"; end
sec "Power counters that the sampler reads"; "$PY" power/power_sampler.py --list 2>&1; end
sec "Python packages"; "$PY" --version; "$PY" -m pip freeze 2>/dev/null; end
sec "PyTorch"; "$PY" -c "import torch; print('torch', torch.__version__, 'hip', torch.version.hip, 'gpus', torch.cuda.device_count(), [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())])" 2>&1 | tail -1; end
sec "Settings of the jobs"; for v in TORCH_BLAS_PREFER_HIPBLASLT USE_HUB_KERNELS HF_HUB_OFFLINE; do echo "$v=${!v:-set by power/run_states.sbatch: see that file}"; done; end
sec "Model, tokenizer and dataset revisions in the cache"
for d in "${HF_HOME:-hf_cache}"/hub/*/snapshots/*; do [ -d "$d" ] && echo "$(basename "$(dirname "$(dirname "$d")")") $(basename "$d")"; done; end
sec "Scripts and configs (sha256, first 16 characters)"
git rev-parse HEAD 2>/dev/null | sed 's/^/git commit: /'
sha256sum power/*.py power/*.sh power/*.sbatch power/setup/* configs/power_*.yaml configs/ddp4.yaml 2>/dev/null | awk '{print substr($1,1,16), $2}'; end
} | sed "s/${USER:-nouser}/<user>/g"
