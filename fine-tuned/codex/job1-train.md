# Job 1: verify, trial-run, and launch QLoRA training

You are working in the NAJDA project (Windows, PowerShell). Working directory: the project root `najda-triage`.

## Hard rules
- Only create or change files inside `fine-tuned/`. Do NOT edit anything in `src/`, `config/`, `eval/`, `tests/`, `docs/` or the project root.
- Do not delete `fine-tuned/source/`, `fine-tuned/data/` or `fine-tuned/reports/`.
- Do not install packages into the global Python. The training environment is `fine-tuned\.venv` (torch 2.11+cu128, transformers 5.23, peft 0.22, bitsandbytes 0.50, already installed and working).
- Do not change the training data or `finetune.py`. If `train.py` needs a fix to run on this setup, make the smallest fix and explain it.
- Report numbers exactly as measured. If something fails, say so with the error text.

## Context (read first)
- `fine-tuned/README.md`: the plan and commands.
- `fine-tuned/train.py`: QLoRA training script (`check`, `train`, `merge`; has `--max-steps`, `--max-length`, `--accumulation`, `--epochs`).
- Data is already built in `fine-tuned/data/` (1,896 train examples, 1,776 fit 4,096 tokens; 48 validation).
- GPU: RTX 3060 Laptop, 6 GB. Ollama may be holding the GPU.

## Steps
1. Make sure the base weights `Qwen/Qwen3-4B` are fully downloaded (a previous download may have been interrupted; the HF cache has ~7.5 GB). Run with the venv Python: `from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen3-4B')`. It resumes and is quick if complete.
2. Free the GPU: `ollama stop qwen3:4b-q4_K_M` (ignore an error if it is not loaded). Check `nvidia-smi` shows little memory in use.
3. Trial run: `$env:PYTHONIOENCODING="utf-8"; fine-tuned\.venv\Scripts\python fine-tuned\train.py train --max-steps 3 --accumulation 1`.
   Record seconds per step and peak GPU memory (watch `nvidia-smi` or add nothing; the Trainer logs train_runtime).
   - If it runs out of GPU memory, retry with `--max-length 3072`, then `--max-length 2560`. Use the largest that works.
   - If it fails for another reason, fix the smallest thing in `train.py` and retry.
4. Estimate full training time: (examples that fit) x epochs / 1 example per step x seconds per step. With `--accumulation 8`, one optimizer step = 8 examples.
   Choose epochs so training takes at most about 8 hours: use `--epochs 2` if that fits, otherwise `--epochs 1`.
5. Delete the trial outputs `fine-tuned/out/checkpoints`, `fine-tuned/out/adapter` and `fine-tuned/out/train_log.json` so they are not confused with the real run.
6. Launch the full training as a DETACHED background process that survives after you exit, logging to `fine-tuned/out/train.log`, for example:
   `Start-Process -WindowStyle Hidden -FilePath fine-tuned\.venv\Scripts\python.exe -ArgumentList 'fine-tuned\train.py','train','--epochs','<N>','--max-length','<L>' -RedirectStandardOutput fine-tuned\out\train.log -RedirectStandardError fine-tuned\out\train.err.log -PassThru`
   Set `PYTHONIOENCODING=utf-8` for it. Save the process id to `fine-tuned/out/train.pid`.
7. Wait about 3 minutes, then confirm it is still running and the log shows training progress (not an error).

## Final message (keep it short)
- Download status, trial result (seconds per step, peak GPU memory, max-length used), any `train.py` changes (with reason), chosen epochs and estimated hours, the PID, and the last few log lines of the real run.
