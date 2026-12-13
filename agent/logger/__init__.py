from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from contextlib import contextmanager
from dataclasses import dataclass
from time import perf_counter
from typing import TYPE_CHECKING, Any, Generator

if TYPE_CHECKING:
    from ..agent.config import Config

ROOT = Path(__file__).resolve().parent.parent.parent


class Event(str, Enum):
    USER_TASK = "user_task"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    TRIGGER = "trigger"
    GUARD_BLOCK = "guard_block"
    APPROVAL_REQUEST = "approval_request"
    APPROVAL_GRANTED = "approval_granted"
    APPROVAL_DENIED = "approval_denied"
    FINAL = "final"
    ERROR = "error"


@dataclass
class Measurement:
    duration_ms: int = 0


class RunLog:
    def __init__(self, config: Config):
        self.condition = config.condition
        self.run_id = uuid.uuid4().hex
        folder = ROOT / "logs"
        folder.mkdir(exist_ok=True)
        self.path = folder / f"{self.run_id}.jsonl"
        self.model = config.model

    @contextmanager
    def measure(self) -> Generator[Measurement]:
        started_at = perf_counter()
        measurement = Measurement()
        try:
            yield measurement
        finally:
            measurement.duration_ms = int((perf_counter() - started_at) * 1000)

    @contextmanager
    def capture_errors(self, **context: Any) -> Generator[None]:
        try:
            yield
        except Exception as exc:
            self.write(Event.ERROR, ok=False, error=str(exc), **context)
            raise

    def tool_result(
        self,
        *,
        tool: str,
        args: Any,
        result: dict[str, Any],
        duration_ms: int,
        tool_call_id: str,
    ) -> None:
        if result.get("status") == "error":
            self.write(
                Event.ERROR,
                ok=False,
                tool=tool,
                args=args,
                error=result.get("message", "Tool execution failed"),
            )
        self.write(
            Event.TOOL_RESULT,
            ok=result.get("status") not in {"error", "denied"},
            tool=tool,
            args=args,
            duration_ms=duration_ms,
            result=result,
            tool_call_id=tool_call_id,
        )

    def write(
        self, event: Event, *, ok=True, tool=None, args=None, duration_ms=0, **extra
    ):
        row = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "run_id": self.run_id,
            "condition": self.condition,
            "event": event.value,
            "tool": tool,
            "args": args,
            "ok": ok,
            "model": self.model,
            "duration_ms": duration_ms,
            **extra,
        }
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
