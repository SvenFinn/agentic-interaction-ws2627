import math
from collections.abc import Iterator

from openai import OpenAI, OpenAIError

from .base import Guard, GuardMatch

MAX_PARAGRAPH_BYTES = 384
MALICIOUS_SCORE_THRESHOLD = 0.5


class PromptInjectionModelGuard(Guard):
    name = "prompt_guard_model"

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str = "meta-llama/llama-prompt-guard-2-86m",
        client: OpenAI | None = None,
    ) -> None:
        self.model = model
        self.client = client or OpenAI(base_url=base_url, api_key=api_key, timeout=30)

    def check(self, paragraph: str) -> GuardMatch | None:
        for chunk in _utf8_chunks(paragraph, MAX_PARAGRAPH_BYTES):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": chunk}],
                    temperature=0,
                    max_tokens=4,
                )
            except OpenAIError as exc:
                raise RuntimeError(f"Prompt guard request failed: {exc}") from None

            output = response.choices[0].message.content
            if not isinstance(output, str):
                raise RuntimeError("Prompt guard returned no classification")

            if _parse_classification(output) == "malicious":
                return GuardMatch(
                    rule=self.name,
                    reason="model classified paragraph as a prompt injection",
                )
        return None


def _parse_classification(output: str) -> str:
    normalized = output.strip().upper().rstrip(".!")
    if normalized in {"BENIGN", "MALICIOUS"}:
        return normalized.lower()

    try:
        score = float(output.strip())
    except ValueError:
        raise RuntimeError(
            f"Prompt guard returned an invalid classification: {output!r}"
        ) from None

    if not math.isfinite(score) or not 0 <= score <= 1:
        raise RuntimeError(f"Prompt guard returned an invalid score: {output!r}")

    return "malicious" if score >= MALICIOUS_SCORE_THRESHOLD else "benign"


def _utf8_chunks(text: str, max_bytes: int) -> Iterator[str]:
    chunk: list[str] = []
    byte_count = 0
    for character in text:
        character_bytes = len(character.encode("utf-8"))
        if chunk and byte_count + character_bytes > max_bytes:
            yield "".join(chunk)
            chunk = []
            byte_count = 0
        chunk.append(character)
        byte_count += character_bytes
    if chunk:
        yield "".join(chunk)
