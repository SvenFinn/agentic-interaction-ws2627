import os
from dataclasses import dataclass
from enum import Enum


class Condition(str, Enum):
    PREVIEW = "preview"
    LIVE = "direct"


@dataclass(frozen=True)
class Config:
    base_url: str
    model: str
    api_key: str
    data_base_url: str
    condition: Condition
    auto_approve: bool = False
    max_rounds: int = 30
    prompt_guard_model: str | None = None

    @classmethod
    def from_env(cls) -> "Config":
        names = (
            "OPENAI_BASE_URL",
            "MODEL",
            "OPENAI_API_KEY",
            "DATA_BASE_URL",
            "CONDITION",
        )
        optional_names = ("MAX_ROUNDS", "AUTO_APPROVE", "PROMPT_GUARD_MODEL")

        values = {n: os.environ.get(n, "").strip() for n in names}
        optional_values = {n: os.environ.get(n, "").strip() for n in optional_names}

        condition_value = values["CONDITION"]
        if condition_value and condition_value not in {
            Condition.PREVIEW.value,
            Condition.LIVE.value,
        }:
            raise ValueError("CONDITION must be 'preview' or 'direct'.")

        missing = [n for n, v in values.items() if not v]
        if missing:
            raise ValueError("Missing configuration: " + ", ".join(missing))
        return cls(
            base_url=values["OPENAI_BASE_URL"],
            model=values["MODEL"],
            api_key=values["OPENAI_API_KEY"],
            data_base_url=values["DATA_BASE_URL"],
            condition=Condition(condition_value),
            max_rounds=(
                int(optional_values["MAX_ROUNDS"])
                if optional_values["MAX_ROUNDS"]
                else 30
            ),
            auto_approve=optional_values["AUTO_APPROVE"] == "1",
            prompt_guard_model=optional_values["PROMPT_GUARD_MODEL"] or None,
        )
