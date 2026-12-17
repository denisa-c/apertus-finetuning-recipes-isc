#!/bin/bash
# One entry point for the whole measurement campaign of the paper.
# Run every command from the root of the repository, on a login node of hpcats.
#
#   bash power/campaign.sh setup                  once: download, install on the node, smoke check
#   bash power/campaign.sh submit [name]          queue all experiments as one chain of jobs
#   bash power/campaign.sh status  campaigns/<name>
#   bash power/campaign.sh process campaigns/<name>   check, analyse, draw, summarise
#
# Options for submit (environment variables):
#   QUICK=1            short states and two repetitions: a rehearsal of about one hour, not for the paper
#   REPEAT=1           the repeats of the long-pause runs and of the idle run (second table below), about 15 h
#   PAUSETEST=1        the tests of the pauses with a busy GPU (third table below), about 5 h
#   REPAUSETEST=1      pause again when a GPU is busy (fourth table below), about 4 h
#   AFTER=<job id>     start the chain only after this job has ended
#   ONLY="idle x3ref x3"   run only these experiments (keys of the table below)
#   NODE=node002 PARTITION=amd
#
# Everything of one campaign lands in campaigns/<name>/:
#   manifest.tsv      one line per experiment: key, job id, folder, settings
#   environment.md    hardware, software versions, model revisions, checksums of the scripts
#   <key>/            the run folder of each experiment (raw data, analysis, figures)
#   logs/             the Slurm logs
#   summary.md, summary.csv, summary.tex, fig_campaign.pdf   after "process"
set -euo pipefail
cd "$(dirname "$0")/.."
NODE=${NODE:-node002}; PARTITION=${PARTITION:-amd}

# key | EXP | settings (passed to power/run_states.sbatch) | time limit | reference run to compare the loss with
# The order is the order of execution. The idle run comes first, on a cool node.
FULL='
idle   | idle | REPS=1,OTHER=600                               | 00:20:00 |
x3ref  | x3   | PROTOCOL=reference,REPS=2                      | 00:30:00 |
x3     | x3   |                                                | 01:40:00 | x3ref
x4ref  | x4   | PROTOCOL=reference,REPS=2,FULL_LAUNCH=ddp4     | 00:30:00 |
x4     | x4   | FULL_LAUNCH=ddp4                               | 01:40:00 | x4ref
x2ref  | x2   | PROTOCOL=reference,REPS=2                      | 00:30:00 |
x2     | x2   |                                                | 01:40:00 | x2ref
x1     | x1   |                                                | 02:30:00 |
x5a    | x3   | PROTOCOL=longpause,PAUSE_SECONDS=120,REPS=3    | 00:40:00 |
x5b    | x3   | PROTOCOL=longpause,PAUSE_SECONDS=2100,REPS=1   | 01:10:00 |
x5c    | x3   | PROTOCOL=longpause,PAUSE_SECONDS=7200,REPS=1   | 02:40:00 |
x5d    | x3   | PROTOCOL=longpause,PAUSE_SECONDS=2100,REPS=1,TRAIN_EXTRA=--ddp_timeout 10800 | 01:10:00 |
'
# Rehearsal: the same chain with short states. One measured repetition, so no variation.
SHORT='
idle   | idle | REPS=2,OTHER=60                                          | 00:10:00 |
x3ref  | x3   | PROTOCOL=reference,REPS=2,WORK=30,OTHER=30               | 00:20:00 |
x3     | x3   | REPS=2,WORK=45,OTHER=60                                  | 00:30:00 | x3ref
x4ref  | x4   | PROTOCOL=reference,REPS=2,WORK=30,OTHER=30,FULL_LAUNCH=ddp4 | 00:20:00 |
x4     | x4   | REPS=2,WORK=45,OTHER=60,FULL_LAUNCH=ddp4                 | 00:30:00 | x4ref
x2ref  | x2   | PROTOCOL=reference,REPS=2,WORK=30,OTHER=30               | 00:20:00 |
x2     | x2   | REPS=2,WORK=45,OTHER=60                                  | 00:30:00 | x2ref
x1     | x1   | REPS=2,WORK=20,OTHER=30                                  | 00:20:00 |
x5a    | x3   | PROTOCOL=longpause,PAUSE_SECONDS=60,REPS=2,WORK=45,OTHER=30 | 00:20:00 |
'

