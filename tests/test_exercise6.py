import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, time
from io import BytesIO, StringIO
from pathlib import Path
from unittest.mock import patch

from openai.types.chat import ChatCompletionMessage

from agent.agent import Agent
from agent.__main__ import main, parse_args
from agent.trigger import SignalManager, evaluate_trigger
from agent.trigger.context import TriggerContext, load_context, parse_context
from agent.trigger.signals.travelTime import TravelTimeSignal, TravelTimeSignalArgs


CONTEXT_DATA = {
    "now": "2026-10-29T07:20",
    "quiet_hours": ["22:00", "07:00"],
    "home": "Ulm",
    "signals": [
        {
            "type": "travel_time",
            "note": "The calendar does not include travel time.",
        }
    ],
}


class ExerciseSixArgumentTests(unittest.TestCase):
    def test_trigger_is_parsed_without_a_task(self):
        args = parse_args(["--trigger"])

        self.assertTrue(args.trigger)
        self.assertEqual(args.task, [])

    def test_prompt_words_remain_a_single_task(self):
        args = parse_args(["What", "is", "on", "my", "calendar?"])

        self.assertFalse(args.trigger)
        self.assertEqual(" ".join(args.task), "What is on my calendar?")

    def test_trigger_cannot_be_combined_with_a_task(self):
        with redirect_stderr(StringIO()):
            with self.assertRaises(SystemExit) as raised:
                parse_args(["--trigger", "check my calendar"])

        self.assertEqual(raised.exception.code, 2)


class TriggerContextTests(unittest.TestCase):
    def test_parse_context_converts_fields_to_typed_values(self):
        context = parse_context(CONTEXT_DATA)

        self.assertEqual(
            context,
            TriggerContext(
                now=datetime(2026, 10, 29, 7, 20),
                quiet_hours=(time(22, 0), time(7, 0)),
                home="Ulm",
                signals=tuple(CONTEXT_DATA["signals"]),
            ),
        )

    def test_now_override_replaces_context_time(self):
        context = parse_context(CONTEXT_DATA, now_override="2026-10-29T23:10")

        self.assertEqual(context.now, datetime(2026, 10, 29, 23, 10))

    def test_parse_context_accepts_no_signals(self):
        context = parse_context({**CONTEXT_DATA, "signals": []})

        self.assertEqual(context.signals, ())

    def test_load_context_fetches_json_and_applies_now_environment_override(self):
        requested = []
        override = "2026-10-29T23:10"

        def open_context(request, timeout):
            requested.append((request.full_url, timeout))
            return BytesIO(json.dumps(CONTEXT_DATA).encode("utf-8"))

        with (
            patch("agent.trigger.context.urlopen", open_context),
            patch.dict(os.environ, {"NOW": override}),
        ):
            context = load_context("https://data.example/v1/")

        self.assertEqual(
            requested,
            [("https://data.example/v1/context.json", 30)],
        )
        self.assertEqual(context.now, datetime(2026, 10, 29, 23, 10))

    def test_parse_context_rejects_malformed_quiet_hours(self):
        malformed = {**CONTEXT_DATA, "quiet_hours": ["22:00"]}

        with self.assertRaisesRegex(ValueError, "exactly two"):
            parse_context(malformed)

    def test_load_context_reports_invalid_json(self):
        def open_invalid_context(request, timeout):
            return BytesIO(b"{")

        with patch("agent.trigger.context.urlopen", open_invalid_context):
            with self.assertRaisesRegex(RuntimeError, "invalid JSON"):
                load_context("https://data.example/v1")


