import re
import unittest

from demo import MARKERS, build_log
from failslice import summarize


class FailSliceTests(unittest.TestCase):
    def test_retains_early_failures_under_the_same_cap_as_tail(self):
        log = build_log()
        output = summarize(log, budget=1024)
        self.assertLessEqual(len(output.encode("utf-8")), 1024)
        for marker in MARKERS:
            self.assertIn(marker, output)
            self.assertNotIn(marker, log.encode("utf-8")[-1024:].decode("utf-8"))

    def test_dedupes_timestamped_diagnostics_and_keeps_source_lines(self):
        log = (
            "2026-12-09T01:00:00Z \x1b[31m[ERROR]\x1b[0m 编译失败\r\n"
            "\r\n"
            "2026-12-09T01:01:00Z [ERROR] 编译失败\r\n"
            "done\r\n"
        )
        output = summarize(log)
        self.assertIn("L1 |", output)
        self.assertIn("[x2; last L3]", output)
        self.assertIn("L4 | done", output)
        self.assertNotIn("\x1b", output)
        self.assertNotIn("\r", output)

    def test_long_multibyte_line_stays_under_smallest_budget(self):
        output = summarize("error: " + "课程" * 2000 + " missing.conf\n", budget=256)
        self.assertLessEqual(len(output.encode("utf-8")), 256)
        self.assertIn("L1 | error:", output)
        self.assertIn("missing.conf", output)

    def test_empty_log_and_invalid_options(self):
        self.assertIn("0 lines", summarize(""))
        with self.assertRaises(ValueError):
            summarize("", budget=1)
        with self.assertRaises(ValueError):
            summarize("", context=-1)

    def test_zero_failed_is_not_an_error_summary(self):
        self.assertIn("unique diagnostics: 0", summarize("20 passed, 0 failed\n"))

    def test_accepts_tap_rust_go_and_custom_diagnostics(self):
        messages = [
            "not ok 3 - rejects an incomplete record",
            "error[E0308]: mismatched types",
            "--- FAIL: TestLoadConfig (0.01s)",
            "AGGREGATOR DROPPED 14 EVENTS",
        ]
        log = "\n".join(messages + ["progress"] * 60)
        output = summarize(log, budget=600, extra_patterns=[re.compile("dropped", re.I)])
        for message in messages:
            self.assertIn(message, output)

    def test_long_first_error_leaves_room_for_other_errors(self):
        log = "error: FIRST " + "x" * 9000 + "\nerror: SECOND\nerror: THIRD\n"
        output = summarize(log, budget=350)
        self.assertLessEqual(len(output.encode("utf-8")), 350)
        for marker in ("FIRST", "SECOND", "THIRD"):
            self.assertIn(marker, output)

    def test_repeated_stack_frames_keep_each_failure_location(self):
        log = "  File \"main.py\", line 5\nValueError: one\n  File \"main.py\", line 5\nTypeError: two\n"
        output = summarize(log)
        self.assertIn('L1 |   File "main.py", line 5', output)
        self.assertIn('L3 |   File "main.py", line 5', output)


if __name__ == "__main__":
    unittest.main()
