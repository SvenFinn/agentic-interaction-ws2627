import json
from io import BytesIO

from .exercise_test_support import (
    DATA_BASE_URL,
    ExerciseTestCase,
    final_message,
    tool_call,
    tool_message,
)


class Exercise1Tests(ExerciseTestCase):
    def test_calendar_answer_uses_one_tool_call(self):
        requested_urls = []
        appointment_data = {
            "date": "2026-10-29",
            "appointments": [{"start": "09:00", "title": "Lecture"}],
        }

        def open_calendar(request, timeout):
            requested_urls.append(request.full_url)
            self.assertEqual(timeout, 30)
            return BytesIO(json.dumps(appointment_data).encode("utf-8"))

        responses = [
            tool_message(
                tool_call(
                    "get_remote_calendar_day",
                    {"date": "2026-10-29"},
                    "calendar-1",
                )
            ),
            final_message("There is a lecture at 09:00."),
        ]

        for condition in ("preview", "direct"):
            with self.subTest(condition=condition):
                (
                    exit_code,
                    error,
                    stdout,
                    stderr,
                    model_calls,
                    rows,
                ) = self.run_cli(
                    task="What is on my calendar on 29 Oct 2026?",
                    condition=condition,
                    responses=responses.copy(),
                    urlopen=open_calendar,
                )

                self.assertIsNone(error)
                self.assertEqual(exit_code, 0)
                self.assertIn("There is a lecture at 09:00.", stdout)
                self.assertEqual(stderr, "")
                self.assertEqual(
                    requested_urls[-1],
                    f"{DATA_BASE_URL}/calendar/2026-10-29.json",
                )
                self.assertEqual(
                    [call["tool_choice"] for call in model_calls],
                    ["required", "auto"],
                )
                self.assertEqual(model_calls[0]["model"], "test-model")
                tool_names = {
                    spec["function"]["name"] for spec in model_calls[0]["tools"]
                }
                self.assertIn("get_remote_calendar_day", tool_names)
                result_sent_to_model = next(
                    json.loads(message["content"])
                    for message in model_calls[1]["messages"]
                    if message["role"] == "tool"
                )
                self.assertEqual(result_sent_to_model["data"], appointment_data)
                tool_result = next(row for row in rows if row["event"] == "tool_result")
                self.assertEqual(tool_result["result"]["data"], appointment_data)
                self.assertEqual(
                    [row["event"] for row in rows],
                    ["user_task", "tool_call", "tool_result", "final"],
                )
