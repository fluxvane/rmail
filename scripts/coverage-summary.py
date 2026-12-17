#!/usr/bin/env python3
"""How much of the app's own code the tests reach, as Markdown, from an lcov report.

    scripts/coverage.sh --lcov --output-path target/lcov.info
    scripts/coverage-summary.py target/lcov.info     # the total, then each file
    scripts/coverage-summary.py --check              # this script's own test

Only the code the app runs counts: a file's lines before its test module (`#[cfg(test)]`
then `mod … {`), and no `*_tests.rs` file. CI puts the summary on each run's page.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_MODULE = re.compile(r"(pub(\([^)]*\))? )?mod \w+ \{$")


def hits(lcov):
    """Each file's lines in the report: line number to how often it ran."""
    files, lines = {}, None
    for line in lcov.splitlines():
        if line.startswith("SF:"):
            lines = files.setdefault(line[3:], {})
        elif line.startswith("DA:") and lines is not None:
            number, count = line[3:].split(",")[:2]
            lines[int(number)] = int(count)
    return files


def test_module_at(source):
    """The line number where the file's test module starts, or None."""
    lines = source.splitlines()
    for number, (line, next_line) in enumerate(zip(lines, lines[1:]), 1):
        if line.strip() == "#[cfg(test)]" and TEST_MODULE.match(next_line.rstrip()):
            return number
    return None


def counted(files, read):
    """(file, lines reached, lines) for each of the app's files, `read` giving its source."""
    rows = []
    for path, lines in files.items():
        name = Path(path).name
        if "/src/" not in path or name.endswith("_tests.rs") or name == "tests.rs":
            continue
        end = test_module_at(read(path))
        kept = [count for number, count in lines.items() if end is None or number < end]
        rows.append((path, sum(1 for count in kept if count > 0), len(kept)))
    return rows


def markdown(rows):
    reached = sum(r for _, r, _ in rows)
    total = sum(n for _, _, n in rows)
    share = 100 * reached / max(total, 1)
    out = [
        f"**Tests reach {share:.2f}% of the app's code** ({reached:,} of {total:,} lines).",
        "",
        "<details><summary>By file, most lines left first</summary>",
        "",
        "| File | Reached | Lines | % |",
        "|---|---:|---:|---:|",
    ]
    for path, r, n in sorted(rows, key=lambda row: (row[1] - row[2], row[0])):
        out.append(f"| `{shown(path)}` | {r:,} | {n:,} | {100 * r / max(n, 1):.1f}% |")
    out += ["", "</details>"]
    return "\n".join(out)


def shown(path):
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return path


def check():
    source = "fn a() {}\n#[cfg(test)]\npub fn helper() {\n}\nfn b() {}\n#[cfg(test)]\nmod tests {\n}\n"
    assert test_module_at(source) == 6, "a test function is app code; the module is not"
    lcov = "SF:/r/src/a.rs\nDA:1,3\nDA:3,0\nDA:5,0\nDA:7,9\nend_of_record\nSF:/r/src/a_tests.rs\nDA:1,1\n"
    rows = counted(hits(lcov), lambda path: source)
    assert rows == [("/r/src/a.rs", 1, 3)], rows
    assert "33.33%" in markdown(rows)
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
    elif len(sys.argv) == 2:
        report = Path(sys.argv[1]).read_text()
        print(markdown(counted(hits(report), lambda path: Path(path).read_text())))
    else:
        sys.exit(__doc__)
