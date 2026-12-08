"""Exchange rates from the rates service."""

import requests

BASE_URL = "https://rates.example.com/v1"


class RatesUnavailable(Exception):
    pass


def fetch_rate(session: requests.Session, currency: str) -> float:
    """Rate of `currency` against EUR. See spec.md, section "Errors"."""
    url = f"{BASE_URL}/rates/{currency}"
    resp = session.get(url, timeout=5)
    if resp.status_code == 503:
        resp = session.get(url, timeout=5)
    if resp.status_code != 200:
        raise RatesUnavailable(f"{currency}: HTTP {resp.status_code}")
    return float(resp.json()["rate"])
