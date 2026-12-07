import static org.junit.jupiter.api.Assertions.assertNull;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class CacheTest {
  private final Cache cache = new Cache();

  @Test
  void cacheExpires() throws Exception {
    cache.put("k", "v", Duration.ofSeconds(1));
    Thread.sleep(1100);
    assertNull(cache.get("k"));
  }
}
