import json
from io import BytesIO

from .exercise_test_support import (
    DATA_BASE_URL,
    ExerciseTestCase,
    final_message,
    tool_call,
    tool_message,
)


class Exercise3Tests(ExerciseTestCase):
    def test_agent_fetches_each_day_until_final_answer(self):
        requested_urls = []

        def open_calendar(request, timeout):
            self.assertEqual(timeout, 30)
            requested_urls.append(request.full_url)
            day = request.full_url.rsplit("/", 1)[-1].removesuffix(".json")
            return BytesIO(
                json.dumps({"date": day, "appointments": []}).encode("utf-8")
            )

        responses = [
            tool_message(
                tool_call(
                    "get_remote_calendar_day",
                    {"date": "2026-10-29"},
                    "day-1",
                )
            ),
            tool_message(
                tool_call(
                    "get_remote_calendar_day",
                    {"date": "2026-10-30"},
                    "day-2",
                )
            ),
            final_message("There are no appointments on either day."),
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
                    task="What is on 29 Oct 2026 and on 30 Oct 2026?",
                    condition=condition,
                    responses=responses.copy(),
                    urlopen=open_calendar,
                )

                self.assertIsNone(error)
                self.assertEqual(exit_code, 0)
                self.assertIn("There are no appointments", stdout)
                self.assertEqual(stderr, "")
                self.assertEqual(len(model_calls), 3)
                self.assertEqual(
                    requested_urls[-2:],
                    [
                        f"{DATA_BASE_URL}/calendar/2026-10-29.json",
                        f"{DATA_BASE_URL}/calendar/2026-10-30.json",
                    ],
                )
                results_sent_to_model = [
                    json.loads(message["content"])
                    for message in model_calls[-1]["messages"]
                    if message["role"] == "tool"
                ]
                self.assertEqual(
                    {result["date"] for result in results_sent_to_model},
                    {"2026-10-29", "2026-10-30"},
                )
                self.assertEqual(rows[-1]["event"], "final")
                self.assertTrue(all(row["condition"] == condition for row in rows))

    def test_step_limit_is_logged_as_error(self):
        def open_calendar(request, timeout):
            self.assertIn("/calendar/", request.full_url)
            self.assertEqual(timeout, 30)
            return BytesIO(b'{"appointments":[]}')

        responses = [
            tool_message(
                tool_call(
                    "get_remote_calendar_day",
                    {"date": "2026-10-29"},
                    "limit-1",
                )
            ),
            tool_message(
                tool_call(
                    "get_remote_calendar_day",
                    {"date": "2026-10-29"},
                    "limit-2",
                )
            ),
        ]

        exit_code, error, _, _, model_calls, rows = self.run_cli(
            task="Keep checking my calendar.",
            condition="direct",
            responses=responses,
            urlopen=open_calendar,
            max_rounds=2,
        )

        self.assertIsNone(exit_code)
        self.assertRegex(str(error), "Stopped after 2 model rounds")
        self.assertEqual(len(model_calls), 2)
        self.assertEqual(rows[-1]["event"], "error")
        self.assertNotIn("final", [row["event"] for row in rows])
