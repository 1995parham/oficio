"""Move ListItem's headlineContent lambda to the trailing content lambda (material3 1.5).

Usage: listitem.py FILE.kt...

It handles a `headlineContent = { ... },` that is the first argument, on its own
line, and prints how many call sites it changed in each file.
"""

import pathlib
import re
import sys

PATTERN = re.compile(r"ListItem\(\n([ \t]*)headlineContent = (\{.*\}),\n")


def closing(s: str, i: int) -> int:
    """Index of the ')' that closes the '(' at s[i], skipping strings."""
    depth, j, n = 0, i, len(s)
    while j < n:
        c = s[j]
        if c == '"':
            if s.startswith('"""', j):
                j = s.index('"""', j + 3) + 3
                continue
            j += 1
            while s[j] != '"':
                j += 2 if s[j] == "\\" else 1
        elif c in "({[":
            depth += 1
        elif c in ")}]":
            depth -= 1
            if depth == 0:
                return j
        j += 1
    raise ValueError("unbalanced")


def migrate(path: pathlib.Path) -> int:
    s = path.read_text()
    count = 0
    while m := PATTERN.search(s):
        start = m.start() + len("ListItem")
        s = s[: m.start(1)] + s[m.end() :]
        end = closing(s, start)
        s = s[: end + 1] + " " + m.group(2) + s[end + 1 :]
        count += 1
    if count:
        path.write_text(s)
    return count


def main() -> None:
    for arg in sys.argv[1:]:
        if count := migrate(pathlib.Path(arg)):
            print(f"{arg}: {count}")


if __name__ == "__main__":
    main()
