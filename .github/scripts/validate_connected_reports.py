#!/usr/bin/env python3
"""Validate JUnit XML reports for connected Android or JVM tests.

Exit codes: 2 missing/empty report directory; 3 zero tests; 4 all skipped;
5 failures/errors; 6 malformed XML or invalid suite counters.

Each <testcase> element is counted once per XML report tree. Nested suite-level
test counts are never summed. Repeated classname/name pairs are reported but
not discarded because they can represent parameterized cases, retries, or
separate report records.
"""
import argparse
import glob
import os
import sys
import xml.etree.ElementTree as ET


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("report_dir")
    parser.add_argument("--label", default="connected")
    parser.add_argument("--min-tests", type=int, default=1)
    args = parser.parse_args(argv)

    output = []

    def say(message):
        print(message)
        output.append(message)

    def finish(code, verdict):
        say(verdict)
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            try:
                with open(summary, "a", encoding="utf-8") as handle:
                    handle.write(
                        f"### Report validation: {args.label}\n\n```\n"
                        + "\n".join(output)
                        + "\n```\n"
                    )
            except OSError:
                pass
        return code

    say(f"LABEL={args.label}")
    say(f"REPORT_DIR={args.report_dir}")
    if not os.path.isdir(args.report_dir):
        return finish(2, "FAIL: report directory does not exist")

    files = sorted(glob.glob(os.path.join(args.report_dir, "**", "*.xml"), recursive=True))
    say(f"XML_FILES={len(files)}")
    if not files:
        return finish(2, "FAIL: no XML reports found")

    statuses = []
    seen_keys = set()
    duplicate_keys = 0
    attr_failures = 0
    attr_errors = 0
    ignored = 0
    parse_errors = 0
    leaf_suites = 0

    for path in files:
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as error:
            parse_errors += 1
            say(f"PARSE_ERROR {path}: {error}")
            continue

        if root.tag not in ("testsuite", "testsuites"):
            ignored += 1
            say(f"IGNORED (not JUnit XML) {path}")
            continue

        suites = list(root.iter("testsuite"))
        leaves = [suite for suite in suites if suite.find("testsuite") is None]
        leaf_suites += len(leaves)
        for suite in leaves:
            try:
                attr_failures += int(suite.attrib.get("failures", 0) or 0)
                attr_errors += int(suite.attrib.get("errors", 0) or 0)
            except ValueError:
                parse_errors += 1
                say(f"INVALID_SUITE_COUNTER {path}: {suite.attrib}")

        report_count = 0
        for testcase in root.iter("testcase"):
            report_count += 1
            key = (testcase.attrib.get("classname", ""), testcase.attrib.get("name", ""))
            if key in seen_keys:
                duplicate_keys += 1
            seen_keys.add(key)

            if testcase.find("error") is not None:
                status = "error"
            elif testcase.find("failure") is not None:
                status = "fail"
            elif testcase.find("skipped") is not None:
                status = "skip"
            else:
                status = "pass"
            statuses.append(status)
        say(f"REPORT {path} testcases={report_count}")

    total = len(statuses)
    skipped = statuses.count("skip")
    case_failures = statuses.count("fail")
    case_errors = statuses.count("error")
    failures = max(case_failures, attr_failures)
    errors = max(case_errors, attr_errors)
    executed = total - skipped
    passed = max(0, total - skipped - case_failures - case_errors)

    say(
        f"LEAF_SUITES={leaf_suites} IGNORED_XML={ignored} "
        f"PARSE_ERRORS={parse_errors} DUPLICATE_CLASSNAME_NAME_PAIRS={duplicate_keys}"
    )
    say(
        f"TOTAL={total} EXECUTED={executed} PASSED={passed} "
        f"FAILURES={failures} ERRORS={errors} SKIPPED={skipped}"
    )

    if parse_errors:
        return finish(6, "FAIL: malformed XML or invalid suite counters")
    if total < 1:
        return finish(3, "FAIL: zero tests in reports")
    if total < args.min_tests:
        return finish(3, f"FAIL: total {total} < required minimum {args.min_tests}")
    if executed < 1:
        return finish(4, "FAIL: all tests were skipped")
    if failures or errors:
        return finish(5, "FAIL: failures or errors present")
    return finish(0, "PASS (reports valid; not an A2 sign-off)")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
