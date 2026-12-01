import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from synth import beeps, duration_ms  # noqa: E402


class SynthTest(unittest.TestCase):
    def test_a_wav_with_a_beep_per_word(self):
        one, three = beeps("go"), beeps("arm your quads")
        self.assertTrue(one.startswith(b"RIFF") and one[8:12] == b"WAVE")
        self.assertAlmostEqual(duration_ms(three), 3 * duration_ms(one), delta=5)

    def test_faster_is_shorter(self):
        self.assertLess(duration_ms(beeps("go go", rate=2.0)), duration_ms(beeps("go go")))


if __name__ == "__main__":
    unittest.main()
