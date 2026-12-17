#!/usr/bin/env python3
"""Which part of a training step is slow or hangs on this GPU? Times each ingredient on its own.

  srun -p amd -w node002 --gres=gpu:1 --cpus-per-task=24 --time=00:20:00 \
      python power/tests/gpu_check.py [--model swiss-ai/Apertus-v1.1-4B] [--limit 120]

Each test prints its time. A test that takes longer than --limit seconds prints where it
stands (Python stack) and ends the program, so the last line names the culprit.
"""
import argparse
import faulthandler
import sys
import time

import torch
import torch.nn.functional as F
from torch.utils.checkpoint import checkpoint

p = argparse.ArgumentParser()
p.add_argument("--model", default="")
p.add_argument("--limit", type=float, default=120)
p.add_argument("--attn", default="sdpa")
p.add_argument("--lengths", default="256,1024,4096")
p.add_argument("--only-model", action="store_true")
a = p.parse_args()
dev = "cuda"
print(f"torch {torch.__version__}, hip {torch.version.hip}, device {torch.cuda.get_device_name(0)}", flush=True)


def timed(name, fn, repeat=2):
    for i in range(repeat):
        faulthandler.dump_traceback_later(a.limit, exit=True)
        t = time.monotonic()
        fn()
        torch.cuda.synchronize()
        faulthandler.cancel_dump_traceback_later()
        print(f"{time.monotonic() - t:8.2f} s  {name} (run {i + 1})", flush=True)


if not a.only_model:
    x = torch.randn(4096, 4096, device=dev)
    timed("matmul float32 4096x4096", lambda: x @ x)
    xb = x.to(torch.bfloat16)
    timed("matmul bfloat16 4096x4096", lambda: xb @ xb)
    lin = torch.nn.Linear(4096, 4096, device=dev, dtype=torch.bfloat16)
    timed("linear + backward bfloat16", lambda: lin(xb).float().sum().backward())
    for L in (256, 1000, 1024, 4096):
        q = torch.randn(4, 16, L, 128, device=dev, dtype=torch.bfloat16, requires_grad=True)
        timed(f"attention (sdpa, causal) forward, length {L}", lambda: F.scaled_dot_product_attention(q, q, q, is_causal=True))
        timed(f"attention (sdpa, causal) + backward, length {L}",
              lambda: F.scaled_dot_product_attention(q, q, q, is_causal=True).float().sum().backward())
        timed(f"attention under checkpoint + backward, length {L}",
              lambda: checkpoint(lambda t: F.scaled_dot_product_attention(t, t, t, is_causal=True), q, use_reentrant=False).float().sum().backward())

if a.model:
    from transformers import AutoModelForCausalLM

    for ckpt in (False, True):
        t = time.monotonic()
        model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16, attn_implementation=a.attn).to(dev)
        print(f"{time.monotonic() - t:8.2f} s  model load, attention {a.attn}", flush=True)
        if ckpt:
            model.gradient_checkpointing_enable()
        model.train()
        for L in [int(v) for v in a.lengths.split(",")]:
            ids = torch.randint(10, 1000, (4, L), device=dev)

            def step():
                model.zero_grad()
                model(input_ids=ids, labels=ids).loss.backward()

            def fwd():
                with torch.no_grad():
                    model(input_ids=ids)

            timed(f"model forward only, batch 4 x {L}, checkpointing {ckpt}", fwd)
            timed(f"model forward + backward, batch 4 x {L}, checkpointing {ckpt}", step)
        del model
        torch.cuda.empty_cache()
print("gpu_check finished", flush=True)
sys.exit(0)
