#!/usr/bin/env python3
"""Apertus fine-tuning as in sft_train.py, instrumented for the pause tests.

Same model, dataset and trainer as sft_train.py. Three additions:
  1. Every process logs each training step with a timestamp (steps_rank<r>.csv).
  2. The main process logs the loss of every step (loss_rank<r>.csv).
  3. After each step the job reads a control file, POWER_RUN_DIR/mode:
       work  train
       hold  stay loaded on the GPU but do no work (the "loaded" state). With several
             processes, all of them hold after the same step, one step after the request.
             The file POWER_RUN_DIR/holding exists while the job holds.
       stop  end the training without saving a model
It also writes POWER_RUN_DIR/ready after the first step, so the driver knows that
the model is loaded and the work phase has started.

  python power/train_instrumented.py --config configs/power_lora.yaml
  accelerate launch --config_file configs/ddp4.yaml power/train_instrumented.py --config configs/power_lora.yaml
"""
import faulthandler
import os
import signal
import time

from datasets import load_dataset
from transformers import AutoModelForCausalLM, AutoTokenizer, TrainerCallback
from trl import ModelConfig, ScriptArguments, SFTConfig, SFTTrainer, TrlParser, get_peft_config

# "kill -USR1 <pid>" (or scancel -s USR1 <job>.<step>) prints where every thread is, into workload.log
faulthandler.register(signal.SIGUSR1, all_threads=True)

RUN_DIR = os.environ.get("POWER_RUN_DIR", "power_run")
RANK = int(os.environ.get("LOCAL_RANK", os.environ.get("SLURM_PROCID", "0")))


def read_mode():
    try:
        with open(os.path.join(RUN_DIR, "mode")) as f:
            return f.read().strip() or "work"
    except OSError:
        return "work"


class PowerTestCallback(TrainerCallback):
    def __init__(self):
        os.makedirs(RUN_DIR, exist_ok=True)
        self.steps = open(os.path.join(RUN_DIR, f"steps_rank{RANK}.csv"), "w", buffering=1)
        self.steps.write("step,t_wall,t_mono,event\n")
        self.loss = open(os.path.join(RUN_DIR, f"loss_rank{RANK}.csv"), "w", buffering=1)
        self.loss.write("step,loss\n")
        self.held_at = -1

    def _row(self, step, event):
        self.steps.write(f"{step},{time.time():.4f},{time.monotonic():.4f},{event}\n")

    def _hold_step(self, args, state):
        """Step at which every process enters the hold, or None.

        With several processes, each one reads the control file at a slightly different time.
        If one holds after step N and another starts step N+1, the second one spins while it
        waits for the first. So the main process picks the next step and writes it to
        the file hold_at. Every process holds after exactly that step.
        """
        path = os.path.join(RUN_DIR, "hold_at")
        try:
            with open(path) as f:
                at = int(f.read().strip())
        except (OSError, ValueError):
            at = None
        if at is not None and at <= self.held_at:
            at = None  # an old request, already served
        if at is None and state.is_world_process_zero and read_mode() == "hold":
            at = state.global_step + (1 if getattr(args, "world_size", 1) > 1 else 0)
            with open(path + ".tmp", "w") as f:
                f.write(f"{at}\n")
            os.replace(path + ".tmp", path)
        return at

    def on_step_end(self, args, state, control, **kwargs):
        self._row(state.global_step, "step")
        if state.global_step == 1 and state.is_world_process_zero:
            with open(os.path.join(RUN_DIR, "ready"), "w") as f:
                f.write(f"{time.time():.4f}\n")
        at = self._hold_step(args, state)
        if at is not None and state.global_step >= at:
            self.held_at = at
            self._row(state.global_step, "hold_start")
            flag = os.path.join(RUN_DIR, "holding")
            if state.is_world_process_zero:  # tells the driver that the loaded state has begun
                with open(flag, "w") as f:
                    f.write(f"{time.time():.4f}\n")
            while read_mode() == "hold":
                time.sleep(0.2)
            if state.is_world_process_zero and os.path.exists(flag):
                os.remove(flag)
            self._row(state.global_step, "hold_end")
        if read_mode() == "stop":
            control.should_training_stop = True

    def on_log(self, args, state, control, logs=None, **kwargs):
        if logs and "loss" in logs:
            # repr keeps every digit, so two runs can be compared for exact equality
            self.loss.write(f"{state.global_step},{logs['loss']!r}\n")


def describe_environment(training_args):
    import torch
    import torch.distributed as dist

    print(f"[power] rank {RANK}, run dir {RUN_DIR}")
    print(f"[power] torch {torch.__version__}, HIP/ROCm {getattr(torch.version, 'hip', None)}, CUDA {torch.version.cuda}")
    print(f"[power] GPUs visible to this process: {torch.cuda.device_count()}")
    for i in range(torch.cuda.device_count()):
        print(f"[power]   {i}: {torch.cuda.get_device_name(i)}")
    print(f"[power] NCCL-compatible backend available: {dist.is_nccl_available()}")
    print(f"[power] ddp_timeout of the trainer: {training_args.ddp_timeout} s")
    for var in ("HIP_VISIBLE_DEVICES", "ROCR_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES", "SLURM_JOB_ID", "SLURM_STEP_ID"):
        print(f"[power] {var}={os.environ.get(var)}")


def main(script_args, training_args, model_args):
    describe_environment(training_args)
    model = AutoModelForCausalLM.from_pretrained(
        model_args.model_name_or_path,
        dtype=model_args.dtype,
        use_cache=False if training_args.gradient_checkpointing else True,
        attn_implementation=model_args.attn_implementation,
    )
    tokenizer = AutoTokenizer.from_pretrained(model_args.model_name_or_path)
    if tokenizer.chat_template is None:
        # A base model has no chat template, but the dataset is a chat dataset. Take the tokenizer
        # of the instruction-tuned sibling. For Apertus 1.1 4B the vocabulary file is identical.
        other = os.environ.get("POWER_TOKENIZER", model_args.model_name_or_path + "-Instruct")
        print(f"[power] {model_args.model_name_or_path} has no chat template, using the tokenizer of {other}")
        tokenizer = AutoTokenizer.from_pretrained(other)
    tokenizer.pad_token = tokenizer.eos_token
    dataset = load_dataset(script_args.dataset_name, name=script_args.dataset_config)

    trainer = SFTTrainer(
        model=model,
        args=training_args,
        train_dataset=dataset[script_args.dataset_train_split],
        eval_dataset=None,
        processing_class=tokenizer,
        peft_config=get_peft_config(model_args),
        callbacks=[PowerTestCallback()],
    )
    trainer.train()
    print("[power] training ended, no model saved (power test)")


if __name__ == "__main__":
    parser = TrlParser((ScriptArguments, SFTConfig, ModelConfig))
    script_args, training_args, model_args, _ = parser.parse_args_and_config(return_remaining_strings=True)
    main(script_args, training_args, model_args)
