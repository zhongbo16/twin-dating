#!/bin/bash
# LoRA fine-tune with MLX over train/data/train.jsonl.
# Small, high-quality sets (a few hundred samples) need more passes: EPOCHS defaults to 3.
set -euo pipefail
cd "$(dirname "$0")/.."
EPOCHS=${EPOCHS:-3}
LR=${LR:-1.0e-4}
SAVE_EVERY=${SAVE_EVERY:-25}          # same as the eval interval, so the lowest-validation step is always on disk
N=$(wc -l < train/data/train.jsonl | tr -d ' ')
ITERS=$(( (N * EPOCHS + 3) / 4 ))     # batch size 4
echo "Training samples: $N -> $ITERS iterations ($EPOCHS epochs, lr $LR, save every $SAVE_EVERY)"
mkdir -p train/out
sed -E "s/^iters: .*/iters: $ITERS/; s/^learning_rate: .*/learning_rate: $LR/; s/arguments: \[[0-9.e-]+, [0-9]+, /arguments: [$LR, $ITERS, /; s/^steps_per_eval: .*/steps_per_eval: 25/; s/^save_every: .*/save_every: $SAVE_EVERY/; s/^val_batches: .*/val_batches: -1/" \
  train/lora_config.yaml > train/out/lora_config.run.yaml
./.venv/bin/mlx_lm.lora -c train/out/lora_config.run.yaml 2>&1 | tee train/out/train.log
