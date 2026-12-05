from abc import ABC, abstractmethod
import sys
from rich.markdown import Markdown
from rich.console import Console


class Middleware(ABC):

    @abstractmethod
    def print_result(self, result: str) -> None:
        """Print the result of the agent's task."""
        raise NotImplementedError

    def print_error(self, error: str) -> None:
        """Print an error message."""
        print(error, file=sys.stderr)

    @abstractmethod
    def write(self, str: str) -> None:
        """Write a string to the output stream."""
        raise NotImplementedError

    @abstractmethod
    def request_approval(self, tool_preview: str, auto_approve: bool) -> bool:
        """Request approval for a tool call.

        Returns True if the tool call is approved, False otherwise.
        """
        raise NotImplementedError


class ConsoleMiddleware(Middleware):
    console = Console()

    def print_result(self, result: str) -> None:
        self.console.print(Markdown(result), soft_wrap=True)

    def write(self, str: str) -> None:
        print(str, file=sys.stderr)

    def request_approval(
        self,
        tool_preview: str,
        auto_approve: bool,
    ) -> bool:
        print(
            f"The model wants to do the following action:\n\n{tool_preview}\n",
            file=sys.stderr,
        )

        if auto_approve:
            print("Auto-approval is enabled. Approving the action.", file=sys.stderr)
            return True

        print("Do you approve this action? [y/N]", file=sys.stderr)
        answer = sys.stdin.readline()

        return answer.strip().casefold() in {"y", "yes"}
