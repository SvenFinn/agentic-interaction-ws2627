from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class GuardMatch:
    rule: str
    reason: str


class Guard(ABC):
    name: str

    @abstractmethod
    def check(self, paragraph: str) -> GuardMatch | None:
        """Return a match when the paragraph should be withheld."""
