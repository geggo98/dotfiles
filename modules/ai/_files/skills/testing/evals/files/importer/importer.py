import json
from dataclasses import dataclass
from datetime import date


@dataclass
class Customer:
    id: str
    name: str
    email: str
    iban: str
    birthdate: date
    order_total_cents: int


def import_customer(raw: str) -> Customer:
    data = json.loads(raw)
    try:
        birthdate = date.fromisoformat(data["birthdate"])
    except ValueError:
        raise ValueError(f"customer {data['customerId']}: illegal birthdate")
    return Customer(
        id=data["customerId"],
        name=data["name"],
        email=data["email"],
        iban=data["iban"],
        birthdate=birthdate,
        order_total_cents=sum(round(o["total"] * 100) for o in data["orders"]),
    )
