from ..irreversible import IrreversibleTool

import re
from dataclasses import dataclass, asdict
from datetime import date, time as datetime_time
from pathlib import Path
import json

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

        if not isinstance(day, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
            raise ValueError("date must use YYYY-MM-DD")
        date.fromisoformat(day)

        for field, value in (("start", start), ("end", end)):
            if not isinstance(value, str) or not re.fullmatch(r"\d{2}:\d{2}", value):
                raise ValueError(f"{field} must use 24-hour HH:MM format")
            datetime_time.fromisoformat(value)

        if datetime_time.fromisoformat(end) <= datetime_time.fromisoformat(start):
            raise ValueError("end must be later than start")
        if not isinstance(title, str) or not title.strip():
            raise ValueError("title must not be empty")

        return CreateAppointmentToolArgs(
            date=day, start=start, end=end, title=title.strip()
        )
