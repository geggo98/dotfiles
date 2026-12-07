package example;

public class OrderMapper {
  public String toLine(String id, int quantity) {
    return id + ":" + quantity;
  }
}
