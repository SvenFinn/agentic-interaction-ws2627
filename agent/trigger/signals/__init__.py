from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar, Generic, TypeVar

from ..context import TriggerContext

Args = TypeVar("Args")


@dataclass(frozen=True)
class Signal(ABC, Generic[Args]):
    args: Args
    signal_type: ClassVar[str]

    @classmethod
    @abstractmethod
    def from_data(cls, data: dict[str, object]) -> Signal[Args]:
        raise NotImplementedError

    @abstractmethod
    def to_task(self, context: TriggerContext) -> str:
        raise NotImplementedError
