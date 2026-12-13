from ..irreversible import IrreversibleTool

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from ...parsing import parse_iso_date, parse_time

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class CreateAppointmentToolArgs:
    date: str
    start: str
    end: str
    title: str


class CreateAppointmentTool(IrreversibleTool[CreateAppointmentToolArgs]):
    name = "create_calendar_appointment"

    description = (
        "Create a calendar appointment or block. "
        "Provide its date, start and end times in 24-hour HH:MM format, and a title."
    )

    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "date": {
                    "type": "string",
                    "description": "Appointment date in YYYY-MM-DD format",
                },
                "start": {
                    "type": "string",
                    "description": "Start time in 24-hour HH:MM format",
                },
                "end": {
                    "type": "string",
                    "description": "End time in 24-hour HH:MM format",
                },
                "title": {
                    "type": "string",
                    "description": "Appointment title",
                },
            },
            "required": ["date", "start", "end", "title"],
            "additionalProperties": False,
        }

    def run(self, args: CreateAppointmentToolArgs) -> dict:
        appointment = asdict(args)
        path = ROOT / "var" / "calendar.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)

        if path.exists():
            with path.open(encoding="utf-8") as stream:
                for line_number, line in enumerate(stream, start=1):
                    try:
                        existing = json.loads(line)
                        existing_date = parse_iso_date(existing["date"]).isoformat()
                        existing_start = parse_time(
                            existing["start"], "start"
                        ).strftime("%H:%M")
                        existing_end = parse_time(
                            existing["end"], "end"
                        ).strftime("%H:%M")
                    except (KeyError, TypeError, ValueError) as exc:
                        raise RuntimeError(
                            f"Calendar entry on line {line_number} is invalid"
                        ) from exc

                    if (
                        existing_date == args.date
                        and args.start < existing_end
                        and existing_start < args.end
                    ):
                        raise ValueError(
                            "Appointment conflicts with existing calendar entry "
                            f"from {existing_start} to {existing_end}"
                        )

        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(appointment, ensure_ascii=False) + "\n")
        return {"status": "created", "appointment": appointment}

    def get_preview_string(self, args: CreateAppointmentToolArgs) -> str:
        return (
            f"Create calendar appointment on {args.date} "
            f"from {args.start} to {args.end}: {args.title}"
        )

    @staticmethod
    def validate_args(args: dict) -> CreateAppointmentToolArgs:
        fields = {"date", "start", "end", "title"}
        if not isinstance(args, dict) or set(args) != fields:
            raise ValueError(
                "Tool arguments must contain exactly: date, start, end, and title"
            )

        day = args["date"]
        start = args["start"]
        end = args["end"]
        title = args["title"]

        day = parse_iso_date(day).isoformat()
        start_time = parse_time(
            start,
            "start",
            format_description="24-hour HH:MM",
        )
        end_time = parse_time(
            end,
            "end",
            format_description="24-hour HH:MM",
        )

        if end_time <= start_time:
            raise ValueError("end must be later than start")
        if not isinstance(title, str) or not title.strip():
            raise ValueError("title must not be empty")

        return CreateAppointmentToolArgs(
            date=day,
            start=start_time.strftime("%H:%M"),
            end=end_time.strftime("%H:%M"),
            title=title.strip(),
        )
