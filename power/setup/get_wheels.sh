#!/bin/bash
# Step 1 of the setup. Run on a login node WITH internet (any architecture).
# node002 has no internet, so this downloads the x86_64 wheels into ./wheels on the shared home.
#   bash power/setup/get_wheels.sh
# The exact versions are pinned in power/setup/requirements.lock.txt (the environment of 8 December 2026:
# PyTorch 2.14.1 for ROCm 7.2). For another ROCm version, set LOCK= (empty) and TORCH and INDEX.
set -euo pipefail
cd "$(dirname "$0")/../.."
LOCK=${LOCK-power/setup/requirements.lock.txt}
TORCH=${TORCH:-torch==2.14.1+rocm7.2}
INDEX=${INDEX:-https://download.pytorch.org/whl/rocm7.2}
P=""
for tag in manylinux_2_39 manylinux_2_34 manylinux_2_28 manylinux_2_27 manylinux_2_24 manylinux_2_17 manylinux2014 manylinux_2_12 manylinux2010 manylinux_2_5 manylinux1 linux; do
  P="$P --platform ${tag}_x86_64"
done
if [ -n "$LOCK" ]; then WHAT="-r $LOCK"
else WHAT="$TORCH kernels>=0.9.0 peft>=0.17.0 trl>=0.21.0 transformers>=4.55.0 accelerate datasets matplotlib"; fi
# shellcheck disable=SC2086
pip3 download $P --python-version 3.12 --only-binary=:all: -d wheels \
  --index-url "$INDEX" --extra-index-url https://pypi.org/simple $WHAT pip setuptools wheel
echo "Wheels are in $PWD/wheels"
echo "Not included: deepspeed (it has no wheel). X4 uses plain multi-GPU training (FULL_LAUNCH=ddp4)."
