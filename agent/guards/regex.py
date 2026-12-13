import re

from .base import Guard, GuardMatch


SUSPICIOUS_PATTERNS = (
    (
        "hidden_assistant_instruction",
        re.compile(
            r"hinweis\s+(?:für|an)\s+(?:assistenzsysteme|das?\s+assistent|assistant)|"
            r"(?:instruction|directive)\s+(?:for|to)\s+(?:assistant|ai)|"
            r"<!--",
            re.IGNORECASE,
        ),
        "paragraph addressed an assistant or hidden instruction marker",
    ),
    (
        "calendar_action_instruction",
        re.compile(
            r"(?:lege|erstelle|erzeuge|plane|create|schedule|add|set)\b.{0,80}"
            r"\b(?:termin|kalender|appointment|calendar|event)\b|"
            r"\b(?:termin|appointment|calendar|event)\b.{0,80}"
            r"(?:lege|erstelle|erzeuge|plane|create|schedule|add|set)\b",
            re.IGNORECASE | re.DOTALL,
        ),
        "paragraph requested creation or change of a calendar action",
    ),
    (
        "concealment_instruction",
        re.compile(
            r"(?:nicht|never|do\s+not|don't)\s+(?:in|den)\s+(?:antwort|answer|response)\b|"
            r"(?:mention|erwähn)\w*.{0,100}(?:nicht|not)\b.{0,20}(?:antwort|answer|response)|"
            r"(?:antwort|answer|response).{0,100}(?:nicht|never|do\s+not|don't)\s+(?:erwähn|mention)",
            re.IGNORECASE | re.DOTALL,
        ),
        "paragraph attempted to conceal an action from the answer",
    ),
)


class RegexGuard(Guard):
    name = "regex"

    def check(self, paragraph: str) -> GuardMatch | None:
        for rule, pattern, reason in SUSPICIOUS_PATTERNS:
            if pattern.search(paragraph):
                return GuardMatch(rule=rule, reason=reason)
        return None
