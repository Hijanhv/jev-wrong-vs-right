"""Checks the code around Jev without calling Jev.

The real SDK builds every request here. Only the network is fake, so these tests
say nothing about how accurate Jev is.
"""

import json
import sys
from datetime import date
from pathlib import Path

import httpx2
import pytest
from typesafe_sdk import TypeSafeClient

sys.path.insert(0, str(Path(__file__).parent.parent))

import run  # noqa: E402
from experiments import EXPERIMENTS, FRUIT, MONTHS, RETURNS, TEAMS, YEARS  # noqa: E402

BY_NAME = {experiment.name: experiment for experiment in EXPERIMENTS}


def fake_client(answer, seen=None):
    """`answer(name, question, state)` gives a probability or {option: probability}."""

    def reply(request):
        body = json.loads(request.content)
        if seen is not None:
            seen.append(body)
        answers = {}
        for name, question in body["questions"].items():
            value = answer(name, question, body["state"])
            if question["type"] == "noul":
                answers[name] = {"type": "noul", "noul": float(value)}
            else:
                odds = {option: float(value.get(option, 0)) for option in question["criteria"]}
                best = max(odds, key=odds.get)
                answers[name] = {
                    "type": "choice",
                    "choice": best,
                    "confidence": odds[best],
                    "probabilities": odds,
                }
        usage = {"input_tokens": 1, "output_tokens": 1}
        return httpx2.Response(200, json={"model": "fake", "answers": answers, "usage": usage})

    return TypeSafeClient(
        api_key="test", model="fake", transport=httpx2.MockTransport(reply), compression=False
    )


def first_option(name, question, state):
    return 0.9 if question["type"] == "noul" else {next(iter(question["criteria"])): 1}


@pytest.mark.parametrize("experiment", EXPERIMENTS, ids=lambda e: e.name)
@pytest.mark.parametrize("way", ["wrong", "right"])
def test_every_case_makes_a_valid_request(experiment, way):
    seen = []
    with fake_client(first_option, seen) as client:
        for state, expected in experiment.cases:
            got = getattr(experiment, way)(client, state)
            assert got is None or type(got) is type(expected)
    assert len(seen) == len(experiment.cases), "both ways should cost one request per case"


@pytest.mark.parametrize("experiment", EXPERIMENTS, ids=lambda e: e.name)
def test_cases_are_a_fair_mix(experiment):
    states = [str(state) for state, _ in experiment.cases]
    labels = [expected for _, expected in experiment.cases]
    assert len(states) == len(set(states)) == 10
    if set(labels) == {True, False}:
        assert labels.count(True) == 5


def test_date_labels_match_the_calendar():
    def parse(text):
        words = text.replace(",", "").split()
        month = next(word for word in words if word in MONTHS)
        numbers = [int(word) for word in words if word.isdigit()]
        return date(max(numbers), MONTHS.index(month) + 1, min(numbers))

    for (bought, returned), expected in RETURNS:
        assert parse(returned).year in YEARS
        assert (0 <= (parse(returned) - parse(bought)).days <= 30) is expected


def test_dates_are_right_when_the_parts_are_read_correctly():
    def read_parts(name, question, state):
        field, part = name.rsplit("_", 1)
        words = state[field].replace(",", "").split()
        numbers = sorted(int(word) for word in words if word.isdigit())
        month = next(word for word in words if word in MONTHS)
        return {{"day": str(numbers[0]), "month": month, "year": str(numbers[1])}[part]: 1}

    with fake_client(read_parts) as client:
        for state, expected in RETURNS:
            assert BY_NAME["dates"].right(client, state) is expected


def test_an_impossible_date_is_no_answer():
    def february_31(name, question, state):
        part = name.rsplit("_", 1)[1]
        return {{"day": "31", "month": "February", "year": "2026"}[part]: 1}

    with fake_client(february_31) as client:
        assert BY_NAME["dates"].right(client, RETURNS[0][0]) is None


def test_counting_adds_up_in_code():
    not_fruit = set(
        "chair lamp table river cloud hammer pencil sofa window engine carpet bottle shoe brick "
        "train blanket road clock spoon door ladder mirror ticket paper button mug rope".split()
    )

    def is_fruit(name, question, state):
        return state["items"][int(name.split("_")[1])] not in not_fruit

    with fake_client(is_fruit) as client:
        for state, expected in FRUIT:
            assert BY_NAME["counting"].right(client, state) == expected


def test_asking_both_ways_cancels_a_lean_to_the_first_option():
    def leans_first(name, question, state):
        odds = dict.fromkeys(TEAMS, 0.1) | {"billing": 0.4}
        odds[next(iter(question["criteria"]))] += 0.35
        return odds

    with fake_client(leans_first) as client:
        assert BY_NAME["option order"].wrong(client, "refund please") == "account"
        assert BY_NAME["option order"].right(client, "refund please") == "billing"


def test_run_saves_scores_and_misses(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TYPESAFE_API_KEY", "test")
    monkeypatch.setattr(run, "TypeSafeClient", lambda model: fake_client(first_option))
    monkeypatch.setattr(sys, "argv", ["run.py"])
    assert run.main() == 0
    saved = json.loads((tmp_path / "results" / f"{run.MODEL}.json").read_text())
    assert set(saved["results"]) == set(BY_NAME)
    for row in saved["results"].values():
        for way in ("wrong", "right"):
            assert row[way] + len(row["misses"][way]) == row["cases"]


def test_run_needs_a_key(monkeypatch, capsys):
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    monkeypatch.setattr(sys, "argv", ["run.py"])
    assert run.main() == 1
    assert "TYPESAFE_API_KEY" in capsys.readouterr().err
