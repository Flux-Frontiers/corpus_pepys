# © 2026 Eric G. Suchanek, PhD — Flux-Frontiers · SPDX-License-Identifier: Elastic-2.0
"""
KGRAG handler — Pepys Diary corpus.

Serves semantic search over the Samuel Pepys DiaryKG index baked into this
image at /workspace/pepys/.diarykg/.

Implements the RunPod serverless API used by kgrag/local/docker-compose.yml so
it can be driven by the same chat.py client or any compatible curl request.

Volume layout (baked in at build time)
---------------------------------------
  /workspace/pepys/
    .diarykg/
      graph.sqlite
      vectors.sqlite     # sqlite-vec store (doc-kg >=0.18)

Environment variables
---------------------
EMBED_MODEL       Sentence-transformer model ID.  Default: BAAI/bge-small-en-v1.5
HANDLER_SECRET    Optional shared secret.  Requests must include {"secret": "<value>"}.
SYNTH_BACKEND     omlx | ollama | openai  (default: omlx)
SYNTH_ENDPOINT    Override synthesis base URL  (legacy alias: VLLM_ENDPOINT_URL)
SYNTH_API_KEY     Bearer token / OpenAI key  (legacy alias: VLLM_API_KEY)
SYNTH_MODEL       Model ID override  (legacy alias: VLLM_MODEL)
OLLAMA_ENDPOINT   Ollama base URL  (default: http://host.docker.internal:11434/v1)
OPENAI_API_KEY    OpenAI API key
IMAGE_BACKEND     mflux-local | mflux-serve | openai  (default: mflux-serve)
IMAGE_ENDPOINT    mflux-serve base URL  (default: http://host.docker.internal:8090)
IMAGE_STEPS       Default inference steps  (default: 4)
SYNTH_MAX_K       Max snippets fed to synthesis  (default: 12)

Request schema
--------------
{
  "query":          str   — natural-language query (required, except for op-only requests)
  "secret":         str   — required when HANDLER_SECRET is set
  "corpus":         str   — "diary" | "all"  (default: "all")
  "k":              int   — top-k hits  (default: 8)
  "min_score":      float — drop hits below this score  (default: 0.0)
  "semantic_floor": float — discard KG if best hit is below this  (default: 0.0)
  "synthesize":     bool  — generate a narrative answer  (default: false)
  "model":          str   — model ID override for this request
  "backend":        str   — omlx | ollama | openai  (overrides SYNTH_BACKEND for this request)
  "op":             str   — "models"  → {"models": [...], "default": ...}
                            "rewrite" → {"prompt": "...", "error": ...}
                            "imagine" → {"image_b64": "...", "prompt": ..., "aspect_ratio": ...}
                            "stats"   → {"entries", "chunks", "nodes", "edges",
                                         "vectors", "embed_model"}
  "text":           str   — passage to rewrite (required when op="rewrite")
  "prompt":         str   — image prompt (required when op="imagine")
  "aspect_ratio":   str   — one of 1:1 3:2 2:3 16:9 9:16 4:3 3:4  (default: 3:2)
  "steps":          int   — inference steps  (default: IMAGE_STEPS)
  "seed":           int   — optional RNG seed
}
"""

from __future__ import annotations

import os
import sqlite3
import time
from datetime import date
from pathlib import Path

import runpod
from diary_plan import pick_diary_entries, plan_diary_query
from imagewright import ImageBackend, ImageConfig, ImageSynthesizer, image_config_from_env
from kg_utils.retrieval.diary_plan import PICK_CANDIDATES, DiaryPlan, lead_with, weave
from kg_utils.synthesis import text_synth_for_backend, text_synthesizer_from_env
from kg_utils.worker import handle_aux_ops

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

PEPYS_KG_ROOT = Path(os.environ.get("PEPYS_KG_ROOT", "/workspace/pepys"))
SYNTH_MAX_K = int(os.environ.get("SYNTH_MAX_K", "12"))
EMBED_MODEL = os.environ.get("EMBED_MODEL", "BAAI/bge-small-en-v1.5")
HANDLER_SECRET = os.environ.get("HANDLER_SECRET", "")

#: Reciprocal-rank damping for fusing the plan's searches (gutenberg_kg's _RRF_K).
_RRF_K = 60

_PEPYS_SQLITE = PEPYS_KG_ROOT / ".diarykg" / "graph.sqlite"
_PEPYS_VECTORS = PEPYS_KG_ROOT / ".diarykg" / "vectors.sqlite"

