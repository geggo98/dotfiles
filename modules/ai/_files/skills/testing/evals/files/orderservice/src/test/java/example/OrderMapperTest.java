package example;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;

class OrderMapperTest {
  private final OrderMapper mapper = new OrderMapper();

  @Test
  void mapsSingleItem() {
    assertEquals("A-1:2", mapper.toLine("A-1", 2));
  }

  @Test
  void mapsZeroQuantity() {
    assertEquals("A-1:0", mapper.toLine("A-1", 0));
  }

  @Disabled
  @Test
  void mapsNegativeQuantity() {
    assertEquals("A-1:-1", mapper.toLine("A-1", -1));
  }

  @Disabled
  @Test
  void mapsEmptyId() {
    assertEquals(":1", mapper.toLine("", 1));
  }

  @Test
  void mapsLargeQuantity() {
    assertEquals("A-1:1000000", mapper.toLine("A-1", 1000000));
  }
}
