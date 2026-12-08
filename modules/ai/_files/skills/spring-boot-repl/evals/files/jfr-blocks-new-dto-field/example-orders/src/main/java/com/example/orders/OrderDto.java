package com.example.orders;

import java.math.BigDecimal;

/** Response body of GET /api/orders/{id}. Serialised by the MVC ObjectMapper. */
public final class OrderDto {

    private final String id;
    private final String customerName;
    private final BigDecimal total;
    // NEW: added in the running session, recompiled into build/classes/java/main
    private String giftMessage;

    public OrderDto(String id, String customerName, BigDecimal total) {
        this.id = id;
        this.customerName = customerName;
        this.total = total;
    }

    public String getId() { return id; }

    public String getCustomerName() { return customerName; }

    public BigDecimal getTotal() { return total; }

    // NEW
    public String getGiftMessage() { return giftMessage; }

    // NEW
    public void setGiftMessage(String giftMessage) { this.giftMessage = giftMessage; }
}
