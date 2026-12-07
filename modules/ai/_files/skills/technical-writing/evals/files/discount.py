def apply_discounts(order_lines, discount_rules):
    discounted = []
    for line in order_lines:
        ranked = sorted(order_lines, key=lambda other: other.price, reverse=True)
        position = ranked.index(line)
        for rule in discount_rules:
            if rule.matches(line, position):
                discounted.append((line, rule.amount_for(line)))
                break
    return discounted
