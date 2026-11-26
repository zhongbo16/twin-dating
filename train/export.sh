#!/bin/bash
# Fuse the LoRA adapter into the base weights, then import into Ollama as "llama3.2-twin" (4-bit).
# MLX's own GGUF export writes a SentencePiece tokenizer, which is wrong for Llama 3, so Ollama does the conversion.
set -euo pipefail
cd "$(dirname "$0")/.."
NAME=${1:-llama3.2-twin}
ADAPTERS=${ADAPTERS:-train/out/adapters}
rm -rf train/out/fused
./.venv/bin/mlx_lm.fuse --model mlx-community/Llama-3.2-3B-Instruct --adapter-path "$ADAPTERS" --save-path train/out/fused
{
  echo "FROM ./fused"
  ./tools/ollama/ollama show llama3.2:3b --modelfile | sed -n '/^TEMPLATE/,$p' | sed '/^LICENSE/,$d'
} > train/out/Modelfile
./tools/ollama/ollama create "$NAME" --quantize int4 -f train/out/Modelfile
./tools/ollama/ollama list | grep -E "^$NAME|^llama3.2"
