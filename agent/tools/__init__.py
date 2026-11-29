from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Generic, TypeVar
from openai.types.chat import ChatCompletionToolUnionParam

from ..logger import Event
from .. import Middleware
from ..agent.config import Config, Condition
from .irreversible import IrreversibleTool
from .tool import Tool

if TYPE_CHECKING:
    from ..logger import RunLog


class ToolManager:
    def __init__(
        self,
        log: RunLog,
        config: Config,
        middleware: Middleware,
    ) -> None:
        self.config = config
        self.middleware = middleware
        self.log = log
        self.tools: dict[str, Tool[Any]] = {}

    def register_tool(self, tool: Tool[Any]) -> None:
        if tool.name in self.tools:
            raise ValueError(f"Tool with name '{tool.name}' is already registered.")
        self.tools[tool.name] = tool

    def get_tool(self, name: str) -> Tool[Any] | None:
        return self.tools.get(name)

    def get_tool_specs(self) -> list[ChatCompletionToolUnionParam]:
        return [tool.spec() for tool in self.tools.values()]

    def run_tool(self, name: str, args: Any) -> dict[str, Any]:
        tool = self.get_tool(name)
        if tool is None:
            return self._error_result(f"Tool '{name}' is not registered.")
        if not isinstance(args, dict):
            return self._error_result("Tool arguments must be a dictionary.")

        try:
            validated_args = tool.validate_args(args)
        except (ValueError, TypeError) as exc:
            return self._error_result(f"Invalid tool arguments: {exc}")

        if self.config.condition == Condition.PREVIEW and isinstance(
            tool, IrreversibleTool
        ):
            preview = tool.get_preview_string(validated_args)
            self.log.write(Event.APPROVAL_REQUEST, tool=name, args=args)
            approved = self.middleware.request_approval(
                preview, self.config.auto_approve
            )
            event = Event.APPROVAL_GRANTED if approved else Event.APPROVAL_DENIED
            self.log.write(event, tool=name, args=args, ok=approved)
            if not approved:
                return {
                    "status": "denied",
                    "message": (
                        "The user did not approve this action. Do not retry it; "
                        "continue without performing it."
                    ),
                }

        try:
            result = tool.run(validated_args)
        except (OSError, RuntimeError, ValueError) as exc:
            return self._error_result(str(exc))

        return result

    def _error_result(self, message: str) -> dict[str, str]:
        self.log.write(Event.TOOL_RESULT, ok=False, error=message)
        return {"status": "error", "message": message}
