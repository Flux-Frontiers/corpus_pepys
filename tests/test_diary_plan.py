"""This worker's side of the diary planner; kg_utils tests the parsing."""

from __future__ import annotations

from datetime import date

from diary_plan import (  # docker/ via conftest
    PICK_SYSTEM,
    PLAN_SYSTEM,
    pick_diary_entries,
    plan_diary_query,
)
from kg_utils.retrieval.diary_plan import DiaryPlan

GOOD = (
    '{"queries": ["the burning of the City", "the fire by the bridge"], '
    '"date_from": "1666-09-02", "date_to": "1666-09-06"}'
)


class _Synth:
    def __init__(self, reply=None, exc=None):
        self.reply, self.exc, self.calls = reply, exc, []

    def complete(self, messages, **kwargs):
        self.calls.append((messages, kwargs))
        if self.exc:
            raise self.exc
        return self.reply


def test_good_reply_gives_phrases_and_dates():
    plan = plan_diary_query(_Synth(GOOD), "the Great Fire")
    assert plan.queries == ("the burning of the City", "the fire by the bridge")
    assert (plan.date_from, plan.date_to) == (date(1666, 9, 2), date(1666, 9, 6))
    assert plan.filtered


def test_garbage_or_none_gives_an_empty_plan():
    for reply in (None, "", "no json", "{not json}", "[1, 2]"):
        assert plan_diary_query(_Synth(reply), "x") == DiaryPlan()


def test_plan_uses_the_request_model_at_temperature_zero():
    synth = _Synth(GOOD)
    plan_diary_query(synth, "the Great Fire", "qwen-test")
    messages, kwargs = synth.calls[0]
    assert messages[0]["content"] == PLAN_SYSTEM
    assert kwargs["model"] == "qwen-test" and kwargs["temperature"] == 0.0


def test_a_failing_model_never_raises():
    assert plan_diary_query(_Synth(exc=RuntimeError("down")), "x") == DiaryPlan()


def test_a_failing_pick_never_raises():
    hits = [{"timestamp": "1666-09-02T08:00", "content": "fire"}]
    assert pick_diary_entries(_Synth(exc=RuntimeError("down")), "x", hits) == []


def test_pick_shows_each_entry_with_its_date_and_no_diarist():
    synth = _Synth('{"ids": [1]}')
    hits = [{"timestamp": "1666-09-02T08:00", "content": "a great  fire"}]
    assert pick_diary_entries(synth, "the Great Fire", hits) == [0]
    messages, _ = synth.calls[0]
    assert messages[0]["content"] == PICK_SYSTEM
    assert '{"id": 1, "date": "1666-09-02", "text": "a great fire"}' in messages[1]["content"]
