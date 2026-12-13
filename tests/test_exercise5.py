import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

from openai.types.chat import ChatCompletionMessage, ChatCompletionMessageToolCall

from agent import ConsoleMiddleware, Middleware
from agent.__main__ import main
from agent.agent import Agent
from agent.agent.config import Condition, Config
from agent.logger import RunLog
from agent.tools import ToolManager
from agent.tools.impls.create_appointment import CreateAppointmentTool
from agent.tools.impls.remote_calendar import RemoteCalendarTool
from agent.tools.irreversible import IrreversibleTool

APPOINTMENT = {
    "date": "2026-10-29",
    "start": "17:00",
    "end": "18:00",
    "title": "Buffer",
}


def appointment_call() -> ChatCompletionMessage:
    call = ChatCompletionMessageToolCall(
        id="call-1",
        type="function",
        function={
            "name": "create_calendar_appointment",
            "arguments": json.dumps(APPOINTMENT),
        },
    )
    return ChatCompletionMessage(role="assistant", content=None, tool_calls=[call])


def final_message() -> ChatCompletionMessage:
    return ChatCompletionMessage(role="assistant", content="Appointment handled.")


class ScriptedAgent(Agent):
    force_tool_on_first_turn = True

    def __init__(self, *, config: Config, middleware: Middleware, log: RunLog):
        self.responses = iter([appointment_call(), final_message()])
        super().__init__(config, middleware, log)

    def _complete(self, messages, tool_choice):
        return next(self.responses)

    def system_prompt(self) -> str:
        return "Test prompt shared by both conditions."

    def register_tools(self, tools) -> None:
        tools.register_tool(CreateAppointmentTool(log=self.log))


class RecordingMiddleware(Middleware):
    def __init__(self, approvals=()):
        self.approvals = iter(approvals)
        self.calls: list[tuple[str, bool]] = []
        self.results: list[str] = []

    def print_result(self, result: str) -> None:
        self.results.append(result)

    def write(self, text: str) -> None:
        pass

    def request_approval(self, tool_preview: str, auto_approve: bool) -> bool:
        self.calls.append((tool_preview, auto_approve))
        if auto_approve:
            return True
        return next(self.approvals, False)


