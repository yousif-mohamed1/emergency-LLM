"""QLoRA fine-tuning of Qwen3-4B on fine-tuned/data, then merge for GGUF export.

  python fine-tuned/train.py check                 # token lengths only (tokenizer download, no GPU)
  python fine-tuned/train.py train                 # writes fine-tuned/out/adapter
  python fine-tuned/train.py merge                 # writes fine-tuned/out/merged (CPU, ~9 GB RAM)
"""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "Qwen/Qwen3-4B"  # The full-precision weights behind Ollama's qwen3:4b.
END = "<|im_end|>\n"     # Qwen3 end-of-turn; the model must learn to stop after the JSON.


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def encode(tokenizer, row, max_length):
    """Prompt tokens are masked (-100) so the loss covers only the assistant JSON."""
    # Same rendering Ollama uses for qwen3 with think=false: an empty <think></think> block.
    prompt = tokenizer.apply_chat_template(row["messages"][:2], tokenize=False, add_generation_prompt=True,
                                           enable_thinking=False)
    prompt_ids = tokenizer(prompt, add_special_tokens=False)["input_ids"]
    answer_ids = tokenizer(row["messages"][2]["content"] + END, add_special_tokens=False)["input_ids"]
    if len(prompt_ids) + len(answer_ids) > max_length:
        return None
    return {"input_ids": prompt_ids + answer_ids, "labels": [-100] * len(prompt_ids) + answer_ids}


def load_split(tokenizer, name, max_length):
    rows = read_jsonl(HERE / "data" / f"{name}.jsonl")
    encoded = [encode(tokenizer, row, max_length) for row in rows]
    kept = [item for item in encoded if item is not None]
    lengths = sorted(len(item["input_ids"]) for item in kept)
    print(f"{name}: {len(kept)}/{len(rows)} examples fit {max_length} tokens"
          + (f"; median {lengths[len(lengths) // 2]}, max {lengths[-1]}" if lengths else ""), flush=True)
    return kept


def collate(batch):
    """Batch size 1 only. Scores just the answer: full-prompt logits over the 152k vocabulary
    (upcast to fp32 by the loss) were ~1.7 GB per example and ran a 16 GB T4 out of memory."""
    import torch
    assert len(batch) == 1, "collate expects per_device batch size 1"
    item = batch[0]
    # The last prompt token's logit predicts the first answer token, so keep answer length + 1.
    keep = sum(label != -100 for label in item["labels"]) + 1
    # No attention_mask: one unpadded sequence, so SDPA can use its causal fast path.
    return {"input_ids": torch.tensor([item["input_ids"]]), "labels": torch.tensor([item["labels"][-keep:]]),
            "logits_to_keep": keep}


def train(args):
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import (AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, EarlyStoppingCallback,
                              Trainer, TrainingArguments)

    tokenizer = AutoTokenizer.from_pretrained(BASE)
    train_set = load_split(tokenizer, "train", args.max_length)
    validation = load_split(tokenizer, "validation", args.max_length)
    if not train_set:
        raise SystemExit("No training examples fit; run finetune.py build or raise --max-length")
    bf16 = torch.cuda.is_bf16_supported()  # Colab's free T4 has no bf16; fall back to fp16 there.
    dtype = torch.bfloat16 if bf16 else torch.float16
    # Without flash attention (Windows torch builds, pre-Ampere GPUs), SDPA's GQA path falls back to a math kernel
    # that stores all seq^2 scores (6 GB peak, 41-56 s per 2.6k-token forward on the 3060 Laptop).
    # Repeating K/V instead keeps the memory-efficient kernel (4.3 GB, 6.5 s).
    from transformers.integrations import sdpa_attention
    sdpa_attention.use_gqa_in_sdpa = lambda *args, **kwargs: False
    model = AutoModelForCausalLM.from_pretrained(
        BASE, device_map={"": 0}, dtype=dtype,
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                               bnb_4bit_compute_dtype=dtype, bnb_4bit_use_double_quant=True))
    model.config.use_cache = False
    # Not prepare_model_for_kbit_training: it upcasts the tied 152k x 2560 embedding/lm_head to fp32 (+0.7 GB, slower).
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(
        r=args.rank, lora_alpha=args.rank * 2, lora_dropout=0.05, task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    model.print_trainable_parameters()
    evaluate = bool(validation)
    trainer = Trainer(
        model=model, train_dataset=train_set, eval_dataset=validation or None,
        data_collator=collate,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=3)] if evaluate else [],
        args=TrainingArguments(
            output_dir=str(HERE / "out/checkpoints"), per_device_train_batch_size=1, per_device_eval_batch_size=1,
            gradient_accumulation_steps=args.accumulation, learning_rate=args.learning_rate,
            num_train_epochs=args.epochs, lr_scheduler_type="cosine", warmup_steps=0.05, logging_steps=5,
            # Frequent step checkpoints let a dropped cloud session resume with --resume.
            eval_strategy="steps" if evaluate else "no", eval_steps=args.save_steps,
            save_strategy="steps", save_steps=args.save_steps, save_total_limit=2,
            load_best_model_at_end=evaluate, metric_for_best_model="eval_loss", greater_is_better=False,
            bf16=bf16, fp16=not bf16, optim="paged_adamw_8bit", gradient_checkpointing=True,
            gradient_checkpointing_kwargs={"use_reentrant": False}, report_to="none",
            remove_unused_columns=False, seed=42, max_steps=args.max_steps))
    checkpoints = HERE / "out/checkpoints"
    trainer.train(resume_from_checkpoint=args.resume and any(checkpoints.glob("checkpoint-*")))
    trainer.save_model(str(HERE / "out/adapter"))
    tokenizer.save_pretrained(str(HERE / "out/adapter"))
    (HERE / "out/train_log.json").write_text(json.dumps(trainer.state.log_history, indent=2), encoding="utf-8")
    print("Adapter saved to fine-tuned/out/adapter. Compare train vs eval loss in out/train_log.json.")


def merge(_args):
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.bfloat16, device_map={"": "cpu"})
    model = PeftModel.from_pretrained(model, str(HERE / "out/adapter")).merge_and_unload()
    model.save_pretrained(str(HERE / "out/merged"), safe_serialization=True)
    AutoTokenizer.from_pretrained(str(HERE / "out/adapter")).save_pretrained(str(HERE / "out/merged"))
    print("Merged model saved to fine-tuned/out/merged; convert it with llama.cpp (see README).")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("check", "train", "merge"))
    # 6 GB laptop GPU defaults; raise max-length/rank on a bigger GPU.
    parser.add_argument("--max-length", type=int, default=4096)
    parser.add_argument("--rank", type=int, default=16)
    parser.add_argument("--epochs", type=float, default=2)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--accumulation", type=int, default=8)
    parser.add_argument("--max-steps", type=int, default=-1, help="Stop early; use a few steps to measure speed/memory")
    parser.add_argument("--save-steps", type=int, default=50, help="Checkpoint + validation every N optimizer steps")
    parser.add_argument("--resume", action="store_true", help="Continue from the newest checkpoint in out/checkpoints")
    args = parser.parse_args()
    if args.command == "check":
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(BASE)
        load_split(tokenizer, "train", args.max_length)
        load_split(tokenizer, "validation", args.max_length)
    else:
        {"train": train, "merge": merge}[args.command](args)


if __name__ == "__main__":
    main()
