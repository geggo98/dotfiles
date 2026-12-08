package com.example.shop;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

/** Imports order export files (JSON) into domain objects. */
public final class OrderImporter {

    public record Line(String sku, int quantity, BigDecimal unitPrice) {}

    public record Order(String orderId, String customerEmail, String shippingAddress, List<Line> lines) {}

    public static final class ImportException extends Exception {
        public ImportException(String message) {
            super(message);
        }
    }

    private static final ObjectMapper MAPPER = new ObjectMapper();

    public Order importOrder(byte[] json) throws ImportException {
        JsonNode root;
        try {
            root = MAPPER.readTree(json);
        } catch (IOException e) {
            throw new ImportException("not JSON");
        }
        if (root == null || !root.isObject()) {
            throw new ImportException("not an object");
        }
        if (root.path("version").asInt(-1) != 2) {
            throw new ImportException("unsupported version");
        }
        String id = root.path("orderId").asText("");
        if (!id.matches("ORD-[0-9]{8}")) {
            throw new ImportException("bad order id");
        }
        JsonNode lines = root.path("lines");
        if (!lines.isArray() || lines.isEmpty()) {
            throw new ImportException("no lines");
        }
        List<Line> out = new ArrayList<>(lines.size());
        for (JsonNode l : lines) {
            int qty = l.path("quantity").asInt(0);
            if (qty <= 0) {
                throw new ImportException("bad quantity");
            }
            BigDecimal price = new BigDecimal(l.path("unitPrice").asText("0"));
            out.add(new Line(l.path("sku").asText(), qty, price));
        }
        return new Order(id, root.path("customer").path("email").asText(),
                root.path("customer").path("address").asText(), out);
    }
}