# Columns doc-kg persists alongside each vector (doc_kg.index._META_COLUMNS).
_VECTOR_META_COLUMNS = ("kind", "name", "title", "file_path")

# Populated at startup: the Pepys DiaryKG vector store (a kg_utils
# VectorBackend), used by the semantic-first retrieval path (pure cosine
# ranking, no graph-hop expansion).
_PEPYS_STORE = None

_PEPYS_RAG_SYSTEM = (
    "You are a knowledgeable guide to Samuel Pepys' diary. "
    "Answer the question using ONLY the provided diary excerpts. "
    "Be concise and specific. Quote dates when relevant."
)

# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------


def _make_embedder():
    from kg_utils.embedder import SentenceTransformerEmbedder

    print(f"[startup] loading embedder: {EMBED_MODEL}")
    emb = SentenceTransformerEmbedder(EMBED_MODEL)
    emb.embed_texts(["warm up"])
    print("[startup] embedder ready")
    return emb


def _open_pepys_store() -> None:
    """Open the Pepys DiaryKG sqlite-vec store for semantic-first search.

    doc-kg >=0.18 writes a sqlite-vec sidecar (``vectors.sqlite``) next to
    ``graph.sqlite``.  A pre-0.18 LanceDB index is not supported — rebuild
    with ``make build-index`` before baking the image.
    """
    global _PEPYS_STORE
    from kg_utils.vector_backend import SqliteVecBackend

    if not _PEPYS_VECTORS.exists():
        print(f"[startup] WARNING: Pepys vector store not found at {_PEPYS_VECTORS}")
        print("[startup]   Run 'make build-index' (doc-kg >=0.18) then rebuild the image.")
        return

    dim = len(_embedder.embed_texts(["dimension probe"])[0])
    store = SqliteVecBackend(
        _PEPYS_VECTORS,
        dim=dim,
        meta_columns=_VECTOR_META_COLUMNS,
        check_same_thread=False,
    )
    n = store.count()
    if n == 0:
        print(f"[startup] WARNING: Pepys vector store is empty: {_PEPYS_VECTORS}")
        return
    _PEPYS_STORE = store
    print(f"[startup] opened Pepys vector store: {_PEPYS_VECTORS} ({n} vectors)")


if not _PEPYS_SQLITE.exists():
    print(f"[startup] WARNING: Pepys index not found at {_PEPYS_SQLITE}")
    print("[startup]   Run 'make build-index' then rebuild the image.")

print("[startup] loading embedder ...")
_embedder = _make_embedder()

print("[startup] opening Pepys vector store ...")
_open_pepys_store()

print("[startup] initialising synthesis backends ...")
_text_synth = text_synthesizer_from_env()
_image_synth = ImageSynthesizer(image_config_from_env())
print("[startup] ready")


# ---------------------------------------------------------------------------
# Per-request backend factory
# ---------------------------------------------------------------------------


def _synth_for_backend(backend_str: str):
    return text_synth_for_backend(backend_str, _text_synth)


def _image_for_backend(backend_str: str):
    try:
        selected = ImageBackend((backend_str or "").strip().lower())
    except ValueError:
        return _image_synth
    if selected == ImageBackend.OPENAI:
        api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("IMAGE_API_KEY") or ""
        return ImageSynthesizer(ImageConfig(backend=selected, api_key=api_key))
    if selected == ImageBackend.MFLUX_SERVE:
        server_url = os.environ.get("IMAGE_ENDPOINT") or ""
        return ImageSynthesizer(ImageConfig(backend=selected, server_url=server_url))
    model = os.environ.get("IMAGE_MODEL") or os.environ.get("GUTENKG_IMAGE_MODEL") or ""
    return ImageSynthesizer(ImageConfig(backend=selected, model=model))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _rows_to_hits(rows: list[dict], min_score: float) -> list[dict]:
    """Shape vector-store rows into hit dicts (clean content hydrated separately).

    The store's ``text`` column (when present) holds the structured *embed-text*
    (``KIND:/TITLE:/FILE:/TEXT:`` prefixed), not the clean passage — so
    ``content``/``summary`` are left empty here and filled from SQLite by
    ``_attach_diary_fields``.
    """
    hits: list[dict] = []
    for row in rows:
        score = round(1.0 - float(row.get("_distance", 1.0)), 4)
        if score < min_score:
            continue
        hits.append(
            {
                "kg_name": "pepys",
                "kg_kind": "KGKind.DIARY",
                "node_id": row.get("id"),
                "name": row.get("name") or row.get("title") or "",
                "kind": row.get("kind", "chunk"),
                "score": score,
                "summary": "",
                "source_path": row.get("file_path") or "",
                "content": "",
                "timestamp": None,
            }
        )
    return hits


