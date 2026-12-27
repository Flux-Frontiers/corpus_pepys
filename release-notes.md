# Release Notes -- v0.11.0

> Released: 2026-12-27

### Changed

- **The default answer model is Qwen3 8B** (`Qwen3-8B-MLX-4bit` on oMLX,
  `qwen3:8b` on Ollama), in place of Qwen3 4B. On 33 Pepys questions with known
  dates it found the right day for 22, against 18. A `docker/.env` that sets
  `VLLM_MODEL` keeps its own choice.
- **The lock and the worker image** move to kgmodule-utils 0.40.0, doc-kg 0.33.0
  and diary-kg 0.108.1.

### Fixed

- **A wrong date guess no longer hides the right day.** Before searching, the
  answer model guesses which dates a question is about, and the entries inside
  that guess used to come first. Now the search also runs without dates, the
  model sees up to 40 entries with the dates they were written, and the days it
  picks lead the results. This adds one model call to each answer. Ported from
  gutenberg_kg 1.47.1.

---

_Full changelog: [CHANGELOG.md](CHANGELOG.md)_
