"""Extract diagnostic lines from long logs under a UTF-8 byte budget."""

import argparse
import re
import sys
from pathlib import Path


ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
TIMESTAMP = re.compile(r"^\[?\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d\d:?\d\d)?\]?\s+")
ERROR = re.compile(
    r"(?:\b(?:error|fatal)(?:\[[A-Z]+\d+\]|\s+(?:[A-Z]+)?\d+)?\s*:|\[\s*(?:error|fatal)\s*\]|"
    r"^(?:(?:---\s+)?(?:FAILED|FAIL)\s*:?\s+\S|not ok\s+\d+\b|E\s{2,}\S|"
    r"Caused by:\s+\S|Exception in thread\s+|thread\s+'.+?'\s+panicked at\b)|"
    r"^\s*(?:[\w.]*?(?:Error|Exception)|Error)(?:\s*:|\s*$)|"
    r"\bundefined reference\b|\bpanic:|\b[1-9]\d*\s+failed\b)",
    re.IGNORECASE,
)
TRACE = re.compile(r"^\s*(?:Traceback \(most recent call last\):|File \".+\", line \d+|at .+?:\d+(?::\d+)?\)?)|^[ \t]*-->\s+.+:\d+:\d+")
WARNING = re.compile(r"\bwarn(?:ing)?\s*:|\[\s*warn(?:ing)?\s*\]", re.IGNORECASE)


def normalize(line):
    return CONTROL.sub("", ANSI.sub("", line)).replace("\t", "    ")


def severity(line):
    if ERROR.search(line):
        return 0
    if TRACE.search(line):
        return 1
    if WARNING.search(line):
        return 2
    return None


def clip(line, limit):
    encoded = line.encode("utf-8")
    if len(encoded) <= limit:
        return line
    # Compiler messages sometimes put the file and diagnostic at opposite ends.
    head = (limit - 3) * 2 // 3
    tail = limit - 3 - head
    return encoded[:head].decode("utf-8", errors="ignore") + "..." + encoded[-tail:].decode("utf-8", errors="ignore")


def summarize(log, budget=4096, context=2, extra_patterns=()):
    if budget < 256 or context < 0:
        raise ValueError("budget must be >= 256 and context must be >= 0")

    raw_lines = log.split("\n")
    if raw_lines[-1] == "":
        raw_lines.pop()
    lines = [normalize(line) for line in raw_lines]
    groups = [{}, {}, {}]
    for index, line in enumerate(lines):
        body = TIMESTAMP.sub("", line).strip()
        level = 0 if any(pattern.search(body) for pattern in extra_patterns) else severity(body)
        if level is not None:
            # The same stack frame can belong to multiple unrelated errors.
            key = index if level == 1 else body
            groups[level].setdefault(key, []).append(index)

    total = len(lines)
    unique = sum(len(group) for group in groups)
    repeats = sum(len(positions) - 1 for group in groups for positions in group.values())
    log_bytes = len(log.encode("utf-8"))

    def heading(kept):
        return (
            f"FailSlice | input: {log_bytes} UTF-8 bytes, {total} lines | budget: {budget} bytes\n"
            f"Shown: {kept} lines | omitted: {total - kept} | unique diagnostics: {unique} | repeated: {repeats}\n"
        )

    # Reserve room for the longest possible counters before choosing any lines.
    remaining = budget - len(heading(total) + str(total))
    selected = {}
    duplicates = set()
    annotations = {}
    for group in groups:
        for positions in group.values():
            if len(positions) > 1:
                annotations[positions[0]] = f" [x{len(positions)}; last L{positions[-1] + 1}]"
                duplicates.update(positions[1:])

    def add(index, cap=480, allow_clip=True):
        nonlocal remaining
        if index in selected or index in duplicates or not 0 <= index < total or not lines[index].strip():
            return
        prefix = f"L{index + 1} | "
        suffix = annotations.get(index, "") + "\n"
        limit = min(cap, remaining) - len(prefix) - len(suffix)
        if limit < 16 or (not allow_clip and len(lines[index].encode("utf-8")) > limit):
            return
        row = prefix + clip(lines[index], min(480, limit)) + suffix
        remaining -= len(row.encode("utf-8"))
        selected[index] = row

    # Choose distinct errors before spending budget on surrounding output.
    errors, traces, warnings = ([positions[0] for positions in group.values()] for group in groups)
    for offset, index in enumerate(errors):
        # Reserve space for competing errors before clipping long diagnostic lines.
        cap = min(512, max(64, remaining // (len(errors) - offset)))
        add(index, cap)
    for index in traces:
        add(index, allow_clip=False)
    primary = errors + traces
    for distance in range(1, min(total, context) + 1):
        if remaining < 31:
            break
        for index in primary:
            add(index - distance, allow_clip=False)
            add(index + distance, allow_clip=False)
    for index in warnings:
        add(index)
    for offset in range(min(total, max(context, 1))):
        add(total - 1 - offset)
        add(offset)

    return heading(len(selected)) + "".join(selected[index] for index in sorted(selected))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logfile", help="input text file, or - for standard input")
    parser.add_argument("--budget", type=int, default=4096, help="maximum output size in UTF-8 bytes")
    parser.add_argument("--context", type=int, default=2, help="nearby lines to consider on each side")
    parser.add_argument("--encoding", default="utf-8-sig", help="input encoding (e.g. gb18030 or utf-16)")
    parser.add_argument("--match", action="append", default=[], metavar="REGEX",
                        help="treat extra case-insensitive matches as errors; may be repeated")
    args = parser.parse_args()
    try:
        data = sys.stdin.buffer.read() if args.logfile == "-" else Path(args.logfile).read_bytes()
        extra_patterns = tuple(re.compile(value, re.IGNORECASE) for value in args.match)
        report = summarize(data.decode(args.encoding), args.budget, args.context, extra_patterns)
    except (OSError, ValueError, LookupError, re.error) as error:
        parser.exit(2, f"FailSlice: {error}\n")
    sys.stdout.buffer.write(report.encode("utf-8"))


if __name__ == "__main__":
    main()
