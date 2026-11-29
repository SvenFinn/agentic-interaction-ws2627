from .tool import Tool
from abc import abstractmethod
from typing import Generic, TypeVar

Args = TypeVar("Args")


class IrreversibleTool(Tool[Args], Generic[Args]):

    @abstractmethod
    def get_preview_string(self, args: Args) -> str:
        pass
