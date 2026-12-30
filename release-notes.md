# Release Notes -- v0.11.1

> Released: 2026-12-29

A maintenance release. The worker and its image move to the current versions
of the packages they are built on, and a critical flaw in pyarrow is fixed.

## What changed

**A security update.** The lock carries pyarrow 26.0.1. Earlier versions
include a Brotli decoder with a critical flaw (CVE-2026-111497). Streamlit, which
the chat page uses, brings pyarrow in.

**Current packages.** The lock and the worker image use kgmodule-utils 0.41.0,
doc-kg 0.35.1 and diary-kg 0.109.0. Eight test searches return the same entries
as before.

**A shared diary planner.** The step that works out which dates a question is
about now comes from kgmodule-utils, where other diary projects use it too. Its
plans and choices are unchanged.

## Upgrading

Run `make pull` for the new image, or `make install` from a clone. The index
needs no rebuild.

---

_Full changelog: [CHANGELOG.md](CHANGELOG.md)_
