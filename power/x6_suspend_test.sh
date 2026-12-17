#!/bin/bash
# X6: the pause as a site would do it, with "scontrol suspend". Needs the administrator for one command.
# Run from the root of the repository on a login node of hpcats.
#
#   bash power/x6_suspend_test.sh start [hours]    you: start the two jobs. Prints the command for the administrator
#   bash power/x6_suspend_test.sh finish <folder>  you: after the administrator is done. Stops the jobs, analyses
#
# start queues two jobs on the node, which share it:
#   x6-sampler  records the power. It is not suspended.
#   x6-train    LoRA fine-tuning of Apertus on 4 GPUs. It trains until its time limit (default 4 hours).
# Both jobs ask for memory explicitly. Without it, the first job gets all memory of the node
# (DefMemPerNode is unlimited) and the second one waits.
# The administrator suspends and resumes x6-train with power/admin_suspend_cycle.sh at any time in that window.
set -euo pipefail
cd "$(dirname "$0")/.."
NODE=${NODE:-node002}; PARTITION=${PARTITION:-amd}

case "${1:-}" in
start)
  HOURS=${2:-4}
  OUT="$PWD/runs/x6_$(date +%Y%m%d_%H%M)"
  mkdir -p "$OUT/rep00" "$OUT/admin"
  chmod 777 "$OUT/admin"            # the administrator writes the times of the commands here
  A=$(sbatch --parsable -p "$PARTITION" -w "$NODE" --cpus-per-task=2 --mem=4G --time="$HOURS:00:00" -J x6-sampler -o "$OUT/sampler.log" \
      --wrap "python3 power/power_sampler.py --out '$OUT/power.csv' --hz 5 --cpuidle --sstat")
  B=$(sbatch --parsable -p "$PARTITION" -w "$NODE" --gres=gpu:4 --cpus-per-task=90 --mem=400G --time="$HOURS:00:00" -J x6-train -o "$OUT/rep00/workload.log" \
      --export="ALL,POWER_RUN_DIR=$OUT/rep00,HF_HOME=$PWD/hf_cache,HF_HUB_OFFLINE=1,USE_HUB_KERNELS=NO,TORCH_BLAS_PREFER_HIPBLASLT=0,TOKENIZERS_PARALLELISM=false" \
      --wrap ". apertus/bin/activate; accelerate launch --config_file configs/ddp4.yaml power/train_instrumented.py --config configs/power_lora.yaml --ddp_timeout 86400")
  printf 'sampler=%s\ntrain=%s\nstarted=%s\nhours=%s\n' "$A" "$B" "$(date -Is)" "$HOURS" > "$OUT/jobs.txt"
  echo "Jobs: x6-sampler $A, x6-train $B. They run for up to $HOURS hours."
  echo "Training has started when this file exists:  $OUT/rep00/ready"
  echo
  echo "Give the administrator this one command (about 18 minutes, any time while job $B runs):"
  echo
  echo "  bash $PWD/power/admin_suspend_cycle.sh $B $OUT/admin"
  echo
  echo "Afterwards:  bash power/x6_suspend_test.sh finish $OUT"
  ;;
finish)
  OUT=${2:?usage: x6_suspend_test.sh finish <folder>}
  # shellcheck disable=SC1090
  A=$(grep '^sampler=' "$OUT/jobs.txt" | cut -d= -f2); B=$(grep '^train=' "$OUT/jobs.txt" | cut -d= -f2)
  scancel "$A" "$B" 2>/dev/null || true
  sleep 5
  [ -s "$OUT/admin/states.csv" ] || { echo "No $OUT/admin/states.csv. Did the administrator run the command? If the log went to /tmp, copy it there."; exit 2; }
  cp "$OUT/admin/states.csv" "$OUT/states.csv"
  echo "Jobs stopped. To check, analyse and draw (on the node, or copy the folder to your laptop):"
  echo "  python3 power/check_run.py $OUT; python3 power/analyze.py $OUT --keep-warmup"
  echo "  python3 power/plot_traces.py $OUT; python3 power/paper_figure.py $OUT --keep-warmup --label 'LoRA on 4 GPUs, paused with scontrol suspend'"
  ;;
*) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
