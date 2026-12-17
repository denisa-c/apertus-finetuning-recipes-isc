#!/bin/bash
#SBATCH --job-name=apertus-power
#SBATCH --partition=amd
#SBATCH --nodelist=node002
#SBATCH --exclusive
#SBATCH --gres=gpu:4
#SBATCH --time=06:00:00
#SBATCH --output=logs/power-%j.out
#
# One job = one experiment of README_POWER.md. Choose it with EXP:
#
#   sbatch --export=ALL,EXP=idle  power/run_states.sbatch    # step 4: idle baseline
#   sbatch --export=ALL,EXP=x1    power/run_states.sbatch    # CPU only
#   sbatch --export=ALL,EXP=x2    power/run_states.sbatch    # LoRA, 1 GPU
#   sbatch --export=ALL,EXP=x3    power/run_states.sbatch    # LoRA, 4 GPUs
#   sbatch --export=ALL,EXP=x4    power/run_states.sbatch    # full-parameter, 4 GPUs
#
# Options (all through --export):
#   PROTOCOL=states|reference|longpause|holdpause|manypause   default states (reference = never paused)
#   PAUSE_SECONDS=900                     length of the pause for PROTOCOL=longpause, holdpause and manypause
#   CYCLES=30 WORK_JITTER=21 SEED=1       manypause: pauses per job, and the longest random time added to a work phase
#   REPAUSE_CHECK=4 REPAUSE_CONTINUE=2 REPAUSE_MAX=3   check the GPUs this many seconds after SIGSTOP. If one is busy,
#                                         continue the job for REPAUSE_CONTINUE seconds and pause again (0: off, default)
#   REPS=6 WORK=60 OTHER=120              repetitions and state lengths in seconds
#   SAMPLER_HZ=5                          never above 7: faster reading of the GPU sensors raises the idle
#                                         power of the sampler's socket by about 46 W (README, step 2)
#   SAMPLER_EXTRA="--cpuidle --sstat"     extra sources: --cpuidle, --sstat (energy of the whole node from Slurm),
#                                         --ipmi and --amd-smi (only if the probe showed them as OK)
#   FULL_LAUNCH=zero3|ddp4                x4: DeepSpeed (default) or plain multi-GPU
#   TRAIN_EXTRA="--ddp_timeout 10800"     extra arguments for the training script (x2, x3, x4)
#   VENV=apertus                          virtual environment to activate
#   GRES_ONE="--gres=gpu:1" GRES_ALL="--gres=gpu:4"   how this site names GPUs
#
# If your site uses another GPU syntax, change "#SBATCH --gres" above and GRES_ONE/GRES_ALL.
# Check with: scontrol show node node002 | grep -i gres
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-.}"

EXP=${EXP:?set EXP=idle|x1|x2|x3|x4}
PROTOCOL=${PROTOCOL:-states}
REPS=${REPS:-6}; WORK=${WORK:-60}; OTHER=${OTHER:-120}
SAMPLER_HZ=${SAMPLER_HZ:-5}
SAMPLER_EXTRA=${SAMPLER_EXTRA:---cpuidle --sstat}
VENV=${VENV:-apertus}
GRES_ONE=${GRES_ONE:---gres=gpu:1}; GRES_ALL=${GRES_ALL:---gres=gpu:4}
NCPU=${SLURM_CPUS_ON_NODE:-96}

# shellcheck disable=SC1090
[ -f "$VENV/bin/activate" ] && source "$VENV/bin/activate"
# node002 has python3 but no "python" outside a virtual environment
PY=$(command -v python || command -v python3) || { echo "no python found"; exit 2; }
# the cache that power/setup/get_model.sh filled, unless HF_HOME is set already
[ -z "${HF_HOME:-}" ] && [ -d "$PWD/hf_cache" ] && export HF_HOME="$PWD/hf_cache"
export HF_HUB_OFFLINE=${HF_HUB_OFFLINE:-1}       # the model and dataset are downloaded in step 3
export TOKENIZERS_PARALLELISM=false
# node002 has no internet, so the optimized kernels of the Hugging Face hub can't be fetched.
# The model then runs on plain PyTorch operations. Set USE_HUB_KERNELS=YES if the kernels are in the cache.
export USE_HUB_KERNELS=${USE_HUB_KERNELS:-NO}
# With PyTorch 2.14.1+rocm7.2 on the MI300A, the default math library (hipBLASLt) needs about a
# second per linear layer in the bfloat16 backward pass. rocBLAS does not. See README_POWER.md, step 3.
export TORCH_BLAS_PREFER_HIPBLASLT=${TORCH_BLAS_PREFER_HIPBLASLT:-0}

