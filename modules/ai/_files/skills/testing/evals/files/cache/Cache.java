import java.time.Duration;
import java.util.HashMap;
import java.util.Map;

class Cache {
  private record Entry(String value, long expiresAtMillis) {}

  private final Map<String, Entry> entries = new HashMap<>();

  void put(String key, String value, Duration ttl) {
    entries.put(key, new Entry(value, System.currentTimeMillis() + ttl.toMillis()));
  }

  String get(String key) {
    Entry e = entries.get(key);
    if (e == null || System.currentTimeMillis() >= e.expiresAtMillis()) {
      entries.remove(key);
      return null;
    }
    return e.value();
  }
}
