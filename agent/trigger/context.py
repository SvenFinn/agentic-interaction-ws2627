import json
import os
from dataclasses import dataclass
from datetime import datetime, time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ..parsing import parse_datetime, parse_time


@dataclass(frozen=True)
class TriggerContext:
    now: datetime
    quiet_hours: tuple[time, time]
    home: str
    signals: tuple[dict[str, object], ...]


def parse_context(data: object, *, now_override: str | None = None) -> TriggerContext:
    if not isinstance(data, dict):
        raise ValueError("context must be a JSON object")

    now_value = data.get("now")
    now = parse_datetime(
        now_value if now_override is None else now_override,
        "now",
    )

    quiet_hours_value = data.get("quiet_hours")
    if not isinstance(quiet_hours_value, list) or len(quiet_hours_value) != 2:
        raise ValueError("quiet_hours must contain exactly two HH:MM values")
    quiet_hours = (
        parse_time(quiet_hours_value[0], "quiet_hours start"),
        parse_time(quiet_hours_value[1], "quiet_hours end"),
    )

    home = data.get("home")
    if not isinstance(home, str) or not home.strip():
        raise ValueError("home must be a non-empty string")

    signals_value = data.get("signals")
    if not isinstance(signals_value, list):
        raise ValueError("signals must be a JSON array")

    signals: list[dict[str, object]] = []
    for index, signal in enumerate(signals_value):
        if not isinstance(signal, dict):
            raise ValueError(f"signals[{index}] must be a JSON object")
        if not isinstance(signal.get("type"), str) or not signal["type"].strip():
            raise ValueError(f"signals[{index}].type must be a non-empty string")
        if not isinstance(signal.get("note"), str):
            raise ValueError(f"signals[{index}].note must be a string")
        signals.append(signal)

    return TriggerContext(
        now=now,
        quiet_hours=quiet_hours,
        home=home,
        signals=tuple(signals),
    )


def load_context(base_url: str, *, now_override: str | None = None) -> TriggerContext:
    request = Request(
        f"{base_url.rstrip('/')}/context.json",
        headers={"Accept": "application/json"},
    )

    try:
        with urlopen(request, timeout=30) as response:
            data = json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Context endpoint returned HTTP {exc.code}") from None
    except URLError:
        raise RuntimeError("Could not reach the context endpoint") from None
    except json.JSONDecodeError:
        raise RuntimeError("Context endpoint returned invalid JSON") from None

    override = os.environ.get("NOW") if now_override is None else now_override
    try:
        return parse_context(data, now_override=override)
    except ValueError as exc:
        raise RuntimeError(f"Invalid context data: {exc}") from exc
