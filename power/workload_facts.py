#!/usr/bin/env python3
"""Facts about the two fine-tuning jobs, for the description of the workloads: number of parameters,
trainable parameters with and without LoRA, size of the dataset in examples and tokens, defaults of the trainer.

  srun -p amd -w node002 --cpus-per-task=24 --mem=64G --time=00:20:00 bash -c \
      ". apertus/bin/activate; HF_HOME=$PWD/hf_cache HF_HUB_OFFLINE=1 python power/workload_facts.py"

Runs on the processor cores, no GPU needed. Prints markdown.
"""
import statistics as st

import torch
from datasets import load_dataset
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import SFTConfig

MODEL, TOK, DATA = "swiss-ai/Apertus-v1.1-4B", "swiss-ai/Apertus-v1.1-4B-Instruct", "HuggingFaceH4/Multilingual-Thinking"

model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.bfloat16)
total = sum(p.numel() for p in model.parameters())
cfg = model.config
print(f"- model: {MODEL}, {total:,} parameters, {cfg.num_hidden_layers} layers, hidden size {cfg.hidden_size}, "
      f"{cfg.num_attention_heads} attention heads, vocabulary {cfg.vocab_size:,}")
linear = sum(1 for m in model.modules() if isinstance(m, torch.nn.Linear))
print(f"- linear layers in the model: {linear}")
peft = get_peft_model(model, LoraConfig(r=8, lora_alpha=16, lora_dropout=0.0, target_modules="all-linear", task_type="CAUSAL_LM"))
train = sum(p.numel() for p in peft.parameters() if p.requires_grad)
print(f"- LoRA (r=8, alpha=16, all linear layers): {train:,} trainable parameters, {100 * train / total:.3f}% of the model")
print(f"- full-parameter training: {total:,} trainable parameters, 100%")

tok = AutoTokenizer.from_pretrained(TOK)
ds = load_dataset(DATA, split="train")
print(f"- dataset: {DATA}, split train, {len(ds):,} examples, columns {ds.column_names}")
col = "messages" if "messages" in ds.column_names else ds.column_names[0]
def count(messages):
    out = tok.apply_chat_template(messages, tokenize=True)
    return len(out["input_ids"] if hasattr(out, "keys") else out)


n = [count(ex[col]) for ex in ds]
cut = [min(x, 4096) for x in n]
print(f"- tokens per example with the chat template: mean {st.mean(n):.0f}, median {st.median(n):.0f}, lowest {min(n)}, highest {max(n)}")
print(f"- examples longer than 4,096 tokens (cut): {sum(1 for x in n if x > 4096)}")
print(f"- tokens in one pass over the data after the cut: {sum(cut):,}")
a = SFTConfig(output_dir="/tmp/x")
print(f"- trainer defaults: optimizer {a.optim}, weight decay {a.weight_decay}, betas ({a.adam_beta1}, {a.adam_beta2}), "
      f"gradient clipping {a.max_grad_norm}, epochs {a.num_train_epochs}, ddp_timeout {a.ddp_timeout} s, "
      f"padding_free {getattr(a, 'padding_free', None)}, packing {getattr(a, 'packing', None)}")
