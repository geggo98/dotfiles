import java.time.Clock;
import java.time.Instant;

class PromoWindow {
  static final Instant START = Instant.parse("2027-02-08T21:30:00Z");
  static final Instant END = Instant.parse("2027-02-16T23:30:00Z");
  private final Clock clock;

  PromoWindow(Clock clock) { this.clock = clock; }

  boolean isActive() {
    Instant now = clock.instant();
    return !now.isBefore(START) && now.isBefore(END);
  }
}
