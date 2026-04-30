#!/bin/sh
set -e

MODEL_ID="${MODEL_ID:-tencent/Hy-MT1.5-1.8B-2bit}"
HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-8000}"
MAX_MODEL_LEN="${MAX_MODEL_LEN:-4096}"
TENSOR_PARALLEL_SIZE="${TENSOR_PARALLEL_SIZE:-1}"
GPU_MEMORY_UTILIZATION="${GPU_MEMORY_UTILIZATION:-0.85}"

export VLLM_LOGGING_LEVEL="${VLLM_LOGGING_LEVEL:-INFO}"

# Device detection
DEVICE=""
if command -v nvidia-smi >/dev/null 2>&1; then
    VRAM_MIB=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>/dev/null | head -n1 | tr -d ' ')
    if [ -n "$VRAM_MIB" ] && [ "$VRAM_MIB" -gt 0 ] 2>/dev/null; then
        echo "[gpu-detect] GPU VRAM: ${VRAM_MIB} MiB"
        DEVICE="cuda"
    else
        echo "[gpu-detect] nvidia-smi found but no GPU detected"
        DEVICE="cpu"
    fi
else
    echo "[gpu-detect] nvidia-smi not found. Switching to CPU mode."
    DEVICE="cpu"
fi

# vLLM requires explicit target device on non-GPU platforms
export VLLM_TARGET_DEVICE="${DEVICE}"

ARGS=""
ARGS="$ARGS --model ${MODEL_ID}"
ARGS="$ARGS --host ${HOST}"
ARGS="$ARGS --port ${PORT}"
ARGS="$ARGS --max-model-len ${MAX_MODEL_LEN}"
ARGS="$ARGS --tensor-parallel-size ${TENSOR_PARALLEL_SIZE}"
ARGS="$ARGS --trust-remote-code"
ARGS="$ARGS --disable-log-requests"

if [ "$DEVICE" = "cpu" ]; then
    echo "[gpu-detect] CPU mode: setting --device cpu and --dtype float32"
    ARGS="$ARGS --device cpu"
    ARGS="$ARGS --dtype float32"
    # Disable KV cache compression on CPU
    ARGS="$ARGS --kv-cache-dtype auto"
    # Force single worker on CPU to avoid multiprocessing issues
    export VLLM_WORKER_MULTIPROC_METHOD="spawn"
else
    echo "[gpu-detect] GPU mode: setting --device cuda"
    ARGS="$ARGS --device cuda"
    ARGS="$ARGS --gpu-memory-utilization ${GPU_MEMORY_UTILIZATION}"
    # dtype defaults to bfloat16 on GPU if supported
fi

if [ -n "$EXTRA_ARGS" ]; then
    ARGS="$ARGS $EXTRA_ARGS"
fi

echo "[entrypoint] Starting vLLM server with args: ${ARGS}"
exec python3 -m vllm.entrypoints.openai.api_server ${ARGS}