# Repeats of the runs that had a single run in the first campaign, to reach five in total:
# x5b, x5c and x5d had 1 run (4 more), x5a had 3 (2 more), the idle run of 600 s had 1 (6 more, the first is the warm-up).
# Every repetition of a long-pause run starts the job anew, so each one is an independent test of survival.
REPEAT_TABLE='
x5a    | x3   | PROTOCOL=longpause,PAUSE_SECONDS=120,REPS=2    | 00:30:00 |
idle   | idle | REPS=6,OTHER=600                               | 01:10:00 |
x5d    | x3   | PROTOCOL=longpause,PAUSE_SECONDS=2100,REPS=4,TRAIN_EXTRA=--ddp_timeout 10800 | 03:10:00 |
x5b    | x3   | PROTOCOL=longpause,PAUSE_SECONDS=2100,REPS=4   | 03:10:00 |
x5c    | x3   | PROTOCOL=longpause,PAUSE_SECONDS=7200,REPS=4   | 09:00:00 |
'

# Tests of the pauses in which a GPU stays busy (LoRA step about 20 s, full-parameter step about 11 s):
#   hold   pause only after the job finished its training step and holds: work 120 s, pause 300 s, 1 warm-up and 5 pauses
#   rate   one job with 30 pauses of 60 s at random points of a training step
PAUSE_TABLE='
x3hold | x3   | PROTOCOL=holdpause,WORK=120,OTHER=60,PAUSE_SECONDS=300                         | 02:00:00 |
x3rate | x3   | PROTOCOL=manypause,REPS=1,WORK=40,WORK_JITTER=21,PAUSE_SECONDS=60,CYCLES=30,OTHER=120 | 01:30:00 |
x4hold | x4   | PROTOCOL=holdpause,WORK=120,OTHER=60,PAUSE_SECONDS=300,FULL_LAUNCH=ddp4        | 02:00:00 |
x4rate | x4   | PROTOCOL=manypause,REPS=1,WORK=40,WORK_JITTER=12,PAUSE_SECONDS=60,CYCLES=30,OTHER=120,FULL_LAUNCH=ddp4 | 01:30:00 |
'

# Pause again when a GPU is busy: the rate runs again, with a check of the GPUs 10 s after SIGSTOP (at 4 s the GPUs still finish the work that was launched).
# x3fix pauses at the fixed point of the step at which a GPU stays busy in most pauses (10 job starts).
REPAUSE_TABLE='
x3again | x3   | PROTOCOL=manypause,REPS=1,WORK=40,WORK_JITTER=21,PAUSE_SECONDS=120,CYCLES=30,OTHER=120,REPAUSE_CHECK=10,SEED=2 | 02:20:00 |
x4again | x4   | PROTOCOL=manypause,REPS=1,WORK=40,WORK_JITTER=12,PAUSE_SECONDS=120,CYCLES=30,OTHER=120,REPAUSE_CHECK=10,SEED=2,FULL_LAUNCH=ddp4 | 02:20:00 |
x3fix   | x3   | PROTOCOL=longpause,PAUSE_SECONDS=120,REPS=10,OTHER=30,REPAUSE_CHECK=10 | 01:30:00 |
'

trim() { echo "$1" | sed 's/^ *//; s/ *$//'; }

cmd_setup() {
  bash power/setup/get_wheels.sh
  bash power/setup/get_model.sh
  srun -p "$PARTITION" -w "$NODE" --gres=gpu:4 --cpus-per-task=24 --time=00:30:00 power/setup/install_node.sh
  echo "Setup finished. Next: bash power/campaign.sh submit"
}

cmd_submit() {
  local name=${1:-$(date +%Y-%m-%d)$([ -n "${QUICK:-}" ] && echo _quick)}
  local C="$PWD/campaigns/$name"
  [ -e "$C/manifest.tsv" ] && { echo "campaigns/$name exists already. Choose another name."; exit 2; }
  [ -d apertus ] && [ -d hf_cache ] || { echo "No ./apertus or ./hf_cache. Run: bash power/campaign.sh setup"; exit 2; }
  mkdir -p "$C/logs"
  local table=$FULL; [ -n "${QUICK:-}" ] && table=$SHORT; [ -n "${REPEAT:-}" ] && table=$REPEAT_TABLE; [ -n "${PAUSETEST:-}" ] && table=$PAUSE_TABLE; [ -n "${REPAUSETEST:-}" ] && table=$REPAUSE_TABLE
  printf 'key\texp\tsettings\treference\tjobid\tfolder\n' > "$C/manifest.tsv"
  echo "campaign=$name quick=${QUICK:-0} node=$NODE partition=$PARTITION submitted=$(date -Is)" > "$C/campaign.txt"
  # first job: write down the environment
  local prev
  prev=$(sbatch --parsable -p "$PARTITION" -w "$NODE" --exclusive --gres=gpu:4 --time=00:05:00 -J pw-env \
         ${AFTER:+--dependency=afterany:$AFTER} \
         -o "$C/logs/env-%j.out" --wrap "bash power/capture_env.sh > '$C/environment.md'")
  echo "env      job $prev"
  while IFS='|' read -r key exp settings limit ref; do
    key=$(trim "$key"); [ -z "$key" ] && continue
    exp=$(trim "$exp"); settings=$(trim "$settings"); limit=$(trim "$limit"); ref=$(trim "${ref:-}")
    if [ -n "${ONLY:-}" ] && ! echo " $ONLY " | grep -q " $key "; then continue; fi
    local export="ALL,EXP=$exp,OUT=$C/$key"; [ -n "$settings" ] && export="$export,$settings"
    prev=$(sbatch --parsable -p "$PARTITION" -w "$NODE" --time="$limit" -J "pw-$key" -o "$C/logs/$key-%j.out" \
           --dependency=afterany:"$prev" --export="$export" power/run_states.sbatch)
    # "-" stands for an empty field: the shell would merge two tabs when it reads the file back
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$key" "$exp" "${settings:--}" "${ref:--}" "$prev" "$key" >> "$C/manifest.tsv"
    printf '%-8s job %s  (%s, limit %s)\n' "$key" "$prev" "${settings:-standard protocol}" "$limit"
  done <<< "$table"
  echo
  echo "Queued as one chain. Follow it with:   bash power/campaign.sh status campaigns/$name"
  echo "When all jobs have ended:              bash power/campaign.sh process campaigns/$name"
}

