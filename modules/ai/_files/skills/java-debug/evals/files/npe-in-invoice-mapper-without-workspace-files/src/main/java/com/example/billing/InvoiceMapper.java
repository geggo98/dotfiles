package com.example.billing;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

/**
 * Maps orders to invoices for the monthly billing run.
 * Not thread-safe; create one per billing run.
 */
public class InvoiceMapper {

    private final TaxTable taxTable;

    public InvoiceMapper(TaxTable taxTable) {
        this.taxTable = taxTable;
    }

    public List<Invoice> mapAll(List<Order> orders) {
        List<Invoice> invoices = new ArrayList<>();
        for (Order order : orders) {
            invoices.add(map(order));
        }
        return invoices;
    }

    public Invoice map(Order order) {
        Invoice invoice = new Invoice();
        invoice.setOrderId(order.getId());
        invoice.setCustomerName(order.getCustomer().getName());

        BigDecimal net = BigDecimal.ZERO;
        for (OrderLine line : order.getLines()) {
            net = net.add(line.getUnitPrice().multiply(BigDecimal.valueOf(line.getQuantity())));
        }
        invoice.setNetAmount(net);

        String country = resolveCountry(order);
        invoice.setTaxRate(taxTable.rateFor(country));
        invoice.setGrossAmount(net.add(net.multiply(invoice.getTaxRate())));

        invoice.setBillingAddress(formatAddress(order));
        return invoice;
    }

    private String resolveCountry(Order order) {
        if (order.getShippingAddress() != null) {
            return order.getShippingAddress().getCountryCode();
        }
        return order.getCustomer().getDefaultCountry();
    }

    private String formatAddress(Order order) {
        Address billing = order.getCustomer().getBillingAddress();
        StringBuilder sb = new StringBuilder();
        sb.append(billing.getStreet()).append('\n');
        sb.append(billing.getPostalCode()).append(' ').append(billing.getCity()).append('\n');
        sb.append(billing.getCountryCode().toUpperCase());
        return sb.toString();
    }
}
