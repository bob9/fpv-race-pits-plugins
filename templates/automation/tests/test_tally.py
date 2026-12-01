"""Run with: python3 -m unittest discover -s tests   (from the plugin folder; CI runs it on every pull request)"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tally import Tally  # noqa: E402


def lap(pid, name, n):
    return {"pilotId": pid, "pilot": {"name": name}, "lap": {"number": n, "isHoleshot": n == 0}}


class TallyTest(unittest.TestCase):
    def test_counts_laps_not_holeshots(self):
        t = Tally()
        t.lap(lap("a", "Zippy", 0), 50)
        t.lap(lap("a", "Zippy", 1), 50)
        self.assertEqual(t.table(), [{"pilot": "Zippy", "laps": 1, "wins": 0}])

    def test_milestone(self):
        t = Tally()
        msgs = [t.lap(lap("a", "Zippy", n), 3) for n in range(1, 7)]
        self.assertEqual([m for m in msgs if m], ["Zippy just flew lap 3 today!", "Zippy just flew lap 6 today!"])

    def test_wins_count_once_and_only_when_confirmed(self):
        t = Tally()
        res = {"raceId": "r1", "confirmed": False, "results": [{"pilotId": "a", "position": 1, "pilot": {"name": "Zippy"}}]}
        t.result(res)
        self.assertEqual(t.table(), [])
        res["confirmed"] = True
        t.result(res)
        t.result(res)
        self.assertEqual(t.table()[0]["wins"], 1)

    def test_round_trip(self):
        t = Tally()
        t.lap(lap("a", "Zippy", 1), 0)
        self.assertEqual(Tally(t.to_json()).table(), t.table())


if __name__ == "__main__":
    unittest.main()
