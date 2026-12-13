from __future__ import annotations

from typing import TYPE_CHECKING, Any
from openai.types.chat import ChatCompletionToolUnionParam

from ..logger import Event
from .. import Middleware
from .tool import Tool
from ..guards import Guard, GuardManager, PromptInjectionModelGuard, RegexGuard

if TYPE_CHECKING:
    from ..logger import RunLog
    from ..agent.config import Config


class ToolManager:
    def __init__(
        self,
        log: RunLog,
        config: Config,
        middleware: Middleware,
        guard_manager: GuardManager | None = None,
    ) -> None:
        self.config = config
        self.middleware = middleware
        self.log = log
        self.tools: dict[str, Tool[Any]] = {}
        self.guard_manager = guard_manager or self._default_guard_manager()

    def _default_guard_manager(self) -> GuardManager:
        guards: list[Guard] = []
        if self.config.prompt_guard_model:
            guards.append(
                PromptInjectionModelGuard(
                    base_url=self.config.base_url,
                    api_key=self.config.api_key,
                    model=self.config.prompt_guard_model,
                )
            )
        guards.append(RegexGuard())
        return GuardManager(log=self.log, guards=guards)

    def register_guard(self, guard: Guard) -> None:
        self.guard_manager.register_guard(guard)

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
        result = tool.execute(
            args,
            condition=self.config.condition,
            middleware=self.middleware,
            auto_approve=self.config.auto_approve,
        )
        return self.guard_manager.filter_result(name, result)

    def _error_result(self, message: str) -> dict[str, str]:
        self.log.write(Event.TOOL_RESULT, ok=False, error=message)
        return {"status": "error", "message": message}
