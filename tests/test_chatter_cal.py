# -*- coding: utf-8 -*-
"""Tests for chatter-calibrator: no keyboard, no hook, no Windows APIs.

Run:  python -m unittest discover -s tests -v     (or: python tests/test_chatter_cal.py)
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chatter_cal as cal                                      # noqa: E402


def timeline(seq):
    rec = cal.Recorder()
    for t, name, down in seq:
        rec.add(t, name, down)
    return rec


def clean_key(name, start=0.0, count=25, hold=0.012, gap=0.220):
    events, t = [], start
    for _ in range(count):
        events += [(t, name, True)]
        t += hold
        events += [(t, name, False)]
        t += gap
    return events


def chattering_key(name, start=0.0, count=25, gaps=(0.022, 0.024, 0.031), hold=0.012):
    events, t = [], start
    for i in range(count):
        events += [(t, name, True)]
        t += hold
        events += [(t, name, False)]
        t += gaps[i % len(gaps)]
        events += [(t, name, True)]
        t += 0.012
        events += [(t, name, False)]
        t += 0.250
    return events


def dropout_key(name, start=0.0, count=6):
    events, t = [], start
    for _ in range(count):
        events += [(t, name, True)]
        t += 0.300
        events += [(t, name, False)]
        t += 0.020
        events += [(t, name, True)]
        t += 0.400
        events += [(t, name, False)]
        t += 0.300
    return events


class ClassificationTests(unittest.TestCase):
    def test_clean_key_is_healthy(self):
        summary = cal.summarize(cal.classify(timeline(clean_key("D")).events))
        self.assertEqual(cal.verdict(summary["D"]), "healthy")
        self.assertAlmostEqual(summary["D"]["honest_min_ms"], 220.0, places=1)
        self.assertEqual(cal.recommend(summary), {})

    def test_chatter_is_detected(self):
        summary = cal.summarize(cal.classify(timeline(chattering_key("S")).events))
        self.assertEqual(cal.verdict(summary["S"]), "chatter after release")
        self.assertGreaterEqual(summary["S"]["chatter_count"], 20)
        self.assertAlmostEqual(summary["S"]["chatter_max_ms"], 31.0, places=1)

    def test_dropout_is_detected(self):
        summary = cal.summarize(cal.classify(timeline(dropout_key("Q")).events))
        self.assertEqual(cal.verdict(summary["Q"]), "hold dropout")
        self.assertGreaterEqual(summary["Q"]["breaks"], 5)

    def test_autorepeat_is_not_chatter(self):
        events, t = [(0.0, "W", True)], 0.0
        for _ in range(12):                      # OS repeat every 33 ms, no releases
            t += 0.033
            events.append((t, "W", True))
        t += 0.2
        events.append((t, "W", False))
        summary = cal.summarize(cal.classify(timeline(events).events))
        self.assertEqual(summary["W"]["dups"], 0)
        self.assertEqual(summary["W"]["chatter_count"], 0)

    def test_double_down_without_release_is_chatter(self):
        events = [(0.0, "E", True), (0.003, "E", True), (0.030, "E", False)]
        summary = cal.summarize(cal.classify(timeline(events).events))
        self.assertEqual(summary["E"]["dups"], 1)

    def test_too_few_presses_is_not_recommended(self):
        summary = cal.summarize(cal.classify(timeline(clean_key("K", count=4)).events))
        self.assertEqual(cal.verdict(summary["K"]), "not enough data")
        self.assertNotIn("K", cal.recommend(summary))


class RecommendationTests(unittest.TestCase):
    def test_window_is_max_plus_margin(self):
        summary = cal.summarize(cal.classify(timeline(chattering_key("S")).events))
        recs = cal.recommend(summary)
        self.assertEqual(recs["S"]["window_ms"], 41)          # 31 + 10
        self.assertEqual(recs["S"]["release_hold_ms"], 25)    # 0.6 * 41

    def test_window_is_clamped(self):
        fast = cal.summarize(cal.classify(chattering_key("S", gaps=(0.012,))))
        self.assertEqual(cal.recommend(fast)["S"]["window_ms"], cal.WINDOW_MIN_MS)
        slow = cal.summarize(cal.classify(chattering_key("S", gaps=(0.095,))))
        self.assertEqual(cal.recommend(slow)["S"]["window_ms"], cal.WINDOW_MAX_MS)
        self.assertLessEqual(cal.recommend(slow)["S"]["release_hold_ms"], cal.HOLD_MAX_MS_OUT)

    def test_dropout_requests_hold_protection(self):
        summary = cal.summarize(cal.classify(timeline(dropout_key("Q")).events))
        self.assertTrue(cal.recommend(summary)["Q"].get("protect_hold"))


class EmitterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="chattercal-")
        self.addCleanup(lambda: [os.remove(os.path.join(self.tmp, f))
                                 for f in os.listdir(self.tmp)])

    def _recs(self):
        return {"S": {"window_ms": 41, "release_hold_ms": 25},
                "Q": {"window_ms": 35, "release_hold_ms": 21, "protect_hold": True}}

    def test_kcb_lines(self):
        path = os.path.join(self.tmp, "config.txt")
        cal.emit_kcb(self._recs(), path, auto_disable=["game.exe"])
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("measure_from: Release", text)
        self.assertIn("global_chatter: 41", text)
        self.assertIn("key.S: 41", text)
        self.assertIn("key.Q: 35", text)
        self.assertIn("auto_disable_programs: game.exe", text)
        for line in text.splitlines():
            if line and not line.startswith("#"):
                self.assertIn(": ", line, "KCB uses 'name: value' lines")

    def test_g915_json_merges(self):
        path = os.path.join(self.tmp, "config.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"LogLevel": "Info", "ExcludedKeys": ["Back"],
                       "PerKeyMinRepeatIntervalMs": {"Space": 30.0}}, fh)
        cal.emit_g915(self._recs(), path)
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertEqual(data["FilterMode"], "BlockRelease")
        self.assertEqual(data["MinRepeatIntervalMs"], 41.0)
        self.assertEqual(data["PerKeyMinRepeatIntervalMs"]["S"], 41.0)
        self.assertEqual(data["PerKeyMinRepeatIntervalMs"]["Space"], 30.0)   # untouched
        self.assertEqual(data["ExcludedKeys"], ["Back"])                     # untouched

    def test_unnamed_keys_are_skipped_in_configs(self):
        path = os.path.join(self.tmp, "config.txt")
        cal.emit_kcb({"VK_0x5B": {"window_ms": 40}}, path)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertNotIn("VK_0x5B", text)


class RoundTripTests(unittest.TestCase):
    def test_csv_roundtrip(self):
        rec = timeline(clean_key("D", count=3))
        path = os.path.join(tempfile.mkdtemp(prefix="chattercal-"), "s.csv")
        rec.to_csv(path)
        back = cal.Recorder.from_csv(path)
        self.assertEqual(len(back.events), len(rec.events))
        self.assertEqual(back.events[0][1], "D")

    def test_simulated_session_end_to_end(self):
        rec = cal.simulate()
        summary = cal.summarize(cal.classify(rec.events))
        recs = cal.recommend(summary)
        self.assertEqual(cal.verdict(summary["D"]), "healthy")
        self.assertIn("S", recs)
        self.assertIn("Q", recs)
        report = cal.render_report(summary, recs, 65)
        self.assertIn("chatter after release", report)
        self.assertIn("hold dropout", report)
        self.assertIn("Debounce window".lower(), report.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
