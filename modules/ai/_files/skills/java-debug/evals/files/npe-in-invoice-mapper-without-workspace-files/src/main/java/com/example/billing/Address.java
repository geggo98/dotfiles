package com.example.billing;

public class Address {

    private final String street;
    private final String postalCode;
    private final String city;
    private final String countryCode;

    public Address(String street, String postalCode, String city, String countryCode) {
        this.street = street;
        this.postalCode = postalCode;
        this.city = city;
        this.countryCode = countryCode;
    }

    public String getStreet() {
        return street;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public String getCity() {
        return city;
    }

    /** ISO 3166-1 alpha-2 code; null when the source record has none. */
    public String getCountryCode() {
        return countryCode;
    }
}
