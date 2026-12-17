#!/bin/bash
# Pause one job step by hand, with the signals of "scontrol suspend":
# SIGTSTP, then SIGSTOP two seconds later. Prints the time of each signal.
#   power/pause.sh <jobid>.<stepid>        find the step with: squeue -s -j <jobid>
set -euo pipefail
STEP=${1:?usage: pause.sh <jobid>.<stepid>}
date +"%s.%N signal_tstp"; scancel -s TSTP "$STEP"
sleep "${STOP_DELAY:-2}"
date +"%s.%N signal_stop"; scancel -s STOP "$STEP"
