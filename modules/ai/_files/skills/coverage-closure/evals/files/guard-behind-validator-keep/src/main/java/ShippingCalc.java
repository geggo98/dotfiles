public class ShippingCalc {
    private static final long BASE_CENTS = 490;
    private static final long PER_KG_CENTS = 120;

    public long quote(Parcel p) {
        return price(p.weightKg());
    }

    private long price(double weightKg) {
        if (weightKg > 1000) {
            throw new IllegalStateException("weight out of range: " + weightKg);
        }
        return BASE_CENTS + Math.round(Math.ceil(weightKg) * PER_KG_CENTS);
    }
}
