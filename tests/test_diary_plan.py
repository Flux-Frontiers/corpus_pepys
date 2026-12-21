"""The answer model's plan for a Pepys search: parsed strictly, never trusted."""

from __future__ import annotations

from datetime import date

from diary_plan import DiaryPlan, parse_plan, plan_diary_query  # docker/ via conftest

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
    plan = parse_plan(GOOD)
    assert plan.queries == ("the burning of the City", "the fire by the bridge")
    assert (plan.date_from, plan.date_to) == (date(1666, 9, 2), date(1666, 9, 6))
    assert plan.dated


def test_reply_wrapped_in_prose_still_parses():
    assert parse_plan(f"<think>hmm</think>Here:\n{GOOD}\n").date_from == date(1666, 9, 2)


def test_garbage_or_none_gives_an_empty_plan():
    for reply in (None, "", "no json", "{not json}", "[1, 2]"):
        assert parse_plan(reply) == DiaryPlan()


def test_bad_or_backwards_dates_are_dropped():
    assert not parse_plan('{"date_from": "September 1666"}').dated
    assert not parse_plan('{"date_from": "1667-01-01", "date_to": "1666-01-01"}').dated


def test_queries_are_capped_and_cleaned():
    assert parse_plan('{"queries": ["a", " ", 3, "b", "c", "d"]}').queries == ("a", "b", "c")


def test_plan_uses_the_request_model_at_temperature_zero():
    synth = _Synth(GOOD)
    plan_diary_query(synth, "the Great Fire", "qwen-test")
    _, kwargs = synth.calls[0]
    assert kwargs["model"] == "qwen-test" and kwargs["temperature"] == 0.0


def test_a_failing_model_never_raises():
    assert plan_diary_query(_Synth(exc=RuntimeError("down")), "x") == DiaryPlan()
