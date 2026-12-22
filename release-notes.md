# Release Notes -- v0.10.0

> Released: 2026-12-22

### Fixed

- **Every entry is on its own day, with all of its text.** The entries now come
  from gutenberg_kg's audited parse instead of this repo's own parser. The old
  file had 3,355 entries on 3,258 dates: 158 days were missing, and some dates
  were used twice. The new one has 3,411 entries, one per day, from 1 January
  1660 to 31 May 1669. `scripts/import_audited_entries.py` writes it and stops
  if the audit fails.
- **The index no longer drops text.** diary-kg 0.107.0 keeps every chunk of an
  entry (it kept three), and doc-kg 0.32.1 keeps pieces under 50 characters.
- **The `stats` op counts diary days.** `entries` counted passage files, so the
  chat sidebar showed more than twice the real number.
- **Answers get the dates right more often.** The answer model now sees the date
  of each passage it is given, from kgmodule-utils 0.39.1. Before, it had only the
  text, and could date the coronation to 1660 with every passage from April 1661.

### Added

- **A test that the index keeps the diary's text.** After `make build-index`,
  `tests/test_index_contract.py` compares every entry with the index, and fails
  if a day is missing or an entry lost ten characters or more in one place.

### Changed

- **kgmodule-utils 0.39.1, doc-kg 0.32.1 and diary-kg 0.107.0**, in the lock, the
  floors and `docker/Dockerfile`.

### Removed

- **`scripts/pepys_proper_parse.py`**, the parser that misdated entries.

### Security

- **transformers 5.27.1 in the lock** clears a high-severity Dependabot alert. It
  brings huggingface-hub 2.8.0 and tokenizers 0.23.3 with it.

---

_Full changelog: [CHANGELOG.md](CHANGELOG.md)_