case "$EXP" in
  idle) PROTOCOL=idle; SRUN_ARGS=""; CMD=() ;;
  x1)   SRUN_ARGS="--ntasks=1 --cpus-per-task=$NCPU"
        CMD=("$PY" power/cpu_burn.py --procs "$NCPU")
        WORK=$((WORK * 2)); OTHER=$((OTHER * 2)) ;;   # twice as long, as in the paper
  x2)   SRUN_ARGS="--ntasks=1 --cpus-per-task=$((NCPU / 4)) $GRES_ONE"
        CMD=("$PY" power/train_instrumented.py --config configs/power_lora.yaml ${TRAIN_EXTRA:-}) ;;
  x3)   SRUN_ARGS="--ntasks=1 --cpus-per-task=$NCPU $GRES_ALL"
        CMD=(accelerate launch --config_file configs/ddp4.yaml power/train_instrumented.py --config configs/power_lora.yaml ${TRAIN_EXTRA:-}) ;;
  x4)   SRUN_ARGS="--ntasks=1 --cpus-per-task=$NCPU $GRES_ALL"
        CMD=(accelerate launch --config_file "configs/${FULL_LAUNCH:-zero3}.yaml" power/train_instrumented.py --config configs/power_full.yaml ${TRAIN_EXTRA:-}) ;;
  *)    echo "unknown EXP=$EXP"; exit 2 ;;
esac

case "$EXP" in x2|x3|x4)   # fail now, not after the startup timeout
  "$PY" -c "import torch, transformers, trl" || { echo "the training environment is missing: see README_POWER.md step 3 (VENV=$VENV)"; exit 2; } ;;
esac

TAG="${EXP}_${PROTOCOL}"
[ "$PROTOCOL" = longpause ] && TAG="${TAG}_${PAUSE_SECONDS:-120}s"
OUT=${OUT:-runs/${TAG}_${SLURM_JOB_ID}}
mkdir -p "$OUT" logs

# Record the conditions of the run next to the data.
{
  echo "job=$SLURM_JOB_ID host=$(hostname -s) date=$(date -Is) exp=$EXP protocol=$PROTOCOL"
  echo "reps=$REPS work=$WORK other=$OTHER sampler_hz=$SAMPLER_HZ sampler_extra=$SAMPLER_EXTRA"
  echo "cmd=${CMD[*]:-none} srun_args=$SRUN_ARGS"
  echo "--- other users on the node"; who 2>/dev/null || true
  echo "--- other jobs on the node"; squeue -w "$(hostname -s)" -h -o "%i %u %j %T" 2>/dev/null || true
  echo "--- amd-smi"; (amd-smi version; amd-smi list) 2>&1 || true
  echo "--- python"; "$PY" -c "import torch, transformers; print('torch', torch.__version__, 'transformers', transformers.__version__)" 2>&1 || true
} > "$OUT/conditions.txt"

# The sampler runs in the batch step, so a pause of the workload step does not stop it.
# shellcheck disable=SC2086
"$PY" power/power_sampler.py --out "$OUT/power.csv" --hz "$SAMPLER_HZ" $SAMPLER_EXTRA &
SAMPLER=$!
trap 'kill $SAMPLER 2>/dev/null || true' EXIT
sleep 2

"$PY" power/run_states.py --out "$OUT" --protocol "$PROTOCOL" --reps "$REPS" --work "$WORK" --other "$OTHER" \
    --pause-seconds "${PAUSE_SECONDS:-120}" --cycles "${CYCLES:-30}" --work-jitter "${WORK_JITTER:-0}" --seed "${SEED:-1}" --repause-check "${REPAUSE_CHECK:-0}" --repause-continue "${REPAUSE_CONTINUE:-2}" --repause-max "${REPAUSE_MAX:-3}" --launcher srun --srun-args "$SRUN_ARGS" -- ${CMD[@]+"${CMD[@]}"}

kill $SAMPLER; wait $SAMPLER 2>/dev/null || true
echo "Run finished: $OUT"
echo "Next: python3 power/check_run.py $OUT && python3 power/analyze.py $OUT"
