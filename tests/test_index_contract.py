"""The test fixture's index layout matches a real ``make build-index`` index.

``conftest.py`` writes its Pepys-shaped index with only the columns the
handler reads, so the handler tests run without the diary-kg stack. This file
keeps that honest: when a real index is present (``.diarykg/`` at the repo
root, built by ``make build-index``), every column the fixture relies on must
exist there too. Without a real index (CI, a fresh clone) it skips.

It also compares the real index with ``data/pepys_clean.txt``: the same days,
and all of each day's text.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from pathlib import Path

import handler
import pytest
from conftest import GRAPH_EDGE_COLUMNS, GRAPH_NODE_COLUMNS, VECTOR_META_COLUMNS

_ROOT = Path(__file__).resolve().parents[1]
_REAL = _ROOT / ".diarykg"
_ENTRIES = _ROOT / "data" / "pepys_clean.txt"
# diary-kg drops a piece under ten characters ("To bed.") as a fragment.
_FRAGMENT_CHARS = 10

pytestmark = pytest.mark.skipif(
    not (_REAL / "graph.sqlite").exists(), reason="no built .diarykg index (make build-index)"
)


def _columns(db: Path, table: str) -> set[str]:
    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as con:
        return {row[1] for row in con.execute(f"PRAGMA table_info({table})")}


def test_graph_has_every_column_the_fixture_relies_on():
    db = _REAL / "graph.sqlite"
    assert set(GRAPH_NODE_COLUMNS) <= _columns(db, "nodes")
    assert set(GRAPH_EDGE_COLUMNS) <= _columns(db, "edges")


def test_vectors_carry_the_metadata_the_handler_reads():
    assert set(VECTOR_META_COLUMNS) <= _columns(_REAL / "vectors.sqlite", "vec_meta")
    assert VECTOR_META_COLUMNS == handler._VECTOR_META_COLUMNS


def test_real_chunks_are_timestamped_as_the_fixture_assumes():
    with sqlite3.connect(f"file:{_REAL / 'graph.sqlite'}?mode=ro", uri=True) as con:
        unstamped = con.execute(
            "SELECT COUNT(*) FROM nodes WHERE kind = 'chunk' AND (timestamp IS NULL OR timestamp = '')"
        ).fetchone()[0]
    assert unstamped == 0


def _squeeze(text: str) -> str:
    return "".join(text.split())


def _longest_gap(text: str, passages: list[str]) -> str:
    """The longest stretch of *text* that no passage holds, whitespace ignored."""
    covered = bytearray(len(text))
    for passage in passages:
        # A short passage can occur twice; take an occurrence not yet covered.
        at = text.find(passage)
        while at >= 0 and all(covered[at : at + len(passage)]):
            at = text.find(passage, at + 1)
        if at >= 0:
            covered[at : at + len(passage)] = b"\1" * len(passage)
    longest = start = 0
    where = 0
    for i, held in enumerate([*covered, 1]):
        if held:
            if i - start > longest:
                longest, where = i - start, start
            start = i + 1
    return text[where : where + longest]


def test_the_index_keeps_every_entry_and_its_text():
    entries: dict[str, str] = {}
    for line in _ENTRIES.read_text(encoding="utf-8").splitlines():
        timestamp, _, _, content = line.split(" | ", 3)
        assert timestamp[:10] not in entries, f"two entries for {timestamp[:10]}"
        entries[timestamp[:10]] = _squeeze(content)

    passages: dict[str, list[str]] = defaultdict(list)
    with sqlite3.connect(f"file:{_REAL / 'graph.sqlite'}?mode=ro", uri=True) as con:
        for day, text in con.execute(
            "SELECT substr(timestamp, 1, 10), text FROM nodes WHERE kind = 'chunk'"
        ):
            passages[day].append(_squeeze(text))

    assert passages.keys() == entries.keys()
    lost = {
        day: gap
        for day, text in entries.items()
        if len(gap := _longest_gap(text, passages[day])) >= _FRAGMENT_CHARS
    }
    assert not lost, f"{len(lost)} entries lost text: {dict(list(lost.items())[:5])}"
