package com.example.orders;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    // Example: GET http://localhost:8080/api/orders/ORD-42
    @GetMapping("/api/orders/{id}")
    public OrderDto get(@PathVariable String id) {
        return orders.find(id);
    }
}
