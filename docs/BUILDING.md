# Building from Source

This document covers rebuilding the corpus index, Docker image, and NLP enrichment
pipeline from scratch. You do not need any of this to run the service — see the
main [README](../README.md) for the Docker Hub fast path.

---

## Prerequisites

- Python 3.12+
- [Poetry](https://python-poetry.org/)
- Docker
- `diary-kg` installed (global or via uv):
  ```bash
  pip install diary-kg
  # or
  uv tool install diary-kg
  ```

---

## Phase 1 — Build the DiaryKG index

```bash
make build-index
```

Runs `diarykg build` over `data/pepys_enriched_full.txt` and writes the
SQLite + sqlite-vec index (`graph.sqlite` + `vectors.sqlite`) to `.diarykg/` (~2 min on a Mac Mini).

To rebuild from the raw parsed text instead:

```bash
make build-index CORPUS_SOURCE=data/pepys_clean.txt
```

To reindex without re-ingesting (faster — skips the ingest pass, rebuilds
SQLite + vectors.sqlite from the existing `.diarykg/corpus/` files):

```bash
make reindex
```

---

## Phase 2 — Build the container image

```bash
make build
```

Bakes the `.diarykg/` index into a self-contained image. The container needs
no volumes at runtime — the index is embedded at build time.

`make build` first runs `make check-pins`, which verifies the KG package
versions in `poetry.lock` and `docker/Dockerfile` agree. They must: the index is
written by the toolchain in Phase 1 and read by the container, and a mismatch
fails *silently*, as empty query results rather than an error.

Uses Docker by default. Add `RUNTIME=apple` for Apple's native `container` CLI
(see [APPLE_CONTAINERS.md](APPLE_CONTAINERS.md)). On a machine with both
installed, the two keep separate image stores, so an image built by one is
invisible to the other:

```bash
make build-all      # builds under every runtime present; skips the absent ones
```

`make build-image` remains as an alias for `make build`.

---

## Phase 3 — Rebuild the enriched corpus from scratch

`data/pepys_clean.txt` holds the entries that
[gutenberg_kg](https://github.com/Flux-Frontiers/gutenberg_kg) parses and audits
against the calendar. To refresh it from a sibling checkout:

```bash
python scripts/import_audited_entries.py ../gutenberg_kg
```

The enriched corpus (`data/pepys_enriched_full.txt`) is included in the repo
and does not need to be regenerated for normal use. To run the full 5-phase
NLP pipeline from the raw parsed source:

```bash
make build-corpus
```

Requires the NLP extras:

```bash
pip install diary-kg
python -m spacy download en_core_web_sm
```

Runtime: ~4 min on a Mac Mini (4 workers).

---

## Pipeline overview

```
data/pepys_clean.txt       (3,411 timestamped entries)
        │
        ▼  make build-corpus
  DiaryTransformer          5-phase NLP pipeline
   Phase 1: spaCy feature extraction + k-means diversity selection
   Phase 2: sentence-transformers chunking (sentence_group strategy)
   Phase 3: TF-IDF k-means topic discovery (unsupervised)
   Phase 4: TopicClassifier refinement (YAML rules, hybrid scoring)
   Phase 5: EntryChunk creation + structured output
        │
        ▼
data/pepys_enriched_full.txt   (9,291 enriched chunks)
        │
        ▼  make build-index
  diarykg build             SQLite graph + sqlite-vec vector index
        │
        ▼
.diarykg/                  Knowledge graph index
        │
        ▼  make build
  Docker image              KGRAG handler + baked-in index
        │
        ▼  docker push
  egsuchanek/corpus-pepys:latest   on Docker Hub
```

## Publishing the image

**The security scan is part of every publish.** Dependabot reads the lock
file, not the image, so it cannot see the Debian packages or anything `pip`
resolves during the build.

1. Build the image without the cache, and scan it:

   ```bash
   make rebuild
   make scan-image
   ```

2. Fix every finding in the Dockerfile and repeat step 1. The scan lists only
   vulnerabilities that have a fix. One is a known false alarm: `pip` lists an
   old setuptools among its bundled packages, but does not include the
   vulnerable module.
3. Start the image and run a few searches.
4. Publish with `make publish-image`. It also builds without the cache, because
   a cached layer keeps the old packages.
5. Scan what was pushed, on both platforms:

   ```bash
   make scan-image SCAN_IMAGE=registry://docker.io/egsuchanek/corpus-pepys:latest
   ```

   The publish resolves packages again, so it can differ from step 1. If
   the scan finds something to fix, fix it and publish again.

`make publish-image` builds both platforms and pushes them. Docker Hub keeps
the image a push replaces, untagged, so the target then deletes it with
`scripts/prune_hub_image.py`. That needs a Docker Hub personal access token
with Read, Write and Delete, in `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`;
without them the publish still succeeds and says the old image was kept,
which can be deleted later under the repository's **Image Management** on
hub.docker.com.

---

## Corpus statistics

| Metric | Value |
|---|---|
| Total entries | 3,411 |
| Enriched chunks | 9,291 |
| Time span | 1660-01-01 → 1669-05-31 |
| Embedding shape | 53,355 × 384 (BAAI/bge-small-en-v1.5) |
| NLP pipeline runtime | ~4 min (Mac Mini, 4 workers) |
| Embedding runtime | ~33 s (4 workers, batch 32) |
| KG nodes | 53,388 |
| KG edges | 406,177 |

The node/edge counts above are from a full build with `SIMILAR_TO` edges. `make
reindex` runs `diarykg reindex`, which disables them (see the Makefile), giving
the ~313K edge count quoted in the README. For the live figures of whatever
index is actually being served, ask the worker rather than either table:

```bash
curl -s -X POST http://localhost:8000/runsync \
  -H "Content-Type: application/json" \
  -d '{"input":{"op":"stats"}}' | python3 -m json.tool
```

The chat UI's sidebar reads the same `stats` op, so its counts always describe
the running index.

---

## Scripts

| Script | Purpose |
|---|---|
| `scripts/import_audited_entries.py` | gutenberg_kg's audited entries → `pepys_clean.txt` |
| `scripts/topic_classifier.py` | YAML-rule topic classifier used by DiaryTransformer Phase 4 |
| `scripts/analyze_sentence_structure.py` | Sentence length and chunk size analysis for pipeline tuning |
