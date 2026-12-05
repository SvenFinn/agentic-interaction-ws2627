from collections.abc import Callable
from typing import Any

from .signals import Signal


class SignalManager:
    def __init__(self) -> None:
        self._parsers: dict[str, Callable[[dict[str, object]], Signal[Any]]] = {}

    def register_signal(self, signal: type[Signal[Any]]) -> None:
        if signal.signal_type in self._parsers:
            raise ValueError(
                f"Signal type '{signal.signal_type}' is already registered."
            )
        self._parsers[signal.signal_type] = signal.from_data

    def get_signal_parser(
        self,
        signal_type: str,
    ) -> Callable[[dict[str, object]], Signal[Any]] | None:
        return self._parsers.get(signal_type)

    def parse_signal(self, data: dict[str, object]) -> Signal[Any] | None:
        signal_type = data.get("type")
        if not isinstance(signal_type, str):
            return None

        parser = self.get_signal_parser(signal_type)
        if parser is None:
            return None
        return parser(data)
