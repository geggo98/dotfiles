"""Tests that close coverage gaps in discounts.validate_percent (worked case 2 of classify-gaps.md)."""
import pytest

from discounts import discounted_price


# Coverage: discounts.validate_percent, decision
#   `not isinstance(percent, int) or percent < 0 or percent > 100`.
#   Criterion: MC/DC, unique-cause pairs against the all-false case 10:
#   10.0 -> first condition true; -1 -> second true; 101 -> third true.
#   coverage.py --branch sees only the whole line, so this list is the evidence.
# Oracle: SPEC.md, "Discount rules": percent must be an int from 0 to 100,
#   otherwise ValueError("percent must be 0..100").
@pytest.mark.parametrize("percent", [10.0, -1, 101])
def test_percent_outside_contract_is_rejected(percent):
    with pytest.raises(ValueError, match=r"percent must be 0\.\.100"):
        discounted_price(1000, percent)
