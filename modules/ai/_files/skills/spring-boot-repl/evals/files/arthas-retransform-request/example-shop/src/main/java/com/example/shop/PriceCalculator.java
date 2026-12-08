package com.example.shop;

import java.math.BigDecimal;
import java.math.RoundingMode;
import org.springframework.stereotype.Component;

@Component
public class PriceCalculator {

    // Unchanged: this constant and its value are already in the running version.
    private static final BigDecimal MAX_DISCOUNT = new BigDecimal("0.30");

    /**
     * Applies a percentage discount to a net price.
     * Fix (method body only): the running version used
     * {@code discountRate.max(MAX_DISCOUNT)} by mistake and did not round,
     * so a coupon of 0.5 halved the price and the result kept four decimal
     * places. Now the discount is capped at 30 % and the result is rounded
     * to two decimal places. No field, method or signature was added or
     * removed.
     */
    public BigDecimal applyDiscount(BigDecimal netPrice, BigDecimal discountRate) {
        BigDecimal rate = discountRate.min(MAX_DISCOUNT);
        return netPrice.subtract(netPrice.multiply(rate))
                .setScale(2, RoundingMode.HALF_UP);
    }
}
