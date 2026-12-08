package com.example.billing;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

/**
 * Reads orders from a semicolon-separated file with a header line, one order line per row.
 * Columns: orderId;customer;street;postalCode;city;billingCountry;defaultCountry;shippingCountry;unitPrice;quantity
 * An empty field is read as null. An empty shippingCountry means: no shipping address.
 */
public final class OrderReader {

    private OrderReader() {
    }

    public static List<Order> read(Path file) throws IOException {
        List<Order> orders = new ArrayList<>();
        List<String> rows = Files.readAllLines(file);
        for (String row : rows.subList(1, rows.size())) {
            if (row.isBlank()) {
                continue;
            }
            String[] f = row.split(";", -1);
            Address billing = new Address(f[2], f[3], f[4], emptyToNull(f[5]));
            Customer customer = new Customer(f[1], emptyToNull(f[6]), billing);
            String shippingCountry = emptyToNull(f[7]);
            Address shipping = shippingCountry == null
                    ? null
                    : new Address(f[2], f[3], f[4], shippingCountry);
            OrderLine line = new OrderLine(new BigDecimal(f[8]), Integer.parseInt(f[9]));
            orders.add(new Order(f[0], customer, shipping, List.of(line)));
        }
        return orders;
    }

    private static String emptyToNull(String value) {
        return value == null || value.isEmpty() ? null : value;
    }
}
