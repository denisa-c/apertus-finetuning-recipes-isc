#!/bin/bash
# FOR THE ADMINISTRATOR (needs the right to run "scontrol suspend").
# Pauses one running job the way a site would during a request from the power grid, several times:
# "scontrol suspend" (Slurm sends SIGTSTP, then SIGSTOP, and freezes the control group), then "scontrol resume".
# It changes nothing else. It writes the times of the commands to <folder>/states.csv.
#
#   bash admin_suspend_cycle.sh <jobid> <folder> [repetitions] [work s] [pause s]
#
# Defaults: 6 repetitions, 60 s of work, 120 s paused: about 18 minutes.
# The job is resumed if the script is interrupted. The job owner gives you both arguments,
# see power/x6_suspend_test.sh.
set -uo pipefail
JOB=${1:?job id}; OUT=${2:?folder for the log}; REPS=${3:-6}; WORK=${4:-60}; PAUSE=${5:-120}
STATE=$(squeue -j "$JOB" -h -o %T 2>/dev/null)
[ "$STATE" = RUNNING ] || { echo "job $JOB is not running (state: ${STATE:-not found}). Nothing done."; exit 1; }
LOG="$OUT/states.csv"
if ! { mkdir -p "$OUT" && touch "$LOG"; } 2>/dev/null; then
  LOG="/tmp/x6_states_$JOB.csv"; echo "cannot write to $OUT, logging to $LOG instead. Please send this file to the job owner."
fi
[ -s "$LOG" ] || echo "t_wall,rep,kind,name" > "$LOG"
chmod a+r "$LOG" 2>/dev/null
mark() { echo "$(date +%s.%N),$1,$2,$3" | tee -a "$LOG"; }
trap 'scontrol resume "$JOB" 2>/dev/null; echo "job $JOB resumed (or was running)"' EXIT
for rep in $(seq 0 $((REPS - 1))); do
  mark "$rep" state work1; sleep "$WORK"
  # the state starts before the command, so the power change belongs to the new state
  mark "$rep" state paused
  mark "$rep" event signal_tstp
  if ! scontrol suspend "$JOB"; then echo "scontrol suspend failed. Stopping."; exit 2; fi
  mark "$rep" event signal_stop
  sleep "$PAUSE"
  mark "$rep" state work2
  mark "$rep" event signal_cont
  if ! scontrol resume "$JOB"; then echo "scontrol resume failed. PLEASE RESUME JOB $JOB BY HAND."; exit 3; fi
  mark "$rep" event signal_cont_done
  sleep "$WORK"
done
mark $((REPS - 1)) state end
trap - EXIT
echo "Done. The log is $LOG. Thank you."
