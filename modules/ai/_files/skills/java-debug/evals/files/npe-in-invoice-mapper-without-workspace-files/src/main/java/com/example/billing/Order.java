package com.example.billing;

import java.util.List;

public class Order {

    private final String id;
    private final Customer customer;
    private final Address shippingAddress;
    private final List<OrderLine> lines;

    public Order(String id, Customer customer, Address shippingAddress, List<OrderLine> lines) {
        this.id = id;
        this.customer = customer;
        this.shippingAddress = shippingAddress;
        this.lines = lines;
    }

    public String getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    /** Null for orders without physical delivery. */
    public Address getShippingAddress() {
        return shippingAddress;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
