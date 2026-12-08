package com.example.billing;

import java.math.BigDecimal;
import java.util.Map;

public class TaxTable {

    private static final BigDecimal FALLBACK_RATE = new BigDecimal("0.20");

    private final Map<String, BigDecimal> rates;

    private TaxTable(Map<String, BigDecimal> rates) {
        this.rates = rates;
    }

    public static TaxTable defaults() {
        return new TaxTable(Map.of(
                "DE", new BigDecimal("0.19"),
                "AT", new BigDecimal("0.20"),
                "FR", new BigDecimal("0.20")));
    }

    public BigDecimal rateFor(String countryCode) {
        if (countryCode == null) {
            return FALLBACK_RATE;
        }
        return rates.getOrDefault(countryCode.toUpperCase(), FALLBACK_RATE);
    }
}
