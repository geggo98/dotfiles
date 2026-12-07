import static org.junit.jupiter.api.Assertions.assertTrue;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingCalculatorTest {
  private final ShippingCalculator calculator = new ShippingCalculator();

  @Test
  void shipsFreeFrom50Euro() {
    assertTrue(calculator.isFree(new BigDecimal("50.00")), "50.00 EUR must ship free");
  }
}
