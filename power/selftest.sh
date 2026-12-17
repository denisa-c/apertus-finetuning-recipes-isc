#!/bin/bash
# Local validation of every script, without a cluster, a GPU or PyTorch. Takes about 3 minutes.
#   bash power/selftest.sh [folder]
#
#   1. Syntax of every script and config.
#   2. analyze.py against a made-up run whose answer is known (power/tests/test_analysis.py).
#   3. The whole chain with a simulated power counter that follows the states of the driver:
#      a. CPU job, protocol "states"
#      b. stand-in training job with 2 processes: "reference", "states", "longpause"
#      c. protocol "idle"
#      Each run must pass power/check_run.py. The paused training run must log the same
#      loss as the reference run.
#   4. The checker itself: it must reject a run whose sampler was stopped by the pause.
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${1:-${TMPDIR:-/tmp}/power_selftest_$$}
rm -rf "$OUT"; mkdir -p "$OUT"
PY=${PYTHON:-python3}
FAILED=0
step() { printf '\n=== %s\n' "$1"; }
must() { if "$@"; then echo "ok: $*"; else echo "FAILED: $*"; FAILED=$((FAILED + 1)); fi; }

step "1. syntax"
for f in power/*.py power/tests/*.py; do must $PY -m py_compile "$f"; done
for f in power/*.sh power/*.sbatch; do must bash -n "$f"; done
if $PY -c "import yaml" 2>/dev/null; then
  for f in configs/power_*.yaml configs/ddp4.yaml; do must $PY -c "import yaml,sys; yaml.safe_load(open(sys.argv[1]))" "$f"; done
else echo "skipped: YAML check (no yaml module in $PY)"; fi

step "2. analysis against a known answer"
must $PY power/tests/test_analysis.py "$OUT/truth"

# chain NAME PROTOCOL EXTRA-DRIVER-ARGS -- WORKLOAD...
chain() {
  local name=$1 protocol=$2; shift 2
  local run="$OUT/$name"
  mkdir -p "$run"
  $PY power/power_sampler.py --backend mock --mock-follow "$run/states.csv" --out "$run/power.csv" --hz 5 &
  local sampler=$!
  sleep 1
  must $PY power/run_states.py --out "$run" --launcher local --protocol "$protocol" --stop-delay 1 "$@" > "$run/driver.log"
  sleep 0.5; kill $sampler; wait $sampler 2>/dev/null
  must $PY power/check_run.py "$run" --tail 2
}

step "3a. CPU job, protocol states"
chain cpu states --reps 2 --work 4 --other 5 -- $PY power/cpu_burn.py --procs 2

step "3b. stand-in training job, 2 processes: reference, states, longpause"
chain train_ref reference --reps 1 --work 6 --other 3 -- $PY power/tests/fake_train.py --ranks 2 --step-ms 200
chain train_states states --reps 2 --work 4 --other 5 -- $PY power/tests/fake_train.py --ranks 2 --step-ms 200
chain train_long longpause --reps 1 --work 4 --other 3 --pause-seconds 8 -- $PY power/tests/fake_train.py --ranks 2 --step-ms 200
$PY power/analyze.py "$OUT/train_states" --tail 2 --reference "$OUT/train_ref" > "$OUT/train_states/analyze.log"
# last table row of the workload section: | rep | ... | loss compared | identical | max abs diff |
LOSS=$(grep -E '^\| 1 \|' "$OUT/train_states/analysis/summary.md" | tail -1 | awk -F'|' '{gsub(/ /,"",$9); gsub(/ /,"",$10); print $9, $10}')
echo "loss values compared with the reference run, and identical: $LOSS"
must test -n "$LOSS"
# shellcheck disable=SC2086
must $PY -c "import sys; n, same = int(sys.argv[1]), int(sys.argv[2]); sys.exit(0 if n > 20 and n == same else 1)" $LOSS
must grep -q "| 0 | 8.0 | True | True | 0 |" <($PY power/analyze.py "$OUT/train_long" --tail 2)

if $PY -c "import matplotlib" 2>/dev/null; then
  must $PY power/plot_traces.py "$OUT/train_states" "$OUT/truth" > /dev/null
  must test -s "$OUT/train_states/analysis/trace_repetitions.pdf"
  must $PY power/paper_figure.py "$OUT/truth" > /dev/null
else echo "skipped: figures (no matplotlib in $PY)"; fi

step "3c. protocol idle"
chain idle idle --reps 2 --other 4

step "4. the checker must reject a broken run"
BAD="$OUT/broken"; cp -r "$OUT/cpu" "$BAD"
# remove the samples of the first pause, as if the pause had stopped the sampler
$PY - "$BAD" <<'EOF'
import csv, sys, os
run = sys.argv[1]
rows = list(csv.DictReader(open(os.path.join(run, "states.csv"))))
t0 = next(float(r["t_wall"]) for r in rows if r["name"] == "paused")
t1 = next(float(r["t_wall"]) for r in rows if r["name"] == "work2")
lines = open(os.path.join(run, "power.csv")).read().splitlines()
keep = [lines[0]] + [l for l in lines[1:] if not t0 <= float(l.split(",")[1]) < t1]
open(os.path.join(run, "power.csv"), "w").write("\n".join(keep) + "\n")
EOF
if $PY power/check_run.py "$BAD" --tail 2 > "$BAD/check.log"; then echo "FAILED: the checker accepted the broken run"; FAILED=$((FAILED + 1))
else echo "ok: the checker rejected it:"; grep FAIL "$BAD/check.log"; fi

echo
if [ "$FAILED" -eq 0 ]; then echo "SELF-TEST PASSED. Files are in $OUT"
else echo "SELF-TEST FAILED: $FAILED checks. Files are in $OUT"; exit 1; fi
