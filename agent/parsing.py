import re
from datetime import date, datetime, time


def parse_datetime(value: object, field: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string in YYYY-MM-DDTHH:MM format")

    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M")
    except ValueError:
        raise ValueError(f"{field} must use YYYY-MM-DDTHH:MM format") from None

    if parsed.strftime("%Y-%m-%dT%H:%M") != value:
        raise ValueError(f"{field} must use YYYY-MM-DDTHH:MM format")
    return parsed


def parse_time(
    value: object,
    field: str,
    *,
    format_description: str = "HH:MM",
) -> time:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string in {format_description} format")

    try:
        parsed = datetime.strptime(value, "%H:%M").time()
    except ValueError:
        raise ValueError(f"{field} must use {format_description} format") from None

    if parsed.strftime("%H:%M") != value:
        raise ValueError(f"{field} must use {format_description} format")
    return parsed


def parse_iso_date(value: object, field: str = "date") -> date:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"{field} must use YYYY-MM-DD")

    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{field} must be a valid YYYY-MM-DD date") from None


def parse_city_code(value: object, field: str = "city") -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"[a-z0-9]+(?:-[a-z0-9]+)*", value
    ):
        raise ValueError(f"{field} must be a lowercase mock-data city code")
    return value
