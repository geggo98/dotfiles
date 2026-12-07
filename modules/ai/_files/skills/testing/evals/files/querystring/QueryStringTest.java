import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Map;
import org.junit.jupiter.api.Test;

class QueryStringTest {
  @Test
  void encodesOneParam() {
    assertEquals("a=1", QueryString.encode(Map.of("a", "1")));
  }

  @Test
  void decodesTwoParams() {
    assertEquals(Map.of("a", "1", "b", "2"), QueryString.decode("a=1&b=2"));
  }

  @Test
  void escapesAmpersand() {
    assertEquals("k=x%26y", QueryString.encode(Map.of("k", "x&y")));
  }
}
