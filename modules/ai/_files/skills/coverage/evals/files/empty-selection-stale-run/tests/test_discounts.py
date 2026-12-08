from pricing.discounts import discount_rate, discount_tier


def test_discount_tier_gold_for_member_at_500():
    assert discount_tier(500, True) == "gold"


def test_discount_tier_silver_for_non_member_at_200():
    assert discount_tier(200, False) == "silver"


def test_discount_tier_none_below_200_for_non_member():
    assert discount_tier(199.99, False) == "none"
    assert discount_rate("none") == 0.0
