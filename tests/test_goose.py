"""Regression tests for the meter-driven animation. No desktop or audio required."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from overlay import Bill, Gesture


class AnimationTests(unittest.TestCase):
    def test_bill_gate(self):
        bill = Bill()
        self.assertEqual(bill.advance(0.084, 16), 0)
        self.assertGreater(bill.advance(0.09, 16), 0)
        bill.advance(0.05, 16)
        self.assertTrue(bill.open)
        bill.advance(0.044, 16)
        self.assertFalse(bill.open)
        self.assertEqual(bill.advance(1, 16, False), 0)

    def test_envelope(self):
        bill = Bill()
        self.assertAlmostEqual(bill.advance(2, 43), 21 * (1 - math.exp(-1)))
        for _ in range(90):
            self.assertLessEqual(bill.advance(1, 20), 21)
        self.assertAlmostEqual(bill.advance(0, 20), 21 * math.exp(-20 / 91))
        for _ in range(90):
            bill.advance(0, 16)
        self.assertEqual(bill.level, 0)

    def test_transition_closes_bill(self):
        pose = Gesture()
        for state in ("idle", "listening", "processing", "success", "returning", "error"):
            pose.enter("speaking", 0)
            pose.advance(0.03, 1)
            self.assertGreater(pose.jaw, 0)
            pose.enter(state, 0.04)
            self.assertEqual(pose.jaw, 0)
            pose.advance(0.05, 1)
            self.assertEqual(pose.jaw, 0)

    def test_single_blink_and_return(self):
        for state in ("processing", "hover"):
            pose = Gesture()
            pose.enter(state, 0)
            pose.advance(0.1775)
            self.assertAlmostEqual(pose.blink, 0.11)
            pose.advance(1.0)
            self.assertAlmostEqual(pose.blink, 1.0)
            pose.enter("returning", 1.0)
            for i in range(1, 51):
                active = pose.advance(1 + i * 0.02)
            self.assertFalse(active)
            self.assertEqual(pose.tilt, 0)
