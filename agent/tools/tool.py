from abc import ABC, abstractmethod
from typing import Generic, TypeVar, Any
from openai.types.chat import ChatCompletionToolUnionParam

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
