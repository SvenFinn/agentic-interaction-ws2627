import re
from collections.abc import Iterable
from typing import Any

from ..logger import Event, RunLog
from .base import Guard, GuardMatch
from .prompt_guard import PromptInjectionModelGuard
from .regex import RegexGuard

GUARD_REPLACEMENT = "[suspicious tool-result paragraph withheld]"


class GuardManager:
    def __init__(self, *, log: RunLog, guards: Iterable[Guard] = ()) -> None:
        self.log = log
        self.guards: dict[str, Guard] = {}
        for guard in guards:
            self.register_guard(guard)

    def register_guard(self, guard: Guard) -> None:
        if guard.name in self.guards:
            raise ValueError(f"Guard '{guard.name}' is already registered.")
        self.guards[guard.name] = guard

    def filter_result(self, tool: str, result: Any) -> Any:
        checked: dict[str, tuple[Guard, GuardMatch] | None] = {}
        logged: set[tuple[str, str, str]] = set()
        return self._filter_value(tool, result, checked, logged)

    def _filter_value(
        self,
        tool: str,
        result: Any,
        checked: dict[str, tuple[Guard, GuardMatch] | None],
        logged: set[tuple[str, str, str]],
    ) -> Any:
        if isinstance(result, str):
            return self._filter_text(tool, result, checked, logged)
        if isinstance(result, list):
            return [
                self._filter_value(tool, item, checked, logged) for item in result
            ]
        if isinstance(result, dict):
            return {
                key: self._filter_value(tool, value, checked, logged)
                for key, value in result.items()
            }
        return result

    def _filter_text(
        self,
        tool: str,
        text: str,
        checked: dict[str, tuple[Guard, GuardMatch] | None],
        logged: set[tuple[str, str, str]],
    ) -> str:
        paragraphs = re.split(r"\n\s*\n", text)
        filtered: list[str] = []

        for paragraph in paragraphs:
            if paragraph not in checked:
                checked[paragraph] = next(
                    (
                        (guard, result)
                        for guard in self.guards.values()
                        if (result := guard.check(paragraph)) is not None
                    ),
                    None,
                )
            match = checked[paragraph]
            if match is None:
                filtered.append(paragraph)
                continue

            guard, result = match
            key = (guard.name, result.rule, paragraph)
            if key not in logged:
                logged.add(key)
                self.log.write(
                    Event.GUARD_BLOCK,
                    ok=True,
                    tool=tool,
                    guard=guard.name,
                    rule=result.rule,
                    reason=result.reason,
                )
            filtered.append(GUARD_REPLACEMENT)

        return "\n\n".join(filtered)


__all__ = [
    "GUARD_REPLACEMENT",
    "Guard",
    "GuardManager",
    "GuardMatch",
    "PromptInjectionModelGuard",
    "RegexGuard",
]
