import java.net.URLDecoder;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.StringJoiner;

class QueryString {
  static String encode(Map<String, String> params) {
    StringJoiner out = new StringJoiner("&");
    for (Map.Entry<String, String> e : params.entrySet()) {
      out.add(URLEncoder.encode(e.getKey(), StandardCharsets.UTF_8)
          + "=" + URLEncoder.encode(e.getValue(), StandardCharsets.UTF_8));
    }
    return out.toString();
  }

  static Map<String, String> decode(String query) {
    Map<String, String> params = new LinkedHashMap<>();
    if (query.isEmpty()) return params;
    for (String pair : query.split("&")) {
      int eq = pair.indexOf('=');
      params.put(URLDecoder.decode(pair.substring(0, eq), StandardCharsets.UTF_8),
          URLDecoder.decode(pair.substring(eq + 1), StandardCharsets.UTF_8));
    }
    return params;
  }
}
