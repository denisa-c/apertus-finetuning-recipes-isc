#!/bin/bash
# Step 2 of the setup. Run on a login node WITH internet (any architecture).
# Downloads the model, the tokenizer of its Instruct sibling (for the chat template) and the
# dataset into ./hf_cache on the shared home. The jobs on node002 then run offline.
#   bash power/setup/get_model.sh
# The revisions are pinned to those used on 8 December 2026. Set a variable to "main" for the newest.
set -euo pipefail
cd "$(dirname "$0")/../.."
MODEL=${MODEL:-swiss-ai/Apertus-v1.1-4B}
MODEL_REV=${MODEL_REV:-5e18f2c64c9d49fd441977e01c14e667b34374e8}
TOKENIZER_REV=${TOKENIZER_REV:-0d004ae50a03fda815ff7a091a89ab0baec94f3d}
DATASET_REV=${DATASET_REV:-f423949d2726f5a5633ea10ac45bc1ea1e0de6e7}
pip3 install -q --target .setup_pylib huggingface_hub datasets     # tools for this script only
export PYTHONPATH=$PWD/.setup_pylib HF_HOME=$PWD/hf_cache
python3 - "$MODEL" "$MODEL_REV" "$TOKENIZER_REV" "$DATASET_REV" <<'PY'
import sys
from huggingface_hub import snapshot_download
from datasets import load_dataset
model, model_rev, tok_rev, data_rev = sys.argv[1:5]
print(snapshot_download(model, revision=model_rev))
# the base model has no chat template: the training script takes the tokenizer of the Instruct model
print(snapshot_download(model + "-Instruct", revision=tok_rev, allow_patterns=["*.json", "*.jinja"]))
print(load_dataset("HuggingFaceH4/Multilingual-Thinking", revision=data_rev))
PY
echo "Model and dataset are in $PWD/hf_cache"