def _attach_diary_fields(hits: list[dict]) -> None:
    """Hydrate clean passage text and temporal ``timestamp`` from the Pepys SQLite."""
    ids = [h["node_id"] for h in hits if h.get("node_id")]
    if not ids or not _PEPYS_SQLITE.exists():
        return
    field_by_id: dict[str, tuple[str, str | None]] = {}
    try:
        with sqlite3.connect(str(_PEPYS_SQLITE)) as con:
            placeholders = ",".join("?" * len(ids))
            rows = con.execute(
                f"SELECT id, text, timestamp FROM nodes WHERE id IN ({placeholders})", ids
            )
            for nid, text, ts in rows:
                field_by_id[nid] = (text or "", ts)
    except Exception:  # noqa: BLE001
        return
    for h in hits:
        node_id = h.get("node_id")
        if isinstance(node_id, str):
            text, ts = field_by_id.get(node_id, ("", None))
        else:
            text, ts = ("", None)
        h["content"] = text
        h["summary"] = text
        h["timestamp"] = ts


def _stats() -> dict:
    """Report live index totals for the chat sidebar's ``stats`` op.

    Counts are read from the served index itself rather than baked into the UI,
    so they cannot drift from whatever ``make build-index`` last produced.

    ``entries`` is the number of distinct dates on the chunk nodes: the diary
    has one entry per day. ``diarykg build`` writes a file per passage, so
    distinct ``file_path`` values would count passages.

    :returns: Totals dict, or ``{"error": ...}`` when the index is unreadable.
    """
    if not _PEPYS_SQLITE.exists():
        return {"error": "index not found"}
    try:
        with sqlite3.connect(f"file:{_PEPYS_SQLITE}?mode=ro", uri=True) as con:
            chunks, entries = con.execute(
                "SELECT COUNT(*), COUNT(DISTINCT substr(timestamp, 1, 10)) "
                "FROM nodes WHERE kind = 'chunk'"
            ).fetchone()
            nodes = con.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
            edges = con.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
    except sqlite3.Error as exc:
        return {"error": str(exc)}

    return {
        "entries": entries,
        "chunks": chunks,
        "nodes": nodes,
        "edges": edges,
        "vectors": _PEPYS_STORE.count() if _PEPYS_STORE is not None else 0,
        "embed_model": EMBED_MODEL,
    }


def _semantic_search(
    query: str,
    k: int,
    min_score: float = 0.0,
    semantic_floor: float = 0.0,
    plan: DiaryPlan | None = None,
    pick=None,
) -> list[dict]:
    """Pure dense (cosine) search over the Pepys DiaryKG vector store.

    Ranks every chunk/section by its *own* semantic distance to the query — no
    graph-hop expansion, so the best-matching diary passages surface on top
    instead of inheriting a flat seed score from a few graph-expanded neighbours.

    :param query: Natural-language query string.
    :param k: Number of hits to return.
    :param min_score: Drop hits whose cosine similarity is below this.
    :param semantic_floor: If the best hit is below this, discard the whole set.
    :param plan: The answer model's plan (``diary_plan``). Its hits come first,
        in fused order, and the plain hits fill the rest of ``k``; each hit's
        ``planned`` flag says which it is.
    :param pick: Given the hits the plan found, returns the positions of those
        that answer (``pick_diary_entries``); needed with ``plan``.
    :returns: Hit dictionaries ranked best-first, shaped like ``hit_to_dict``.
    """
    if _PEPYS_STORE is None:
        return []
    qvec = _embedder.embed_texts([query])[0]
    rows = _PEPYS_STORE.search(qvec, k, where="kind IN ('chunk', 'section')")
    hits = _rows_to_hits(rows, min_score)
    # The floor judges whether the diary answers the question at all, so it
    # reads the plain search; a plan cannot make an irrelevant question relevant.
    if semantic_floor > 0.0 and hits and hits[0]["score"] < semantic_floor:
        return []
    if plan is not None and (plan.queries or plan.filtered):
        planned = _planned_search(query, plan, k, min_score, pick)
        if planned:
            seen = {h["node_id"] for h in planned}
            hits = (planned + [h for h in hits if h["node_id"] not in seen])[:k]
    _attach_diary_fields(hits)  # clean text + timestamp from SQLite
    return hits


