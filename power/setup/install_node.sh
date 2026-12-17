#!/bin/bash
# Step 3c. Run ON node002 (x86_64, no internet). Builds the virtual environment ./apertus
# from ./wheels and checks that PyTorch sees the GPUs.
#   srun -p amd -w node002 --gres=gpu:4 --cpus-per-task=24 --time=00:30:00 power/setup/install_node.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
TORCH=${TORCH:-torch==2.14.1+rocm7.2}
# node002 has python3.12 but no ensurepip, so create the environment without pip and run pip from its wheel
[ -d apertus ] || python3.12 -m venv --without-pip apertus
source apertus/bin/activate
PIPWHL=$(ls wheels/pip-*.whl | tail -1)
python "$PIPWHL/pip" install -q --no-index --find-links wheels pip setuptools wheel
if [ -f power/setup/requirements.lock.txt ] && [ -z "${NO_LOCK:-}" ]; then python -m pip install -q --no-index --find-links wheels -r power/setup/requirements.lock.txt
else python -m pip install -q --no-index --find-links wheels "$TORCH" kernels peft trl transformers accelerate datasets matplotlib; fi
python - <<'PY'
import torch, transformers, trl, peft, accelerate, datasets
print("torch", torch.__version__, "hip", torch.version.hip, "gpus", torch.cuda.device_count())
print("transformers", transformers.__version__, "trl", trl.__version__, "peft", peft.__version__,
      "accelerate", accelerate.__version__, "datasets", datasets.__version__)
print([torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())])
PY
echo "Environment is in $PWD/apertus"
