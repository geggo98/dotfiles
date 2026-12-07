from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Person:
    name: str
    address: str


@dataclass(frozen=True)
class Application:
    card_type: str  # "single" or "family"
    applicant: Person
    second_person: Optional[Person] = None


def is_eligible(application: Application) -> bool:
    if application.card_type == "single":
        return True
    if application.card_type == "family":
        return application.second_person is not None
    return False
