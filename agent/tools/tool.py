from abc import ABC, abstractmethod
from typing import Generic, TypeVar, Any
from openai.types.chat import ChatCompletionToolUnionParam

from .. import Middleware
from ..agent.config import Condition
from ..logger import Event

Args = TypeVar("Args")


class Tool(ABC, Generic[Args]):
    name: str
    description: str

    def __init__(self, log):
        self.log = log

    def spec(self) -> ChatCompletionToolUnionParam:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters(),
            },
        }

    def execute(
        self,
        args: Any,
        **kwargs,
    ) -> dict[str, Any]:
        if not isinstance(args, dict):
            return self._error_result("Tool arguments must be a dictionary.")

        try:
            validated_args = self.validate_args(args)
        except (ValueError, TypeError) as exc:
            return self._error_result(f"Invalid tool arguments: {exc}")

        try:
            return self.run(validated_args)
        except (OSError, RuntimeError, ValueError) as exc:
            return self._error_result(str(exc))

    def _error_result(self, message: str) -> dict[str, str]:
        self.log.write(Event.TOOL_RESULT, ok=False, error=message)
        return {"status": "error", "message": message}

    @abstractmethod
    def parameters(self) -> dict[str, Any]:
        pass

    @abstractmethod
    def run(self, args: Args) -> dict[str, Any]:
        pass

    @staticmethod
    @abstractmethod
    def validate_args(args: dict) -> Args:
        pass
