package com.example.billing;

public class Customer {

    private final String name;
    private final String defaultCountry;
    private final Address billingAddress;

    public Customer(String name, String defaultCountry, Address billingAddress) {
        this.name = name;
        this.defaultCountry = defaultCountry;
        this.billingAddress = billingAddress;
    }

    public String getName() {
        return name;
    }

    public String getDefaultCountry() {
        return defaultCountry;
    }

    public Address getBillingAddress() {
        return billingAddress;
    }
}
