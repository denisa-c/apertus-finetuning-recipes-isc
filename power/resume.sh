#!/bin/bash
# Continue a job step that power/pause.sh paused.
#   power/resume.sh <jobid>.<stepid>
set -euo pipefail
STEP=${1:?usage: resume.sh <jobid>.<stepid>}
date +"%s.%N signal_cont"; scancel -s CONT "$STEP"