class TriggerDecisionTests(unittest.TestCase):
    def test_quiet_hours_crossing_midnight_skip_the_trigger(self):
        context = parse_context(CONTEXT_DATA, now_override="2026-10-29T23:10")

        decision = evaluate_trigger(context, self.signal_manager())

        self.assertEqual(decision.tasks, ())
        self.assertIn("Quiet hours", decision.reason)

    def test_no_signal_skips_the_trigger(self):
        context = parse_context({**CONTEXT_DATA, "signals": []})

        decision = evaluate_trigger(context, self.signal_manager())

        self.assertEqual(decision.tasks, ())
        self.assertIn("No signal", decision.reason)

    def test_supported_signal_becomes_a_task_and_is_retained(self):
        context = parse_context(CONTEXT_DATA)

        decision = evaluate_trigger(context, self.signal_manager())

        self.assertEqual(len(decision.tasks), 1)
        self.assertIn("2026-10-29", decision.tasks[0].task)
        self.assertIn("Ulm", decision.tasks[0].task)
        self.assertEqual(decision.tasks[0].signal, CONTEXT_DATA["signals"][0])

    def test_multiple_signals_become_independent_tasks_in_order(self):
        context = parse_context(
            {
                **CONTEXT_DATA,
                "signals": [
                    CONTEXT_DATA["signals"][0],
                    {
                        "type": "travel_time",
                        "note": "The evening appointment needs travel time.",
                    },
                ],
            }
        )

        decision = evaluate_trigger(context, self.signal_manager())

        self.assertEqual(len(decision.tasks), 2)
        self.assertIn("does not include travel time", decision.tasks[0].task)
        self.assertIn("evening appointment", decision.tasks[1].task)

    def test_signal_factory_creates_a_task_specific_signal_class(self):
        context = parse_context(CONTEXT_DATA)

        signal_manager = self.signal_manager()
        signal = signal_manager.parse_signal(CONTEXT_DATA["signals"][0])

        self.assertIsInstance(signal, TravelTimeSignal)
        assert isinstance(signal, TravelTimeSignal)
        self.assertEqual(
            signal.args,
            TravelTimeSignalArgs(note="The calendar does not include travel time."),
        )
        self.assertIn("2026-10-29", signal.to_task(context))

    def test_travel_time_signal_validates_typed_arguments(self):
        with self.assertRaisesRegex(ValueError, "exactly"):
            TravelTimeSignal.validate_args(
                {"type": "travel_time", "note": "n/a", "extra": "value"}
            )

        with self.assertRaisesRegex(ValueError, "must be a string"):
            TravelTimeSignal.validate_args({"type": "travel_time", "note": 1})

    def test_signal_manager_rejects_duplicate_signal_types(self):
        signal_manager = self.signal_manager()

        with self.assertRaisesRegex(ValueError, "already registered"):
            signal_manager.register_signal(TravelTimeSignal)

    def test_unsupported_signal_reports_no_feasible_solution(self):
        context = parse_context(
            {**CONTEXT_DATA, "signals": [{"type": "unknown", "note": "n/a"}]}
        )

        decision = evaluate_trigger(context, self.signal_manager())

        self.assertEqual(decision.tasks, ())
        self.assertIn("No feasible solution", decision.reason)

    @staticmethod
    def signal_manager() -> SignalManager:
        signal_manager = SignalManager()
        signal_manager.register_signal(TravelTimeSignal)
        return signal_manager


