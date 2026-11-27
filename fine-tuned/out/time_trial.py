"""Run train.py with synchronized per-step timing; training behavior is unchanged."""
import json
import runpy
import sys
import time
from pathlib import Path

import torch
from transformers import Trainer, TrainerCallback


class StepTimer(TrainerCallback):
    def on_step_begin(self, args, state, control, **kwargs):
        torch.cuda.synchronize()
        self.started = time.perf_counter()

    def on_step_end(self, args, state, control, **kwargs):
        torch.cuda.synchronize()
        print("STEP_TIMING " + json.dumps({"step": state.global_step,
              "seconds": time.perf_counter() - self.started}), flush=True)


original_init = Trainer.__init__


def timed_init(self, *args, **kwargs):
    original_init(self, *args, **kwargs)
    self.add_callback(StepTimer())


Trainer.__init__ = timed_init
script = Path(__file__).resolve().parents[1] / "train.py"
sys.argv[0] = str(script)
runpy.run_path(str(script), run_name="__main__")
