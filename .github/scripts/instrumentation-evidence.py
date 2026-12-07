#!/usr/bin/env python3
"""Convert raw AndroidJUnitRunner status records to JUnit with explicit skips."""
from collections import Counter
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET


def records(raw):
    statuses = {0: "pass", -1: "error", -2: "failure", -3: "skipped", -4: "skipped"}
    tests, state = {}, {}
    for line in raw.splitlines():
        if line.startswith("INSTRUMENTATION_STATUS: "):
            key, _, value = line.removeprefix("INSTRUMENTATION_STATUS: ").partition("=")
            state[key] = value
        elif line.startswith("INSTRUMENTATION_STATUS_CODE: "):
            code = int(line.split(": ", 1)[1])
            if code in statuses:
                key = (state["class"], state["test"])
                if key in tests:
                    raise ValueError("Duplicate terminal instrumentation status")
                tests[key] = (statuses[code], state.get("stack", ""))
            state = {}
    ok = re.search(r"^OK \((\d+) tests?\)$", raw, re.M)
    failed = re.search(r"^Tests run:\s*(\d+),\s*Failures:\s*(\d+)", raw, re.M)
    errors = sum(status in {"error", "failure"} for status, _ in tests.values())
    expected = (ok and not errors and int(ok[1]) == len(tests)) or (
        failed and int(failed[1]) == len(tests) and int(failed[2]) == errors
    )
    if not expected or "INSTRUMENTATION_CODE: -1" not in raw:
        raise ValueError("Instrumentation did not complete with matching runner totals")
    return tests


def main():
    directory = Path(sys.argv[1])
    tests = records((directory / "instrumentation.txt").read_text(encoding="utf-8", errors="replace"))
    counts = Counter(status for status, _ in tests.values())
    suite = ET.Element("testsuite", name="AndroidJUnitRunner", tests=str(len(tests)),
                       failures=str(counts["failure"]), errors=str(counts["error"]), skipped=str(counts["skipped"]))
    for (classname, name), (status, stack) in tests.items():
        node = ET.SubElement(suite, "testcase", classname=classname, name=name)
        if status != "pass":
            ET.SubElement(node, status).text = stack
    ET.ElementTree(suite).write(directory / "instrumentation.xml", encoding="utf-8", xml_declaration=True)
    summary = f"PASS={counts['pass']} SKIP={counts['skipped']} FAIL={counts['failure']} ERROR={counts['error']}"
    (directory / "test-counts.txt").write_text(summary + "\n", encoding="utf-8")
    print(summary)
    return int(not counts["pass"] or bool(counts["failure"] or counts["error"]))


if __name__ == "__main__":
    sys.exit(main())
