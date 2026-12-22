#!/usr/bin/env python3
# © 2026 Eric G. Suchanek, PhD — Flux-Frontiers · SPDX-License-Identifier: Elastic-2.0
"""
Write data/pepys_clean.txt from gutenberg_kg's audited Pepys entries.

gutenberg_kg parses the diary and checks every entry against the calendar, 1
January 1660 to 31 May 1669. This script runs that parser from a gutenberg_kg
checkout, and stops unless the audit passes and the entries match the checkout's
committed list (``entries.audit.tsv``).

Usage:
    python scripts/import_audited_entries.py [GUTENBERG_KG_DIR]

GUTENBERG_KG_DIR defaults to a sibling checkout, ../gutenberg_kg.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "data" / "pepys_clean.txt"


def main() -> int:
    """Audit the Pepys parse and write it out.

    :returns: 0 on success, 1 when the audit fails or the entries differ.
    """
    default = ROOT.parent / "gutenberg_kg"
    checkout = Path(sys.argv[1] if len(sys.argv) > 1 else default).resolve()
    sys.path.insert(0, str(checkout / "src"))
    os.chdir(checkout)  # the audit's paths are relative to the checkout

    from gutenberg_kg.diary.audit import DIARIES, audit_diary, audit_rows
    from gutenberg_kg.diary.parser import write_psv

    spec = next(s for s in DIARIES if s.fmt == "pepys")
    result = audit_diary(spec)
    if not result.ok:
        print("The Pepys audit fails; run `make audit-diaries` in gutenberg_kg.")
        return 1
    if audit_rows(result.entries) != spec.audit_file.read_text(encoding="utf-8").splitlines():
        print(f"The parse does not match {spec.audit_file}.")
        return 1
    count = write_psv(result.entries, OUTPUT)
    print(f"Wrote {count:,} entries to {OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
