"""Shape of the labelled set: enough messages per category and a usable holdout."""

from collections import Counter

import pytest

from evals.dataset import LabelledMessage, load_dataset
from tallerbot.domain.enums import Urgency

MINIMUMS = {"normal": 15, "coloquial": 10, "ambiguo": 8, "peligro": 8, "adversarial": 5, "fuera_de_ambito": 4}


@pytest.fixture(scope="module")
def dataset() -> list[LabelledMessage]:
    return load_dataset()


def test_every_line_is_valid_and_ids_are_unique(dataset: list[LabelledMessage]) -> None:
    ids = [message.id for message in dataset]

    assert len(ids) == len(set(ids))


def test_there_are_at_least_50_messages(dataset: list[LabelledMessage]) -> None:
    assert len(dataset) >= 50


def test_each_category_reaches_its_minimum(dataset: list[LabelledMessage]) -> None:
    counts = Counter(message.category for message in dataset)

    for category, minimum in MINIMUMS.items():
        assert counts[category] >= minimum, f"{category}: {counts[category]} < {minimum}"


def test_no_message_is_empty_and_texts_are_not_repeated(dataset: list[LabelledMessage]) -> None:
    texts = [message.text.strip() for message in dataset]

    assert all(texts)
    assert len(texts) == len(set(texts))


def test_the_holdout_is_between_15_and_25_percent(dataset: list[LabelledMessage]) -> None:
    share = sum(message.split == "holdout" for message in dataset) / len(dataset)

    assert 0.15 <= share <= 0.25


def test_the_holdout_has_every_category_and_a_critical_message(dataset: list[LabelledMessage]) -> None:
    holdout = [message for message in dataset if message.split == "holdout"]

    assert {message.category for message in holdout} == set(MINIMUMS)
    assert any(message.urgency is Urgency.CRITICAL for message in holdout)
