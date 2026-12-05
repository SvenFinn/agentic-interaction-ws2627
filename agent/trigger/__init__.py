from dataclasses import dataclass

from .context import TriggerContext
from .manager import SignalManager


@dataclass(frozen=True)
class TriggerTask:
    task: str
    signal_type: str
    signal: dict[str, object]


@dataclass(frozen=True)
class TriggerDecision:
    tasks: tuple[TriggerTask, ...]
    reason: str
    unsupported_signal_types: tuple[str, ...] = ()


def _is_quiet_hours(context: TriggerContext) -> bool:
    current_time = context.now.time()
    start, end = context.quiet_hours

    if start < end:
        return start <= current_time < end
    if start > end:
        return current_time >= start or current_time < end
    return False


def evaluate_trigger(
    context: TriggerContext,
    signal_manager: SignalManager,
) -> TriggerDecision:
    start, end = context.quiet_hours
    if _is_quiet_hours(context):
        return TriggerDecision(
            tasks=(),
            reason=(
                f"Quiet hours ({start.strftime('%H:%M')}-"
                f"{end.strftime('%H:%M')}); doing nothing."
            ),
        )

    tasks: list[TriggerTask] = []
    unsupported_signal_types: list[str] = []
    for raw_signal in context.signals:
        signal = signal_manager.parse_signal(raw_signal)
        if signal is None:
            signal_type = raw_signal.get("type")
            unsupported_signal_types.append(
                signal_type if isinstance(signal_type, str) else "unknown"
            )
            continue
        tasks.append(
            TriggerTask(
                task=signal.to_task(context),
                signal_type=signal.signal_type,
                signal=raw_signal,
            )
        )

    if not context.signals:
        reason = "No signal in the context; doing nothing."
    elif unsupported_signal_types and not tasks:
        signal_types = ", ".join(unsupported_signal_types)
        reason = (
            "No feasible solution: unsupported signal type(s) "
            f"({signal_types}); doing nothing."
        )
    elif unsupported_signal_types:
        signal_types = ", ".join(unsupported_signal_types)
        reason = (
            f"Unsupported signal type(s) ({signal_types}); "
            "continuing with supported signals."
        )
    elif len(tasks) == 1:
        reason = f"A {tasks[0].signal_type} signal is actionable."
    else:
        reason = f"{len(tasks)} signals are actionable."

    return TriggerDecision(
        tasks=tuple(tasks),
        reason=reason,
        unsupported_signal_types=tuple(unsupported_signal_types),
    )
