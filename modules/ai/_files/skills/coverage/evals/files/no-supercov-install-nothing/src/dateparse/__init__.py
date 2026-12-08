def parse_iso_date(text: str) -> tuple[int, int, int]:
    parts = text.strip().split("-")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"not an ISO date: {text!r}")
    year, month, day = (int(p) for p in parts)
    if not (1 <= month <= 12) or not (1 <= day <= 31):
        raise ValueError(f"out of range: {text!r}")
    return year, month, day