class TriggerMainTests(unittest.TestCase):
    def run_trigger(self, context: TriggerContext):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        root = Path(temp_dir.name)
        environment = {
            "OPENAI_BASE_URL": "https://model.example/v1",
            "MODEL": "test-model",
            "OPENAI_API_KEY": "test-key",
            "DATA_BASE_URL": "https://data.example/v1",
            "CONDITION": "direct",
        }
        stdout = StringIO()
        stderr = StringIO()
        model_calls = []

        def scripted_complete(agent, messages, tool_choice):
            self.assertEqual(len(messages), 2)
            model_calls.append(messages[-1]["content"])
            return ChatCompletionMessage(role="assistant", content="Done.")

        with (
            patch("agent.__main__.load_dotenv"),
            patch.dict(os.environ, environment, clear=True),
            patch("agent.logger.ROOT", root),
            patch("agent.__main__.load_context", return_value=context),
            patch.object(Agent, "_complete", new=scripted_complete),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            exit_code = main(["--trigger"])

        log_files = list((root / "logs").glob("*.jsonl"))
        rows = [
            json.loads(line)
            for line in log_files[0].read_text(encoding="utf-8").splitlines()
        ]
        return exit_code, stdout.getvalue(), stderr.getvalue(), model_calls, rows

    def test_quiet_hours_says_why_without_calling_the_model(self):
        context = parse_context(CONTEXT_DATA, now_override="2026-10-29T23:10")

        exit_code, stdout, stderr, model_calls, rows = self.run_trigger(context)

        self.assertEqual(exit_code, 0)
        self.assertIn("Quiet hours", stdout)
        self.assertEqual(stderr, "")
        self.assertEqual(model_calls, [])
        self.assertEqual(rows[0]["event"], "trigger")
        self.assertEqual(rows[0]["status"], "skipped")

    def test_no_signal_says_why_without_calling_the_model(self):
        context = parse_context({**CONTEXT_DATA, "signals": []})

        exit_code, stdout, stderr, model_calls, rows = self.run_trigger(context)

        self.assertEqual(exit_code, 0)
        self.assertIn("No signal", stdout)
        self.assertEqual(stderr, "")
        self.assertEqual(model_calls, [])
        self.assertEqual(rows[0]["event"], "trigger")
        self.assertEqual(rows[0]["status"], "skipped")

    def test_active_trigger_logs_signal_and_writes_answer_to_stdout(self):
        context = parse_context(CONTEXT_DATA)

        exit_code, stdout, stderr, model_calls, rows = self.run_trigger(context)

        self.assertEqual(exit_code, 0)
        self.assertEqual(stdout, "Done.\n")
        self.assertEqual(stderr, "")
        self.assertEqual(len(model_calls), 1)
        self.assertEqual(rows[0]["event"], "trigger")
        self.assertEqual(rows[0]["signal"], CONTEXT_DATA["signals"][0])
        self.assertEqual(rows[0]["status"], "triggered")
        self.assertEqual(rows[1]["event"], "user_task")

    def test_multiple_signals_run_sequentially_with_fresh_agent_history(self):
        context = parse_context(
            {
                **CONTEXT_DATA,
                "signals": [
                    CONTEXT_DATA["signals"][0],
                    {
                        "type": "travel_time",
                        "note": "The evening appointment needs travel time.",
                    },
                ],
            }
        )

        exit_code, stdout, stderr, model_calls, rows = self.run_trigger(context)

        self.assertEqual(exit_code, 0)
        self.assertEqual(stdout, "Done.\nDone.\n")
        self.assertEqual(stderr, "")
        self.assertEqual(len(model_calls), 2)
        self.assertIn("does not include travel time", model_calls[0])
        self.assertIn("evening appointment", model_calls[1])
        trigger_event = rows[0]
        self.assertEqual(trigger_event["event"], "trigger")
        self.assertEqual(trigger_event["signals"], list(context.signals))
        self.assertEqual(
            [row["event"] for row in rows].count("user_task"),
            2,
        )

    def test_unsupported_signal_is_reported_without_blocking_supported_signal(self):
        context = parse_context(
            {
                **CONTEXT_DATA,
                "signals": [
                    {"type": "unknown", "note": "not supported"},
                    CONTEXT_DATA["signals"][0],
                ],
            }
        )

        exit_code, stdout, stderr, model_calls, rows = self.run_trigger(context)

        self.assertEqual(exit_code, 0)
        self.assertIn("Done.", stdout)
        self.assertIn("Unsupported signal type(s) (unknown)", stderr)
        self.assertEqual(len(model_calls), 1)
        self.assertEqual(rows[0]["unsupported_signal_types"], ["unknown"])


if __name__ == "__main__":
    unittest.main()
