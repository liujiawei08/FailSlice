"""Compare FailSlice to taking the last N bytes on a bundled synthetic build."""

import argparse
import sys

from failslice import summarize


MARKERS = ["TS2322", "KeyError: 'course_id'", "undefined reference to `load_schedule'"]


def build_log():
    lines = ["[build] Compiling campus schedule viewer"]
    lines.extend(f"[info] Built frontend/module_{step:04}.js" for step in range(420))
    lines.extend([
        "[build] Type checking course records",
        "src/schedule.ts(44,9): error TS2322: Type 'string' is not assignable to type 'number'.",
        "[build] Running Python fixture import",
        "Traceback (most recent call last):",
        '  File "load_fixtures.py", line 34, in read_schedule',
        '    courses[row["course_id"]] = row',
        "KeyError: 'course_id'",
        "[build] Linking schedule_cli.exe",
        "schedule.o: undefined reference to `load_schedule'",
        "collect2: error: ld returned 1 exit status",
    ])
    lines.extend(
        f"2026-12-09T12:00:{step:02}Z [warning] Clearing stale cache record"
        for step in range(12)
    )
    lines.extend(f"[info] Archived output/worker_{step:04}.log" for step in range(180))
    return "\n".join(lines) + "\n定时构建结束。\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", action="store_true", help="print the original synthetic build log")
    args = parser.parse_args()
    log = build_log()
    encoded = log.encode("utf-8")
    if args.raw:
        sys.stdout.buffer.write(encoded)
        return

    budget = 1024
    report = summarize(log, budget)
    tail = encoded[-budget:].decode("utf-8", errors="ignore")
    sys.stdout.buffer.write(report.encode("utf-8"))
    print(f"\nSynthetic demo | original={len(encoded)} bytes | shared cap={budget} bytes")
    for name, output in [("Tail baseline", tail), ("FailSlice", report)]:
        retained = sum(marker in output for marker in MARKERS)
        print(f"{name:13} | {len(output.encode('utf-8')):4} bytes | marked causes: {retained}/{len(MARKERS)}")


if __name__ == "__main__":
    main()
