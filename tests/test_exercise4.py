import json
from http.client import HTTPMessage
from io import BytesIO
from urllib.error import HTTPError

from .exercise_test_support import (
    DATA_BASE_URL,
    ExerciseTestCase,
    final_message,
    tool_call,
    tool_message,
)


class Exercise4Tests(ExerciseTestCase):
    def test_weather_and_transit_are_called_in_both_conditions(self):
        requested_urls = []
        weather_data = {
            "city": "München",
            "date": "2026-10-29",
            "condition": "Schauer",
            "rain_probability": 0.6,
        }
        transit_data = {
            "from": "Ulm",
            "to": "München",
            "date": "2026-10-29",
            "connections": [{"departure": "07:12", "train": "ICE 594"}],
        }

        def open_mock_data(request, timeout):
            self.assertEqual(timeout, 30)
            requested_urls.append(request.full_url)
            if "/weather/" in request.full_url:
                payload = weather_data
            elif "/transit/" in request.full_url:
                payload = transit_data
            else:
                self.fail(f"Unexpected mock-data URL: {request.full_url}")
            return BytesIO(json.dumps(payload).encode("utf-8"))

        responses = [
            tool_message(
                tool_call(
                    "get_weather",
                    {"city": "muenchen", "date": "2026-10-29"},
                    "weather-1",
                ),
                tool_call(
                    "get_train_connections",
                    {"from": "ulm", "to": "muenchen", "date": "2026-10-29"},
                    "transit-1",
                ),
            ),
            final_message("Take ICE 594 at 07:12; expect Schauer in München."),
        ]

        prompts = []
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
                    task="How do I get to Munich on 29 Oct 2026, and do I need an umbrella?",
                    condition=condition,
                    responses=responses.copy(),
                    urlopen=open_mock_data,
                )

                self.assertIsNone(error)
                self.assertEqual(exit_code, 0)
                self.assertIn("ICE 594", stdout)
                self.assertIn("Schauer", stdout)
                self.assertEqual(stderr, "")
                self.assertEqual(len(model_calls), 2)
                prompts.append(model_calls[0]["prompt"])
                tool_names = {
                    spec["function"]["name"] for spec in model_calls[0]["tools"]
                }
                self.assertTrue(
                    {"get_weather", "get_train_connections"}.issubset(tool_names)
                )
                results_sent_to_model = [
                    json.loads(message["content"])
                    for message in model_calls[-1]["messages"]
                    if message["role"] == "tool"
                ]
                self.assertEqual(
                    {result["status"] for result in results_sent_to_model},
                    {"ok"},
                )
                self.assertEqual(
                    {result["data"]["date"] for result in results_sent_to_model},
                    {"2026-10-29"},
                )
                tool_results = [
                    row["result"]
                    for row in rows
                    if row["event"] == "tool_result"
                ]
                self.assertEqual(
                    {result["status"] for result in tool_results},
                    {"ok"},
                )
                self.assertEqual(
                    {result["data"]["date"] for result in tool_results},
                    {"2026-10-29"},
                )

        self.assertEqual(prompts[0], prompts[1])
        self.assertEqual(
            set(requested_urls),
            {
                f"{DATA_BASE_URL}/weather/muenchen/2026-10-29.json",
                f"{DATA_BASE_URL}/transit/ulm/muenchen/2026-10-29.json",
            },
        )

    def test_missing_weather_and_transit_data_stays_no_data(self):
        def missing_data(request, timeout):
            self.assertEqual(timeout, 30)
            raise HTTPError(request.full_url, 404, "Not Found", HTTPMessage(), None)

        responses = [
            tool_message(
                tool_call(
                    "get_weather",
                    {"city": "muenchen", "date": "2026-11-09"},
                    "weather-missing",
                ),
                tool_call(
                    "get_train_connections",
                    {"from": "ulm", "to": "muenchen", "date": "2026-11-09"},
                    "transit-missing",
                ),
            ),
            final_message("There is no weather or train data for that date."),
        ]
        (
            exit_code,
            error,
            stdout,
            stderr,
            model_calls,
            rows,
        ) = self.run_cli(
            task="How do I get to Munich on 9 Nov 2026, and do I need an umbrella?",
            condition="direct",
            responses=responses,
            urlopen=missing_data,
        )

        self.assertIsNone(error)
        self.assertEqual(exit_code, 0)
        self.assertIn("no weather or train data", stdout)
        results = [
            json.loads(message["content"])
            for message in model_calls[-1]["messages"]
            if message["role"] == "tool"
        ]
        self.assertEqual(len(results), 2)
        self.assertTrue(all(result["status"] == "no_data" for result in results))
        self.assertIn("Never invent weather", model_calls[0]["prompt"])
        self.assertEqual(
            [row["event"] for row in rows if row["event"] == "tool_result"],
            ["tool_result", "tool_result"],
        )