def _ids_in_range(date_from, date_to) -> list[str]:
    """Chunk and section ids whose entry date falls in a range.

    :param date_from: First day, inclusive, or ``None`` for no lower bound.
    :param date_to: Last day, inclusive, or ``None`` for no upper bound.
    :returns: Node ids; empty when there is no graph or no entry in range.
    """
    if not _PEPYS_SQLITE.exists():
        return []
    sql = "SELECT id FROM nodes WHERE kind IN ('chunk', 'section')"
    args: list[str] = []
    if date_from:
        sql += " AND substr(timestamp, 1, 10) >= ?"
        args.append(date_from.isoformat())
    if date_to:
        sql += " AND substr(timestamp, 1, 10) <= ?"
        args.append(date_to.isoformat())
    with sqlite3.connect(str(_PEPYS_SQLITE)) as con:
        return [row[0] for row in con.execute(sql, args)]


def _id_list_sql(ids) -> str:
    """Quote node ids, taken from our own graph, for an ``id IN (...)`` clause."""
    return ", ".join("'" + i.replace("'", "''") + "'" for i in ids)


def _fused_hits(vecs: list, where: str, k: int, min_score: float) -> list[dict]:
    """Search for several texts and fuse their rank lists by reciprocal rank.

    A hit's ``score`` is still its cosine to the *question*, so ``min_score``
    reads one scale.

    :param vecs: Embedded texts, the question first.
    :param where: SQL condition on the vector store's rows.
    :param k: Number of hits to return.
    :param min_score: Drop hits whose cosine to the question is below this.
    :returns: Hits, best-first, each with ``planned`` set.
    """
    store = _PEPYS_STORE
    if store is None:
        return []
    scores: dict[str, float] = {}
    for vec in vecs:
        for rank, row in enumerate(store.search(vec, k, where=where)):
            scores[row["id"]] = scores.get(row["id"], 0.0) + 1.0 / (_RRF_K + rank)
    ordered = sorted(scores, key=lambda i: -scores[i])[:k]
    if not ordered:
        return []
    # Score each fused hit by its cosine to the question itself.
    rows = store.search(vecs[0], len(ordered), where=f"id IN ({_id_list_sql(ordered)})")
    row_by_id = {r["id"]: r for r in rows}
    hits = _rows_to_hits([row_by_id[i] for i in ordered if i in row_by_id], min_score)
    for hit in hits:
        hit["planned"] = True
    return hits


def _planned_search(query: str, plan: DiaryPlan, k: int, min_score: float, pick) -> list[dict]:
    """Search for the question and the plan's phrases, and let the model pick.

    The plan's dates are a guess, so they are not a filter: the search without
    dates and the search inside them are woven into one list, ``pick`` chooses
    the entries that answer, and the days those were written on lead the
    results (see ``diary_plan``).

    :param query: The reader's question.
    :param plan: The plan.
    :param k: Number of hits to return.
    :param min_score: Drop hits whose cosine to the question is below this.
    :param pick: Given the found hits, returns the positions of those that answer.
    :returns: Hits, best-first, each with ``planned`` set.
    """
    everywhere = "kind IN ('chunk', 'section')"

    def on_days(ids: list[str]) -> str:
        return f"{everywhere} AND id IN ({_id_list_sql(ids)})"

    vecs = _embedder.embed_texts([query, *plan.queries])
    plain = _fused_hits(vecs, everywhere, PICK_CANDIDATES, min_score)
    ids = _ids_in_range(plan.date_from, plan.date_to) if plan.filtered else []
    dated = _fused_hits(vecs, on_days(ids), PICK_CANDIDATES, min_score) if ids else []

    by_id = {h["node_id"]: h for h in [*plain, *dated]}
    woven = weave([h["node_id"] for h in plain], [h["node_id"] for h in dated], PICK_CANDIDATES)
    shown = [by_id[i] for i in woven]
    _attach_diary_fields(shown)  # the model reads each entry's date and text
    picked = [shown[i] for i in pick(shown)]

    lead = [h["node_id"] for h in picked]
    days = sorted({date.fromisoformat(h["timestamp"][:10]) for h in picked if h["timestamp"]})
    if days:
        # Every passage of a picked day, not only the passage that was shown.
        same_day = [i for day in days for i in _ids_in_range(day, day)]
        for hit in _fused_hits(vecs, on_days(same_day), k, min_score):
            if hit["node_id"] not in lead:
                by_id.setdefault(hit["node_id"], hit)
                lead.append(hit["node_id"])
    return [by_id[i] for i in lead_with(lead, woven, k)]