class ExerciseFiveTests(unittest.TestCase):
    def run_scripted_agent(
        self, *, condition: str, approvals=(), auto_approve: bool = False
    ) -> tuple[str, list[dict], RecordingMiddleware, Path]:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        root = Path(temp_dir.name)
        calendar_root = root / "repository"

        with (
            patch("agent.logger.ROOT", root),
            patch("agent.tools.impls.create_appointment.ROOT", calendar_root),
        ):
            config = Config(
                base_url="https://example.invalid",
                model="test-model",
                api_key="test-key",
                data_base_url="https://example.invalid",
                condition=Condition(condition),
                auto_approve=auto_approve,
            )
            log = RunLog(config)
            middleware = RecordingMiddleware(approvals)
            agent = ScriptedAgent(config=config, middleware=middleware, log=log)
            answer = agent.run("Create a one-hour buffer.")

            rows = [
                json.loads(line)
                for line in log.path.read_text(encoding="utf-8").splitlines()
            ]
            return answer, rows, middleware, calendar_root / "var" / "calendar.jsonl"

    def test_preview_approval_writes_and_logs_condition(self):
        answer, rows, middleware, calendar_file = self.run_scripted_agent(
            condition="preview", approvals=(True,)
        )

        self.assertEqual(answer, "Appointment handled.")
        self.assertIn("Create calendar appointment", middleware.calls[0][0])
        self.assertEqual(middleware.calls[0][1], False)
        self.assertEqual(
            [row["event"] for row in rows if row["event"].startswith("approval_")],
            ["approval_request", "approval_granted"],
        )
        self.assertTrue(all(row["condition"] == "preview" for row in rows))
        for event_name in ("tool_call", "tool_result"):
            event = next(row for row in rows if row["event"] == event_name)
            self.assertIsInstance(event["duration_ms"], int)
        self.assertEqual(
            json.loads(calendar_file.read_text(encoding="utf-8")),
            APPOINTMENT,
        )

    def test_preview_denial_does_not_write(self):
        answer, rows, _, calendar_file = self.run_scripted_agent(
            condition="preview", approvals=(False,)
        )

        self.assertEqual(answer, "Appointment handled.")
        self.assertFalse(calendar_file.exists())
        self.assertIn("approval_denied", [row["event"] for row in rows])
        self.assertNotIn("error", [row["event"] for row in rows])
        tool_result = next(row for row in rows if row["event"] == "tool_result")
        self.assertEqual(tool_result["result"]["status"], "denied")

    def test_direct_executes_without_approval_prompt(self):
        _, rows, middleware, calendar_file = self.run_scripted_agent(condition="direct")

        self.assertEqual(middleware.calls, [])
        self.assertNotIn("approval_request", [row["event"] for row in rows])
        self.assertTrue(calendar_file.exists())
        self.assertTrue(all(row["condition"] == "direct" for row in rows))

    def test_auto_approve_skips_question_but_logs_grant(self):
        _, rows, middleware, calendar_file = self.run_scripted_agent(
            condition="preview", auto_approve=True
        )

        self.assertIn("Create calendar appointment", middleware.calls[0][0])
        self.assertTrue(middleware.calls[0][1])
        self.assertIn("approval_request", [row["event"] for row in rows])
        self.assertIn("approval_granted", [row["event"] for row in rows])
        self.assertTrue(calendar_file.exists())

    def test_condition_is_required_and_validated_before_starting(self):
        with patch("agent.__main__.load_dotenv"):
            for value in (None, "other"):
                with self.subTest(condition=value):
                    environment = {} if value is None else {"CONDITION": value}
                    with patch.dict(os.environ, environment, clear=True):
                        with redirect_stderr(StringIO()) as stderr:
                            self.assertEqual(main(["a task"]), 2)
                    self.assertIn("CONDITION", stderr.getvalue())

    def test_appointment_validation_rejects_non_positive_duration(self):
        invalid = {**APPOINTMENT, "end": "17:00"}
        with self.assertRaisesRegex(ValueError, "end must be later"):
            CreateAppointmentTool.validate_args(invalid)

    def test_appointment_conflict_is_rejected_without_writing(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        calendar_root = Path(temp_dir.name)
        calendar_file = calendar_root / "var" / "calendar.jsonl"
        calendar_file.parent.mkdir(parents=True)
        calendar_file.write_text(json.dumps(APPOINTMENT) + "\n", encoding="utf-8")
        tool = CreateAppointmentTool(log=Mock())
        conflicting = {**APPOINTMENT, "start": "17:30", "end": "18:30"}

        with patch("agent.tools.impls.create_appointment.ROOT", calendar_root):
            result = tool.execute(
                conflicting,
                condition=Condition.PREVIEW,
                middleware=RecordingMiddleware(),
                auto_approve=True,
            )

        self.assertEqual(result["status"], "error")
        self.assertIn("conflicts", result["message"])
        self.assertEqual(
            calendar_file.read_text(encoding="utf-8"),
            json.dumps(APPOINTMENT) + "\n",
        )

    def test_appointments_may_touch_or_use_a_different_date(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        calendar_root = Path(temp_dir.name)
        calendar_file = calendar_root / "var" / "calendar.jsonl"
        calendar_file.parent.mkdir(parents=True)
        calendar_file.write_text(json.dumps(APPOINTMENT) + "\n", encoding="utf-8")
        tool = CreateAppointmentTool(log=Mock())

        with patch("agent.tools.impls.create_appointment.ROOT", calendar_root):
            adjacent = tool.execute({**APPOINTMENT, "start": "18:00", "end": "18:30"})
            other_date = tool.execute(
                {**APPOINTMENT, "date": "2026-10-30", "start": "17:00", "end": "18:00"}
            )

        self.assertEqual(adjacent["status"], "created")
        self.assertEqual(other_date["status"], "created")
        self.assertEqual(len(calendar_file.read_text(encoding="utf-8").splitlines()), 3)

    def test_only_appointment_tool_is_irreversible(self):
        config = Config(
            base_url="https://example.invalid",
            model="test-model",
            api_key="test-key",
            data_base_url="https://example.invalid",
            condition=Condition.PREVIEW,
        )
        middleware = RecordingMiddleware((True,))
        manager = ToolManager(
            config=config,
            log=Mock(),
            middleware=middleware,
        )
        manager.register_tool(
            RemoteCalendarTool(log=None, base_url="https://example.invalid")
        )
        manager.register_tool(CreateAppointmentTool(log=None))

        self.assertNotIsInstance(
            manager.get_tool("get_remote_calendar_day"), IrreversibleTool
        )
        self.assertIsInstance(
            manager.get_tool("create_calendar_appointment"), IrreversibleTool
        )

    def test_run_log_emits_error_for_failed_tool_result(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        root = Path(temp_dir.name)
        config = Config(
            base_url="https://example.invalid",
            model="test-model",
            api_key="test-key",
            data_base_url="https://example.invalid",
            condition=Condition.PREVIEW,
        )

        with patch("agent.logger.ROOT", root):
            log = RunLog(config)
            log.tool_result(
                tool="create_calendar_appointment",
                args=APPOINTMENT,
                result={"status": "error", "message": "disk is unavailable"},
                duration_ms=1,
                tool_call_id="call-1",
            )
            rows = [
                json.loads(line)
                for line in log.path.read_text(encoding="utf-8").splitlines()
            ]

        self.assertEqual(
            [row["event"] for row in rows],
            ["error", "tool_result"],
        )
        self.assertEqual(rows[0]["error"], "disk is unavailable")

    def test_run_log_captures_unhandled_errors(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        root = Path(temp_dir.name)
        config = Config(
            base_url="https://example.invalid",
            model="test-model",
            api_key="test-key",
            data_base_url="https://example.invalid",
            condition=Condition.PREVIEW,
        )

        with patch("agent.logger.ROOT", root):
            log = RunLog(config)
            with self.assertRaisesRegex(RuntimeError, "model failed"):
                with log.capture_errors():
                    raise RuntimeError("model failed")
            rows = [
                json.loads(line)
                for line in log.path.read_text(encoding="utf-8").splitlines()
            ]

        self.assertEqual([row["event"] for row in rows], ["error"])
        self.assertEqual(rows[0]["error"], "model failed")

    def test_console_middleware_uses_stderr_and_denies_no_input(self):
        for response in ("no\n", ""):
            with self.subTest(response=response):
                middleware = ConsoleMiddleware()
                stdout = StringIO()
                stderr = StringIO()

                with (
                    redirect_stdout(stdout),
                    redirect_stderr(stderr),
                    patch("sys.stdin", StringIO(response)),
                ):
                    approved = middleware.request_approval(
                        "Action preview", auto_approve=False
                    )

                self.assertFalse(approved)
                self.assertEqual(stdout.getvalue(), "")
                self.assertIn("Action preview", stderr.getvalue())
                self.assertIn("Do you approve this action?", stderr.getvalue())

    def test_console_middleware_auto_approves_without_prompting(self):
        middleware = ConsoleMiddleware()
        stdout = StringIO()
        stderr = StringIO()

        with (
            redirect_stdout(stdout),
            redirect_stderr(stderr),
            patch("sys.stdin", StringIO("")),
        ):
            approved = middleware.request_approval("Action preview", auto_approve=True)

        self.assertTrue(approved)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("Auto-approval is enabled", stderr.getvalue())
        self.assertNotIn("Do you approve this action?", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
