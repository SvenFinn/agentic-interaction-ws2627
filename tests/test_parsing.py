import unittest
from datetime import date, datetime, time

from agent.parsing import parse_city_code, parse_datetime, parse_iso_date, parse_time


class SharedParsingTests(unittest.TestCase):
    def test_parses_shared_date_and_time_formats(self):
        self.assertEqual(
            parse_datetime("2026-10-29T07:20", "now"),
            datetime(2026, 10, 29, 7, 20),
        )
        self.assertEqual(parse_time("07:00", "quiet_hours"), time(7, 0))
        self.assertEqual(parse_iso_date("2026-10-29"), date(2026, 10, 29))
        self.assertEqual(parse_city_code("ulm", "from"), "ulm")

    def test_rejects_invalid_shared_values(self):
        invalid_values = (
            (parse_datetime, "2026-10-29 07:20", "now"),
            (parse_time, "24:00", "quiet_hours"),
            (parse_iso_date, "2026-02-30", "date"),
            (parse_city_code, "Ulm", "from"),
        )

        for parser, value, field in invalid_values:
            with self.subTest(parser=parser.__name__, value=value):
                with self.assertRaises(ValueError):
                    parser(value, field)

if __name__ == "__main__":
    unittest.main()
