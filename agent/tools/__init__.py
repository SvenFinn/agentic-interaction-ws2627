from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Generic, TypeVar
from openai.types.chat import ChatCompletionToolUnionParam

from ..logger import Event
from .. import Middleware
from ..agent.config import Config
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
        return tool.execute(
            args,
            condition=self.config.condition,
            middleware=self.middleware,
            auto_approve=self.config.auto_approve,
        )

    def _error_result(self, message: str) -> dict[str, str]:
        self.log.write(Event.TOOL_RESULT, ok=False, error=message)
        return {"status": "error", "message": message}
