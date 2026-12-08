package com.example.billing;

import java.nio.file.Path;
import java.util.List;

public class BillingApp {

    public static void main(String[] args) throws Exception {
        Path input = Path.of(args.length > 0 ? args[0] : "orders-sample.csv");
        List<Order> orders = OrderReader.read(input);
        InvoiceMapper mapper = new InvoiceMapper(TaxTable.defaults());
        List<Invoice> invoices = mapper.mapAll(orders);
        System.out.println("Mapped " + invoices.size() + " invoices");
    }
}