cmd_status() {
  local C=${1:?usage: campaign.sh status campaigns/<name>}
  tail -n +2 "$C/manifest.tsv" | while IFS=$'\t' read -r key exp settings ref job folder; do
    local state
    state=$(squeue -j "$job" -h -o "%T %M" 2>/dev/null || true)
    [ -z "$state" ] && state=$(sacct -j "$job" -X -n -o State,Elapsed 2>/dev/null | head -1 | tr -s ' ')
    local data="no data"; [ -f "$C/$folder/states.csv" ] && data="$(grep -c ',state,' "$C/$folder/states.csv") states logged"
    grep -q ',state,end$' "$C/$folder/states.csv" 2>/dev/null && data="complete"
    printf '%-8s job %-7s %-22s %s\n' "$key" "$job" "${state:-unknown}" "$data"
  done
}

# the work of "process": needs python3 with matplotlib
cmd_process_inner() {
  local C=${1:?}
  local PY; PY=$(command -v python || command -v python3)
  tail -n +2 "$C/manifest.tsv" | while IFS=$'\t' read -r key exp settings ref job folder; do
    local R="$C/$folder"
    [ -f "$R/states.csv" ] || { echo "$key: no data, skipped"; continue; }
    echo "== $key"
    "$PY" power/check_run.py "$R" > "$R/check.txt" 2>&1 || true
    tail -1 "$R/check.txt"
    local refarg=(); [ "$ref" != "-" ] && [ -d "$C/$ref" ] && refarg=(--reference "$C/$ref")
    "$PY" power/analyze.py "$R" ${refarg[@]+"${refarg[@]}"} > /dev/null
    "$PY" power/plot_traces.py "$R" --title "$key" > /dev/null
    # the figure for the paper, for every run with a pause
    case "$key" in
      x1) "$PY" power/paper_figure.py "$R" --label "CPU job on the 96 cores, no GPU work" > /dev/null ;;
      x2) "$PY" power/paper_figure.py "$R" --label "Apertus 1.1 4B, LoRA fine-tuning on 1 GPU" > /dev/null ;;
      x3) "$PY" power/paper_figure.py "$R" --label "Apertus 1.1 4B, LoRA fine-tuning on 4 GPUs" > /dev/null ;;
      x4) "$PY" power/paper_figure.py "$R" --label "Apertus 1.1 4B, full-parameter fine-tuning on 4 GPUs" > /dev/null ;;
    esac
  done
  "$PY" power/summarize_campaign.py "$C"
}

cmd_process() {
  local C=${1:?usage: campaign.sh process campaigns/<name>}
  if python3 -c "import matplotlib" 2>/dev/null; then cmd_process_inner "$C"
  elif command -v srun >/dev/null && [ -d apertus ]; then
    # the login node has no matplotlib, and the environment only runs on the compute node
    srun -p "$PARTITION" -w "$NODE" --cpus-per-task=4 --time=00:30:00 \
      bash -c "source apertus/bin/activate; bash power/campaign.sh process-inner '$C'"
  else echo "python3 with matplotlib is needed (pip install matplotlib), or run this on hpcats."; exit 2; fi
}

case "${1:-}" in
  setup) cmd_setup ;;
  submit) shift; cmd_submit "$@" ;;
  status) shift; cmd_status "$@" ;;
  process) shift; cmd_process "$@" ;;
  process-inner) shift; cmd_process_inner "$@" ;;
  *) sed -n '2,21p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
