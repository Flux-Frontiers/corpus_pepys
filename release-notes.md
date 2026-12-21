# Release Notes -- v0.9.0

> Released: 2026-12-21

### Added

- **Questions find the entries they ask about.** When an answer is requested,
  the answer model first turns the question into a date range and a few
  phrases in Pepys's period wording, and the search is restricted to that range.
  "What did Pepys see during the Great Fire of London?" went from 1 of 8 hits
  in the fire's week to 7, and "Pepys at the coronation of Charles II" from 0
  to 7. Search-only queries are unchanged, and each answer gets one extra
  model call of about 1 s. Ported from gutenberg_kg.
- **`make scan-image`** lists the image's known vulnerabilities that have a
  fix, with Docker Scout. It is now a step before and after every publish
  (`docs/BUILDING.md`).

### Changed

- **diary-kg 0.106.1** (lock, Dockerfile and floor). Its text-diary indices no
  longer embed each entry's front matter and topics line, so the first chunk
  of every entry is searchable again. Rebuild the diary indices to pick it up.
- **`make publish-image` builds without the cache**, so a cached layer cannot
  keep old Debian or Python packages in a published image.
- **The KG pins move to the current releases:** kgmodule-utils 0.35.0, doc-kg
  0.31.0 and diary-kg 0.103.0, in the lock and the worker image's
  `docker/Dockerfile`. Search results do not change, and the index does not
  need a rebuild.

### Removed

- **kg-rag is out of the worker image.** The worker registered the index in a
  kg-rag registry that nothing read, and imported its query embedder from a
  private kg-rag module that has since dropped it. It now takes the embedder
  from `kg_utils.embedder`. The tests no longer fake kg-rag, which is what
  hid the broken import.

### Security

- **filelock 4.5.0 in the lock** clears 30 open Dependabot alerts.
- **The worker image takes its Debian and Python security fixes.** The build
  now upgrades the base image's packages, and gets torch's dependencies from
  PyPI. The PyTorch index had supplied old copies of filelock and setuptools.

---

_Full changelog: [CHANGELOG.md](CHANGELOG.md)_
