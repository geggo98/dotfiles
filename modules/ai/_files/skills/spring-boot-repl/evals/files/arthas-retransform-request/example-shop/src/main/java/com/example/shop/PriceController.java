package com.example.shop;

import java.math.BigDecimal;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PriceController {

    private final PriceCalculator calculator;
    private final CatalogService catalog;

    public PriceController(PriceCalculator calculator, CatalogService catalog) {
        this.calculator = calculator;
        this.catalog = catalog;
    }

    // Example: GET http://localhost:8080/api/prices/SKU-1001?discount=0.5
    @GetMapping("/api/prices/{sku}")
    public Map<String, Object> price(@PathVariable String sku,
                                     @RequestParam(defaultValue = "0") BigDecimal discount) {
        BigDecimal net = catalog.netPrice(sku);
        return Map.of("sku", sku, "net", net, "final", calculator.applyDiscount(net, discount));
    }
}
