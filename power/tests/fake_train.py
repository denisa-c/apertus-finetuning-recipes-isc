#!/usr/bin/env python3
"""Stand-in for the fine-tuning job, for tests without PyTorch and without a GPU.

It imports the real PowerTestCallback of power/train_instrumented.py and drives it the
way the trainer does: one on_step_end and one on_log call per step. The loss depends
only on the step number, so a paused run and a never-paused run must log the same loss.

  POWER_RUN_DIR=/tmp/x python power/tests/fake_train.py --ranks 2 --step-ms 50
"""
import argparse
import os
import subprocess
import sys
import time
import types

# train_instrumented.py imports datasets, transformers and trl at the top. Give it empty ones.
for name, attrs in (("datasets", ["load_dataset"]),
                    ("transformers", ["AutoModelForCausalLM", "AutoTokenizer"]),
                    ("trl", ["ModelConfig", "ScriptArguments", "SFTConfig", "SFTTrainer", "TrlParser", "get_peft_config"])):
    mod = types.ModuleType(name)
    for a in attrs:
        setattr(mod, a, None)
    sys.modules[name] = mod
sys.modules["transformers"].TrainerCallback = object
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import train_instrumented as ti  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ranks", type=int, default=1, help="number of processes, as with 4 GPUs")
    p.add_argument("--step-ms", type=float, default=50)
    a = p.parse_args()
    children = []
    if "LOCAL_RANK" not in os.environ:
        for r in range(1, a.ranks):
            children.append(subprocess.Popen([sys.executable, __file__, "--step-ms", str(a.step_ms), "--ranks", str(a.ranks)],
                                             env=dict(os.environ, LOCAL_RANK=str(r))))
    cb = ti.PowerTestCallback()
    state = types.SimpleNamespace(global_step=0, is_world_process_zero=ti.RANK == 0)
    control = types.SimpleNamespace(should_training_stop=False)
    args = types.SimpleNamespace(world_size=a.ranks)
    while not control.should_training_stop:
        time.sleep(a.step_ms / 1e3)  # the "training step"
        state.global_step += 1
        cb.on_step_end(args, state, control)
        if ti.RANK == 0:
            cb.on_log(None, state, control, logs={"loss": 2.0 / (1 + 0.01 * state.global_step)})
    sys.exit(max([c.wait() for c in children], default=0))


if __name__ == "__main__":
    main()
