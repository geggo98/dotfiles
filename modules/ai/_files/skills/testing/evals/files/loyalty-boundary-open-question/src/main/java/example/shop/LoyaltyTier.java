package example.shop;

import java.math.BigDecimal;

public final class LoyaltyTier {

  public enum Tier { BASIC, GOLD }

  private LoyaltyTier() {}

  /** Tier by yearly spend; employees are always Gold. */
  public static Tier of(BigDecimal yearlySpendEur, boolean employee) {
    if (employee || yearlySpendEur.compareTo(new BigDecimal("1000")) > 0) {
      return Tier.GOLD;
    }
    return Tier.BASIC;
  }
}
