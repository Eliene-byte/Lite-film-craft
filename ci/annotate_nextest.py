#!/usr/bin/env python3
"""Turn a nextest log into check-run annotations.

GitHub keeps ten annotations per step and 1024 characters per annotation, so the log has to be
summarised rather than echoed: the three first failures carry their message, and the remaining
names are packed into as few annotations as fit.

Usage: ci/annotate_nextest.py /tmp/nextest.log
"""

from __future__ import annotations

import re
import sys

ANSI = re.compile(r"\x1b\[[0-9;]*m")
FAIL = re.compile(r"^\s+FAIL \[.*?\) (.*)$")
# Lines that nextest prints around a test's own output and that say nothing about the failure.
NOISE = re.compile(r"^(?:[-─—]{2,}.*|running \d+ test|test .* \.\.\. |failures:|Failures:|\s*$)")
# The block after this header holds what the test printed to stderr: the panic or the assertion.
STDERR_HEAD = re.compile(r"^\s*[-─—]+\s*stderr\b", re.IGNORECASE)
# Lines worth keeping even before that header, when the log interleaves them.
CAUSE = re.compile(r"(panicked at|assertion|assert_eq|left:|right:|Error:|error:|differs|expected|unavailable|missing)")
MAX_ANNOTATION = 900
MAX_ANNOTATIONS = 9


def esc(text: str) -> str:
    """Escape a message for a workflow command (a raw newline would end the annotation)."""
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def read(path: str) -> list[str]:
    try:
        with open(path, errors="replace") as log:
            return [ANSI.sub("", line) for line in log]
    except FileNotFoundError:
        return []


def failures(lines: list[str]) -> list[dict[str, object]]:
    """Each failing test with the first few lines that explain it."""
    found: list[dict[str, object]] = []
    current: dict[str, object] | None = None
    in_stderr = False
    for line in lines:
        match = FAIL.match(line)
        if match:
            # "binary test::function" or "binary::it test::function": keep the whole name.
            current = {"name": match.group(1).strip().replace(" ", " :: "), "detail": []}
            found.append(current)
            in_stderr = False
            continue
        if current is None:
            continue
        # A summary block ends the test's output.
        if line.startswith("    Summary") or line.startswith("   Canceling"):
            current = None
            continue
        if STDERR_HEAD.match(line):
            in_stderr = True
            continue
        detail: list[str] = current["detail"]  # type: ignore[assignment]
        if NOISE.match(line) or len(detail) >= 4:
            continue
        # Prefer the panic itself; stdout sections only supply a line when nothing else does.
        if CAUSE.search(line):
            detail.append(line.strip())
        elif in_stderr and detail:
            detail[-1] += " " + line.strip()
    return found


def emit(kind: str, title: str, message: str) -> None:
    print(f"::{kind} title={title}::{esc(message[:MAX_ANNOTATION])}")


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else "/tmp/nextest.log"
    found = failures(read(path))
    if not found:
        return 0

    # The first failures carry their output: a missing adapter and a pixel mismatch need it.
    for test in found[:3]:
        detail = " | ".join(test["detail"]) or "(no output captured)"  # type: ignore[arg-type]
        emit("error", f"FAIL {str(test['name']).replace('::', ':')}", detail)

    # The rest are named, packed into as few annotations as the ten-annotation budget allows.
    rest = [str(test["name"]) for test in found[3:]]
    budget = MAX_ANNOTATIONS - 3
    chunks: list[list[str]] = [[]]
    used = 0
    for name in rest:
        if used + len(name) + 2 > MAX_ANNOTATION and chunks[-1]:
            if len(chunks) == budget:
                chunks[-1].append(f"… and {len(rest) - sum(len(c) for c in chunks)} more")
                break
            chunks.append([])
            used = 0
        chunks[-1].append(name)
        used += len(name) + 2
    for chunk in chunks:
        if chunk:
            emit("error", f"{len(found)} tests failed", ", ".join(chunk))

    print(f"::notice title=failing tests::{len(found)} in this run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
