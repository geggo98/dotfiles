# example-shipping: shipping-cost service, overview

| Package | What it does |
|---|---|
| `com.example.shipping.pricing` | Computes the shipping cost from weight, zone and service level. Holds the surcharge rule below. |
| `com.example.shipping.carrier` | REST client for the carrier's rate API at `https://rates.carrier.example.com`, maps JSON to domain objects. |
| `com.example.shipping.config` | Spring `@Configuration` classes: bean wiring, HTTP client setup, properties binding. |
| `com.example.shipping.App` | `main` class, starts Spring Boot. |

Surcharge rule in `pricing/SurchargeRule.java`:

```java
boolean bulkySurcharge(int weightKg, boolean isExpress) {
    if (weightKg > 20 && !isExpress) {
        return true;
    }
    return false;
}
```

Current CI output: `JaCoCo: 91 %` (taken from the badge on the README).
