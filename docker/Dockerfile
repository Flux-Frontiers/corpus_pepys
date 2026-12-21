# corpus_pepys — standalone KGRAG image for the Samuel Pepys DiaryKG
#
# Self-contained build from python:3.12-slim (no kgrag-worker base — everything
# the worker imports comes from PyPI pins + this checkout):
#   - the pre-built Pepys .diarykg/ index baked in at /workspace/pepys/
#   - a Pepys-specific handler that registers the diary corpus
#
# Build workflow:
#   1. make build-index     — run diarykg build to produce .diarykg/ locally
#   2. make build-image     — docker build (COPYs .diarykg/ into image)
#   3. make run             — docker compose up
#
# The pre-built .diarykg/ must exist at the repo root before building.
#
# Why not FROM egsuchanek/kgrag-worker:latest any more:
#   That base is shared across the fleet and corpus-agnostic. It bulk-installs
#   wheels/*.whl, so this image inherited gutenberg-kg/metabo-kg/kg-snapshot it
#   never used, plus an unpinned kg-rag that shipped at 0.7.0 — pre-dating
#   KGEntry.vectors_path and crashing the worker at registry bootstrap. It also
#   pulled LanceDB, which nothing here reads: this corpus is entirely
#   sqlite-vec (handler.py opens vectors.sqlite via kg_utils.SqliteVecBackend).

FROM python:3.12-slim

WORKDIR /app

# System libs needed by the sentence-transformers / pyarrow wheels.
# libgomp1: OpenMP runtime for torch. libglib2.0-0: pulled in by the pyarrow
# side of the doc-kg stack.
# upgrade: Debian security fixes land before python:3.12-slim is rebuilt.
RUN apt-get update && \
    apt-get upgrade -y && \
    apt-get install -y --no-install-recommends \
        libgomp1 \
        libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# CPU-only torch, installed BEFORE the KG stack that pulls it transitively.
#
# torch's default PyPI wheel for linux/aarch64 is a CUDA build. Nothing here
# asks for it; it arrives silently through sentence-transformers. Under the
# old base that cost 2.9 GB of nvidia-* plus 660 MB of triton in a container
# reporting torch.cuda.is_available() == False.
#
# Its own RUN on purpose: --index-url REPLACES PyPI for the whole command, and
# the PyTorch CPU index does not host doc-kg/diary-kg. Installing torch
# first means the resolver below finds the requirement already satisfied and
# leaves the CPU build in place. Keep this layer above the KG install so a pin
# bump doesn't re-download torch.
#
# --no-deps because the PyTorch index serves old copies of torch's dependencies
# (setuptools, filelock) with known vulnerabilities. The KG install below pulls
# them from PyPI instead.
RUN pip install --no-cache-dir --upgrade pip
RUN pip install --no-cache-dir --no-deps --index-url https://download.pytorch.org/whl/cpu torch

# runpod: serverless worker harness — handler.py imports it at module level and
#         docker-compose runs `handler.py --rp_serve_api`. Previously inherited
#         from the base image and never declared here.
# kgmodule-utils: [semantic] is the query embedder; [sqlite-vec] supplies the
#         sqlite_vec module the served vectors.sqlite store needs; [synthesis]
#         backs kg_utils.synthesis.
# doc-kg / diary-kg: DiaryKG index + query API (pull the heavy
#         torch/sentence-transformers stack transitively).
# imagewright: the handler's image synthesizer (op: imagine).
# pillow: chat.py lazily imports PIL to save generated images.
# streamlit + httpx: chat UI. watchdog: native-event file watching.
#
# streamlit is version-bounded for the same reason it is in pyproject.toml:
# chat.py calls st.image(..., use_container_width=True), which only exists from
# 1.41, and streamlit ships breaking majors. Left unbounded, this layer floated
# to whatever was newest at build time — so the image could disagree with the
# floor the repo declares, in either direction.
#
# KEEP THESE >= THE FLOORS IN pyproject.toml [project.optional-dependencies].
# They also move as a SET — diary-kg 0.96.0 requires doc-kg>=0.20.0 and
# kgmodule-utils>=0.9.0, and these are `==` pins, so a stale one is a hard
# resolution failure at build time rather than a silent upgrade at runtime.
ARG KGMODULE_UTILS_VERSION=0.37.0
ARG DOC_KG_VERSION=0.31.1
ARG DIARY_KG_VERSION=0.106.1
RUN pip install --no-cache-dir \
    "runpod>=1.7.0" \
    "kgmodule-utils[semantic,synthesis,sqlite-vec]==${KGMODULE_UTILS_VERSION}" \
    "doc-kg==${DOC_KG_VERSION}" \
    "diary-kg==${DIARY_KG_VERSION}" \
    "streamlit>=1.59,<2" \
    "httpx>=0.27.0" \
    "imagewright>=0.2.0" \
    "watchdog>=6.0.0" \
    "openai>=1.95.0" \
    "pillow>=11.0.0"

# Pre-download the embedding model during build so the container never needs
# to reach HuggingFace at runtime (network may be unavailable or restricted).
ARG EMBED_MODEL=BAAI/bge-small-en-v1.5
RUN python - <<'EOF'
import os
from sentence_transformers import SentenceTransformer
model = os.environ.get("EMBED_MODEL", "BAAI/bge-small-en-v1.5")
print(f"Pre-downloading {model} ...")
SentenceTransformer(model)
print("Done.")
EOF

# Force offline mode — no HF network calls at runtime.
ENV HF_HUB_OFFLINE=1
ENV TRANSFORMERS_OFFLINE=1

# Bake the Pepys DiaryKG index into the image.
# .diarykg/ is generated by 'make build-index' and gitignored.
COPY .diarykg/ /workspace/pepys/.diarykg/

# Pepys-specific handler (replaces the upstream gutenberg/metabo handler)
#
# image_gen.py is deliberately NOT copied. It is the LOCAL mflux/MLX generation
# path, imported only by docker/image_server.py, which runs on the host in the
# isolated .venv-image (`make image-server`) because mflux needs native Apple
# MLX, not a Linux VM. Nothing in this image imports it, and mflux is not
# installed here — so the module could only ever ImportError. In-container image
# generation goes out over HTTP to IMAGE_ENDPOINT via kg_utils.synthesis.
COPY docker/handler.py   /app/handler.py
COPY docker/diary_plan.py /app/diary_plan.py
COPY docker/chat.py      /app/chat.py

ENV PEPYS_KG_ROOT=/workspace/pepys
ENV EMBED_MODEL=BAAI/bge-small-en-v1.5
# In-container marker for runtimes that don't create /.dockerenv (Apple's
# `container` CLI) — read by chat.py to pick host.docker.internal over
# localhost. Same mechanism as gutenberg_kg's GUTENKG_IN_CONTAINER.
ENV PEPYS_IN_CONTAINER=1

CMD ["python", "-u", "handler.py"]
