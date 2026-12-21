"""Turn a reader's question into a search plan for Pepys's diary.

Pepys writes in his own period wording and never uses modern names for events,
so "what did Pepys see during the Great Fire of London?" sits far from his own
entry for 2 September 1666 ("Jane called us up ... a great fire") in embedding
space. The answer model knows when the events happened, so it supplies:

* a **date range** for the event the question names, used as a filter;
* a few **phrases in period wording**, searched alongside the question.

Ported from gutenberg_kg's ``serve/diary_plan.py`` (PR #317), less the diarist
filter: this worker serves one diary.  Pure functions, so they test without
the handler's startup.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date

PLAN_SYSTEM = """You turn a reader's question into searches over the diary of Samuel \
Pepys (1660-1669).
Pepys writes in the first person, in his own period wording, and never names himself \
or uses modern names for events.
Return JSON only: {"queries": [3 short phrases Pepys might have written about this, \
in period wording, no names of the diarist], "date_from": "YYYY-MM-DD" or null, \
"date_to": "YYYY-MM-DD" or null}.
Give dates only when the question points to a known event or period; keep the range \
tight but wide enough to cover it."""

_MAX_QUERIES = 3
_MAX_QUERY_CHARS = 200


@dataclass(frozen=True)
class DiaryPlan:
    """What to search the diary for, and when.

    :param queries: Extra phrases to search alongside the question.
    :param date_from: First day of the range, inclusive, or ``None``.
    :param date_to: Last day of the range, inclusive, or ``None``.
    """

    queries: tuple[str, ...] = ()
    date_from: date | None = None
    date_to: date | None = None

    @property
    def dated(self) -> bool:
        """Whether the plan narrows the search by date."""
        return bool(self.date_from or self.date_to)


def _parse_date(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def parse_plan(text: str | None) -> DiaryPlan:
    """Read the model's JSON reply into a plan, keeping only what validates.

    No JSON gives an empty plan, a date that does not parse is ignored, and a
    range that runs backwards is dropped whole.

    :param text: The model's reply, or ``None`` when the call failed.
    :returns: The plan.
    """
    data: object = None
    match = re.search(r"\{.*\}", text or "", re.S)
    if match:
        try:
            data = json.loads(match.group(0))
        except ValueError:
            data = None
    if not isinstance(data, dict):
        return DiaryPlan()

    raw = data.get("queries")
    queries = tuple(
        q.strip()[:_MAX_QUERY_CHARS]
        for q in (raw if isinstance(raw, list) else [])
        if isinstance(q, str) and q.strip()
    )[:_MAX_QUERIES]
    date_from, date_to = _parse_date(data.get("date_from")), _parse_date(data.get("date_to"))
    if date_from and date_to and date_from > date_to:
        date_from = date_to = None
    return DiaryPlan(queries=queries, date_from=date_from, date_to=date_to)


def plan_diary_query(synth, question: str, model: str | None = None) -> DiaryPlan:
    """Ask the answer model for a plan; never raises.

    :param synth: A kg_utils text synthesizer with ``complete``.
    :param question: The reader's question.
    :param model: The request's model, so no second model loads.
    :returns: The plan; empty if the model fails.
    """
    messages = [
        {"role": "system", "content": PLAN_SYSTEM},
        {"role": "user", "content": question},
    ]
    try:
        text = synth.complete(messages, model=model, max_tokens=300, temperature=0.0)
    except Exception as exc:  # noqa: BLE001 -- a plan is an aid, never a failure
        print(f"[query] diary plan failed, plain search: {type(exc).__name__}: {exc}")
        text = None
    return parse_plan(text)
