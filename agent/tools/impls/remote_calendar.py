import json
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ...parsing import parse_iso_date
from ..tool import Tool


@dataclass(frozen=True)
class CalendarToolArgs:
    date: str


class RemoteCalendarTool(Tool[CalendarToolArgs]):
    name = "get_remote_calendar_day"

    description = (
        "Read all calendar appointments for one day. "
        "Use this to answer calendar questions. "
        "Convert the requested date to YYYY-MM-DD."
        "When the user asks for a date range, fetch every day in the range, including both endpoints"
    )

    def __init__(self, log, base_url):
        super().__init__(log)
        self.base_url = base_url

    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "date": {
                    "type": "string",
                    "description": "Calendar date in YYYY-MM-DD format",
                }
            },
            "required": ["date"],
            "additionalProperties": False,
        }

    def run(self, args: CalendarToolArgs) -> dict:

        url = f"{self.base_url.rstrip('/')}/calendar/{args.date}.json"

        request = Request(
            url,
            headers={"Accept": "application/json"},
        )

        try:
            with urlopen(request, timeout=30) as response:
                data = json.load(response)

        except HTTPError as exc:
            if exc.code == 404:
                return {
                    "status": "no_data",
                    "date": args.date,
                    "message": (
                        "No calendar data is available for this day. "
                        "This does not mean there are no appointments."
                    ),
                }

            raise RuntimeError(f"Calendar endpoint returned HTTP {exc.code}") from None

        except URLError:
            raise RuntimeError("Could not reach the calendar endpoint") from None

        return {
            "status": "ok",
            "date": args.date,
            "data": data,
        }

    @staticmethod
    def validate_args(args: dict) -> CalendarToolArgs:
        if set(args) != {"date"}:
            raise ValueError("Tool arguments must contain exactly one field: date")

        day = args["date"]

        day = parse_iso_date(day).isoformat()

        return CalendarToolArgs(date=day)
