# FVCB-CellGemma agent environment (Harbor environment/Dockerfile)
# No training/golden data is baked into the image. The CellGemma base assets are mounted
# read-only at /opt/cellgemma by the harness at run time (or the agent may fetch them).
FROM nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-pip python3-venv git curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m pip install --upgrade pip && \
    python3 -m pip install --no-cache-dir torch --extra-index-url https://download.pytorch.org/whl/cu124 && \
    python3 -m pip install --no-cache-dir transformers peft bitsandbytes accelerate \
      scanpy anndata numpy pandas scipy scikit-learn requests

WORKDIR /app
