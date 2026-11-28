import pytest

from tallerbot.domain.enums import Urgency, max_urgency

ORDERED = [Urgency.LOW, Urgency.MEDIUM, Urgency.HIGH, Urgency.CRITICAL]


def test_urgency_order_is_by_severity_not_alphabetical() -> None:
    assert Urgency.LOW < Urgency.MEDIUM < Urgency.HIGH < Urgency.CRITICAL
    assert not Urgency.HIGH < Urgency.LOW
    assert sorted(Urgency, reverse=True) == ORDERED[::-1]


def test_urgency_is_still_a_str() -> None:
    assert Urgency.HIGH == "high"
    assert Urgency("critical") is Urgency.CRITICAL


def test_urgency_rejects_comparison_with_plain_strings() -> None:
    with pytest.raises(TypeError):
        _ = Urgency.HIGH < "low"


@pytest.mark.parametrize("model", ORDERED)
@pytest.mark.parametrize("rules", ORDERED)
def test_max_urgency_never_lowers(model: Urgency, rules: Urgency) -> None:
    result = max_urgency(model, rules)
    assert result >= model
    assert result >= rules
    assert result in (model, rules)
