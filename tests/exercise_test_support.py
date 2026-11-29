import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from openai.types.chat import ChatCompletionMessage, ChatCompletionMessageToolCall
from openai.types.chat.chat_completion_message_function_tool_call import Function

from agent.__main__ import main
from agent.agent import Agent


DATA_BASE_URL = "https://data.example/v1"


def tool_call(name: str, args: dict, call_id: str) -> ChatCompletionMessageToolCall:
    return ChatCompletionMessageToolCall(
        id=call_id,
        type="function",
        function=Function(name=name, arguments=json.dumps(args)),
    )


def tool_message(*calls: ChatCompletionMessageToolCall) -> ChatCompletionMessage:
    return ChatCompletionMessage(role="assistant", content=None, tool_calls=list(calls))


def final_message(answer: str) -> ChatCompletionMessage:
    return ChatCompletionMessage(role="assistant", content=answer)


class ExerciseTestCase(unittest.TestCase):
    def run_cli(
        self,
        *,
        task: str,
        condition: str,
        responses: list[ChatCompletionMessage],
        urlopen,
        max_rounds: int | None = None,
    ):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        root = Path(temp_dir.name)
        model_responses = iter(responses)
        model_calls = []

        def scripted_complete(agent, messages, tool_choice):
            model_calls.append(
                {
                    "messages": messages,
                    "tool_choice": tool_choice,
                    "prompt": agent.system_prompt(),
                    "tools": agent.tools.get_tool_specs(),
                    "model": agent.config.model,
                }
            )
            return next(model_responses)

        environment = {
            "OPENAI_BASE_URL": "https://model.example/v1",
            "MODEL": "test-model",
            "OPENAI_API_KEY": "test-key",
            "DATA_BASE_URL": DATA_BASE_URL,
            "CONDITION": condition,
        }
        if max_rounds is not None:
            environment["MAX_ROUNDS"] = str(max_rounds)

        stdout = StringIO()
        stderr = StringIO()
        error = None
        with (
            patch("agent.__main__.load_dotenv"),
            patch.dict(os.environ, environment, clear=True),
            patch("agent.logger.ROOT", root),
            patch.object(Agent, "_complete", new=scripted_complete),
            patch("agent.tools.impls.remote_calendar.urlopen", urlopen),
            patch("agent.tools.impls.weather.urlopen", urlopen),
            patch("agent.tools.impls.transit.urlopen", urlopen),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            try:
                exit_code = main([task])
            except RuntimeError as exc:
                exit_code = None
                error = exc

        log_files = list((root / "logs").glob("*.jsonl"))
        rows = (
            [
                json.loads(line)
                for line in log_files[0].read_text(encoding="utf-8").splitlines()
            ]
            if log_files
            else []
        )
        return exit_code, error, stdout.getvalue(), stderr.getvalue(), model_calls, rows
