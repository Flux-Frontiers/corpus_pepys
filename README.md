<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Flux-Frontiers/corpus_pepys/main/assets/corpuspepys_banner.png">
    <img src="https://raw.githubusercontent.com/Flux-Frontiers/corpus_pepys/main/assets/corpuspepys_banner_paper.png" alt="corpus_pepys" width="720"/>
  </picture>
</p>

[![CI](https://github.com/Flux-Frontiers/corpus_pepys/actions/workflows/ci.yml/badge.svg)](https://github.com/Flux-Frontiers/corpus_pepys/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13-blue.svg)](https://www.python.org/)
[![License: Elastic-2.0](https://img.shields.io/badge/License-Elastic%202.0-blue.svg)](https://www.elastic.co/licensing/elastic-license)
[![Texts](https://img.shields.io/badge/texts-Public%20Domain-green.svg)](https://www.gutenberg.org/)
[![Version](https://img.shields.io/badge/version-0.10.0-blue.svg)](https://github.com/Flux-Frontiers/corpus_pepys/releases)
[![Entries](https://img.shields.io/badge/entries-3%2C411-orange.svg)](#the-corpus)
[![Nodes](https://img.shields.io/badge/nodes-53.4K-green.svg)](#the-corpus)
[![Edges](https://img.shields.io/badge/edges-313K-green.svg)](#the-corpus)
[![Docker](https://img.shields.io/docker/v/egsuchanek/corpus-pepys?label=Docker%20Hub&color=2496ED)](https://hub.docker.com/r/egsuchanek/corpus-pepys)
[![Poetry](https://img.shields.io/endpoint?url=https://python-poetry.org/badge/v0.json)](https://python-poetry.org/)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.20531928.svg)](https://doi.org/10.5281/zenodo.20531928)

# corpus_pepys

**The Diary of Samuel Pepys — Interactive Semantic Knowledge Graph**

*Eric G. Suchanek, PhD · Flux-Frontiers, Liberty TWP, OH*

<p align="center">
  <img src="assets/pepys_writing.jpg" alt="Samuel Pepys writing by candlelight, the Great Fire of London visible through the window" width="720"/>
</p>

---

## Who was Samuel Pepys?

Samuel Pepys (1633–1703) was a London administrator who rose from tailor's son to
Chief Secretary of the Admiralty, reforming the Royal Navy along the way. But he is
remembered for something he never meant to publish: a private diary kept in
shorthand cipher from 1660 to 1669, decoded only in the 19th century.

For nine years Pepys wrote down everything — affairs of state and affairs of the
heart, the price of a periwig and the terror of plague carts, quarrels with his
wife, nights at the theatre, the taste of his first cup of tea. He recorded the
Restoration of Charles II, fled the Great Plague of 1665, and watched the Great Fire
of 1666 consume his city from a boat on the Thames, burying his wine and his
parmesan cheese in the garden as the flames drew near.

His unflinching candour — vain, curious, ambitious, and entirely human — makes him
one of the greatest diarists in the English language, and his diary the single most
vivid first-hand window into Restoration London.

---

This repository turns that diary into a **standalone, queryable knowledge graph**,
built with [DiaryKG](https://github.com/Flux-Frontiers/diary_kg) and served via the
[KGRAG](https://github.com/Flux-Frontiers/kgrag) federated query layer.

Query nine years of 17th-century London — the Great Plague, the Great Fire, the
Restoration court — with natural language, locally, in under a second.
No index to build. No model to download. Just pull and go.

---

## Quick start

`make` drives everything — clone the repo, then run these from its root.
(Requires Docker; add `RUNTIME=apple` to any target to use Apple's native
`container` CLI instead. See `make help` for the full target list.)

### 1. Pull the image

```bash
git clone https://github.com/Flux-Frontiers/corpus_pepys.git
cd corpus_pepys
make pull
```

The diary index and embedding model are baked into the published image —
`make pull` fetches it from Docker Hub, no local build or model download needed.
(A plain `docker pull` + `docker run` won't work on its own: the worker needs
the `--rp_serve_api` flags that `make`/`docker compose` supply.)

### 2. Start it up

```bash
make up
```

This starts the KGRAG worker on `http://localhost:8000` and the **Pepys chat
app** on `http://localhost:8501` in the background. Open the chat app in your
browser and ask questions in plain English — no command line required.

Runs anywhere Docker does — Linux, macOS, Windows. No Apple hardware required.

When you're done:

```bash
make down
```

Just the worker, without the chat UI: `make run` (stop it the same way, with
`make down`). Follow its logs with `make logs`.

Or bring up worker and chat together:

```bash
make up
```

### 3. Generated answers (optional)

Search needs no LLM. For a narrative answer instead of ranked passages, install
[Ollama](https://ollama.com) — cross-platform, no API key:

```bash
ollama pull qwen3:4b
cp docker/.env.example docker/.env      # then set VLLM_ENDPOINT_URL / VLLM_MODEL
```

On Apple Silicon, [oMLX](https://omlx.ai) is the faster option (`make serve-llm`).
Either way, see the [API Reference](docs/API.md#llm-synthesis) for the settings.

→ **[Read the User Guide](docs/USER_GUIDE.md)** for a full walkthrough.

<p align="center">
  <em>Prefer to script it? The service also speaks HTTP — see the
  <a href="docs/API.md">API Reference</a>.</em>
</p>

---

## What's in this repo

| Path | Contents |
|---|---|
| `data/pepys_clean.txt` | 3,411 parsed diary entries, one per day (1660-01-01 → 1669-05-31) |
| `data/pepys_enriched_full.txt` | 9,291 semantically enriched, topic-classified chunks |
| `config/` | Topic classification YAML — 30+ Pepys-specific categories |
| `docker/` | Dockerfile, handler, docker-compose, and Streamlit chat UI |
| `docs/` | User guide, API reference, and build instructions |
| `scripts/` | Source processing scripts (parse, classify, analyse) plus `check_pins.py` |
| `tests/` | Unit tests for the handler, chat UI, and image generation |

---

## The corpus

Samuel Pepys kept a diary from January 1660 to May 1669 — nearly a decade of daily
entries covering the most dramatic years of Restoration England: the return of Charles II,
the Great Plague of 1665, the Great Fire of London of 1666, and the day-to-day machinery
of the Royal Navy.

| Metric | Value |
|---|---|
| Total entries | 3,411 |
| Enriched chunks | 9,291 |
| Time span | 1660-01-01 → 1669-05-31 |
| KG nodes | 53,388 |
| KG edges | 313,060 |

---

## Documentation

- **[User Guide](docs/USER_GUIDE.md)** — how to explore the diary with the chat app.
- **[Running with Docker](docs/DOCKER.md)** — the default runtime, on any platform:
  quick start, building, generated answers, and troubleshooting.
- **[Apple `container` runtime](docs/APPLE_CONTAINERS.md)** — the Apple-Silicon
  alternative to Docker Desktop (`RUNTIME=apple`).
- **[API Reference](docs/API.md)** — HTTP endpoint, parameters, and LLM synthesis
  for scripting and integration.
- **[Building from Source](docs/BUILDING.md)** — rebuilding the index, Docker
  image, or enriched corpus from scratch.
- **[DiaryKG](https://github.com/Flux-Frontiers/diary_kg)** — the underlying knowledge
  graph engine: architecture, NLP pipeline, and retrieval benchmarks.

---

## Citation

If you use this corpus or dataset in your research, use GitHub's **Cite this
repository** button or [`CITATION.cff`](CITATION.cff):

```bibtex
@software{suchanek_corpus_pepys_2026,
  author    = {Suchanek, Eric G.},
  title     = {corpus\_pepys: The Diary of Samuel Pepys —
               Interactive Semantic Knowledge Graph},
  year      = {2026},
  publisher = {Zenodo},
  version   = {v0.10.0},
  doi       = {10.5281/zenodo.20531928},
  url       = {https://doi.org/10.5281/zenodo.20531928}
}
```

---

## License

The diary text is in the public domain (Project Gutenberg).
All code and documentation in this repository is licensed under the
[Elastic License 2.0](https://www.elastic.co/licensing/elastic-license).

© 2026 Eric G. Suchanek, PhD — Flux-Frontiers
