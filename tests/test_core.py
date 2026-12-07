from __future__ import annotations

import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import campus_recommendation, crowd_at, parse_task  # noqa: E402


class ParserTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 12, 4, 9, 30)

    def test_relative_deadline_and_duration(self) -> None:
        result = parse_task("明天下午3点前提交人工智能导论报告，预计需要90分钟", self.now)
        self.assertEqual(result["deadline"], datetime(2026, 12, 5, 15, 0))
        self.assertEqual(result["duration_minutes"], 90)
        self.assertEqual(result["priority"], "高")
        self.assertIn("人工智能导论报告", result["title"])

    def test_evening_expression(self) -> None:
        result = parse_task("今晚7点前把材料发给组长，大概20分钟", self.now)
        self.assertEqual(result["deadline"], datetime(2026, 12, 4, 19, 0))
        self.assertEqual(result["duration_minutes"], 20)

    def test_empty_input_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            parse_task("   ", self.now)


class CanteenTests(unittest.TestCase):
    def test_peak_is_busier_than_off_peak(self) -> None:
        canteen = {"id": "x", "name": "测试食堂", "short": "测试", "feature": "", "walk_minutes": 3, "popularity": 1, "peak_shift": 0}
        peak = crowd_at(canteen, datetime(2026, 12, 4, 12, 5))
        off_peak = crowd_at(canteen, datetime(2026, 12, 4, 15, 0))
        self.assertGreater(peak["index"], off_peak["index"])

    def test_recommendation_contains_three_canteens(self) -> None:
        result = campus_recommendation(datetime(2026, 12, 4, 11, 50))
        self.assertEqual(len(result["snapshot"]), 3)
        self.assertLessEqual(result["recommended_index"], 100)


if __name__ == "__main__":
    unittest.main()

