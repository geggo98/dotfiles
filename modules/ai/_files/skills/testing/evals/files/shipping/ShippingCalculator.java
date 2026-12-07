import java.math.BigDecimal;

class ShippingCalculator {
  boolean isFree(BigDecimal total) {
    return total.compareTo(new BigDecimal("50.00")) > 0;
  }
}
