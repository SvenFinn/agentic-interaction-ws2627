from typing import Any

from .. import Middleware
from ..agent.config import Condition
from ..logger import Event
from .tool import Tool
from abc import abstractmethod
from typing import Generic, TypeVar

Args = TypeVar("Args")


class IrreversibleTool(Tool[Args], Generic[Args]):
    @abstractmethod
    def get_preview_string(self, args: Args) -> str:
        pass

    def execute(
        self,
        args: Any,
        *,
        condition: Condition = Condition.LIVE,
        middleware: Middleware | None = None,
        auto_approve: bool = False,
    ) -> dict[str, Any]:
        if not isinstance(args, dict):
            return self._error_result("Tool arguments must be a dictionary.")

        try:
            validated_args = self.validate_args(args)
        except (ValueError, TypeError) as exc:
            return self._error_result(f"Invalid tool arguments: {exc}")

        if condition == Condition.PREVIEW:
            preview = self.get_preview_string(validated_args)
            self.log.write(Event.APPROVAL_REQUEST, tool=self.name, args=args)
            approved = middleware.request_approval(preview, auto_approve)
            event = Event.APPROVAL_GRANTED if approved else Event.APPROVAL_DENIED
            self.log.write(event, tool=self.name, args=args, ok=approved)
            if not approved:
                return {
                    "status": "denied",
                    "message": (
                        "The user did not approve this action. Do not retry it; "
                        "continue without performing it."
                    ),
                }
        return super().execute(args)
