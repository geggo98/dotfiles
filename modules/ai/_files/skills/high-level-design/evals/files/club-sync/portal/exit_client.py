import requests

ADMIN = "https://admin.example.com"


def report_exit(member_id: str, exit_date: str) -> None:
    r = requests.patch(
        f"{ADMIN}/members/{member_id}/membership",
        json={"status": "left", "exitDate": exit_date},
        timeout=5,
    )
    r.raise_for_status()
