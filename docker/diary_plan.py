"""This worker's prompts for the shared diary planner.

:mod:`kg_utils.retrieval.diary_plan` turns a reader's question into a search plan
and picks the entries that answer it.
"""

from __future__ import annotations

from kg_utils.retrieval import diary_plan
from kg_utils.retrieval.diary_plan import DiaryPlan

PLAN_SYSTEM = """You turn a reader's question into searches over the diary of Samuel \
Pepys (1660-1669).
Pepys writes in the first person, in his own period wording, and never names himself \
or uses modern names for events.
Return JSON only: {"queries": [3 short phrases Pepys might have written about this, \
in period wording, no names of the diarist], "date_from": "YYYY-MM-DD" or null, \
"date_to": "YYYY-MM-DD" or null}.
Give dates only when the question points to a known event or period; keep the range \
tight but wide enough to cover it."""

PICK_SYSTEM = """You choose the diary entries that answer a reader's question. You get \
the question and a JSON list of entries a search found in the diary of Samuel Pepys. \
Each has an id, the date Pepys wrote it and the start of its text. Judge each entry by \
what its text says, not by the date you expect.
Return JSON only: {"ids": [ids of the entries that answer the question, best first, at \
most 5]}. Return {"ids": []} when none of them does."""


def plan_diary_query(synth, question: str, model: str | None = None) -> DiaryPlan:
    """Ask the answer model for a plan; never raises.

    :param synth: A kg_utils text synthesizer with ``complete``.
    :param question: The reader's question.
    :param model: The request's model, so no second model loads.
    :returns: The plan; empty if the model fails.
    """
    return diary_plan.plan_diary_query(synth, question, model, system=PLAN_SYSTEM)


def pick_diary_entries(
    synth, question: str, hits: list[dict], model: str | None = None
) -> list[int]:
    """Ask the answer model which of the found entries answer; never raises.

    :param synth: A kg_utils text synthesizer with ``complete``.
    :param question: The reader's question.
    :param hits: Diary hits with ``timestamp`` and ``content``.
    :param model: The request's model, so no second model loads.
    :returns: Positions in ``hits`` of the picked entries, best first; empty
        if the model picks none or fails.
    """
    return diary_plan.pick_diary_entries(synth, question, hits, model, system=PICK_SYSTEM)
