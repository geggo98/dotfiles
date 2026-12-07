package com.example.alerts;

import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class PaymentClient {

    private static final Logger log = LoggerFactory.getLogger(PaymentClient.class);

    public void charge(String orderId) {
        try {
            send(orderId);
        } catch (IOException ex) {
            log.error("Payment call failed", ex);
        }
    }

    private void send(String orderId) throws IOException {
        throw new IOException("Connection refused");
    }
}