# ---------------------------------------------------------------------------
# Handler
# ---------------------------------------------------------------------------


def handler(job: dict) -> dict:
    inp = job.get("input", {})

    if HANDLER_SECRET and inp.get("secret") != HANDLER_SECRET:
        return {"error": "unauthorized"}

    aux_result = handle_aux_ops(inp, _synth_for_backend, _image_for_backend)
    if aux_result is not None:
        return aux_result

    # Corpus-specific op; handle_aux_ops only knows models/rewrite/imagine.
    if inp.get("op") == "stats":
        return _stats()

    query = inp.get("query", "").strip()
    corpus = inp.get("corpus", "all")
    k = max(1, int(inp.get("k", 8)))
    min_score = float(inp.get("min_score", 0.0))
    semantic_floor = float(inp.get("semantic_floor", 0.0))
    synthesize = bool(inp.get("synthesize", False))
    model = (inp.get("model") or "").strip() or None

    if not query:
        return {"error": "query is required"}

    if corpus not in ("diary", "all"):
        return {"error": f"unknown corpus {corpus!r}; choose: diary, all"}

    active_synth = _synth_for_backend(inp.get("backend", ""))
    # Pepys writes in period wording, so a question needs the answer model's
    # help to find his entries (see diary_plan).  Only when an answer was asked
    # for: the model is in use then anyway, and the plan adds about 1 s.  The
    # model then picks from the entries found, each shown with its date.
    plan: DiaryPlan | None = None
    pick = None
    if synthesize:
        t0_plan = time.perf_counter()
        plan = plan_diary_query(active_synth, query, model)
        print(
            f"[query] diary plan in {(time.perf_counter() - t0_plan) * 1000:.0f}ms: "
            f"{plan.date_from}..{plan.date_to} {list(plan.queries)}"
        )

        def pick(found: list[dict]) -> list[int]:
            t0_pick = time.perf_counter()
            chosen = pick_diary_entries(active_synth, query, found, model)
            days = sorted({(found[i]["timestamp"] or "")[:10] for i in chosen})
            print(
                f"[query] diary pick in {(time.perf_counter() - t0_pick) * 1000:.0f}ms: "
                f"{len(chosen)} of {len(found)} entries, days {days}"
            )
            return chosen

    t0_search = time.perf_counter()

    # Semantic-first: rank chunks by their own cosine distance (no graph-hop
    # expansion), so the truly closest diary passages surface on top.
    hits = _semantic_search(
        query, k=k, min_score=min_score, semantic_floor=semantic_floor, plan=plan, pick=pick
    )

    search_ms = (time.perf_counter() - t0_search) * 1000
    print(f"[query] {len(hits)} matching results found in {search_ms:.0f}ms")

    synthesis = None
    synthesis_error: str | None = None
    synthesis_ms: float | None = None
    if synthesize:
        t0_synth = time.perf_counter()
        # Synthesis is the optional half of the response: the search already
        # succeeded, and an unreachable LLM server, an unloaded model or a
        # timeout should not throw those hits away. The failure is reported as
        # `synthesis_error` alongside the results, which is what chat.py's
        # "Answer generation failed" branch has always rendered — that branch
        # was unreachable until now because nothing ever set the key.
        # gutenberg_kg's handler does the same.
        try:
            synthesis = active_synth.synthesize_rag(
                query, hits, model=model, max_k=SYNTH_MAX_K, system=_PEPYS_RAG_SYSTEM
            )
        except Exception as exc:  # noqa: BLE001 — any backend failure degrades the same way
            synthesis_error = f"{type(exc).__name__}: {exc}"
            print(f"[query] synthesis FAILED: {synthesis_error}")
        synthesis_ms = (time.perf_counter() - t0_synth) * 1000
        if synthesis_error is None:
            print(f"[query] synthesis returned in {synthesis_ms:.0f}ms")

    return {
        "query": query,
        "corpus": corpus,
        "total_hits": len(hits),
        "kgs_queried": 1,
        "hits": hits,
        "search_ms": round(search_ms),
        "synthesis": synthesis,
        "synthesis_error": synthesis_error,
        "synthesis_ms": round(synthesis_ms) if synthesis_ms is not None else None,
        "model": (model or active_synth._cfg.resolved_model()) if synthesize else None,
    }


if __name__ == "__main__":
    runpod.serverless.start({"handler": handler})
