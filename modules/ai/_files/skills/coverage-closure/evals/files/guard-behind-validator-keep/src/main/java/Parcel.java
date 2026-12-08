public final class Parcel {
    private final double weightKg;

    public Parcel(double weightKg) {
        if (weightKg <= 0 || weightKg > 30) {
            throw new IllegalArgumentException("weight must be above 0 and at most 30 kg");
        }
        this.weightKg = weightKg;
    }

    public double weightKg() {
        return weightKg;
    }
}
