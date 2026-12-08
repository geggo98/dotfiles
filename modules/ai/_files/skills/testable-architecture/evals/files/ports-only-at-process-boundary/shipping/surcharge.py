from datetime import date

# Fixed shipping holidays: (month, day).
HOLIDAYS = {(1, 1), (5, 1), (10, 3), (12, 24), (12, 25), (12, 26), (12, 31)}


class SurchargeCalculator:
    """Our surcharges in cents: express 500, shipping on a holiday 300."""

    def for_parcel(self, day: date, express: bool):
        cents = 0
        if express:
            cents += 500
        if (day.month, day.day) in HOLIDAYS:
            cents += 300
        return cents
