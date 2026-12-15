#!/usr/bin/env python3
"""Render a conservative, bounded Markdown summary of synthetic browser evidence."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCENARIOS = frozenset({"baseline", "dst_fall", "dst_spring", "mixed_offsets"})
NEGATIVE = frozenset(
    {
        "missing_manifest_pin_no_requests",
        "mismatched_manifest_pin_no_wheel",
        "cancel_pending_manifest",
        "cancel_pending_wheel",
        "modified_wheel_sha256_rejected",
    }
)
BROWSERS = frozenset({"chromium", "firefox", "webkit"})


def strict_receipt_json(raw: bytes) -> dict[str, object]:
    """Refuse ambiguous members and non-JSON numeric constants."""

    def object_pairs(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError("Duplicate JSON member")
            out[key] = value
        return out

    def reject_constant(_value):
        raise ValueError("Non-JSON numeric constant")

    data = json.loads(raw.decode("utf-8"), object_pairs_hook=object_pairs, parse_constant=reject_constant)
    if not isinstance(data, dict):
        raise ValueError("Receipt must be a JSON object")
    return data


def read_raw_receipt(path: Path, limit: int = 256 * 1024) -> dict[str, object]:
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Receipt exceeds size limit")
    return strict_receipt_json(raw)


def validated(
    data: dict[str, object],
    expected_commit: str | None = None,
    expected_browser: str | None = None,
) -> tuple[bool, str]:
    if data.get("evidence_schema") != "energydata.workbench.manual-browser-smoke.v1":
        return False, "Unknown evidence schema"
    if data.get("classification") != "internal-synthetic-unattested":
        return False, "Untrusted evidence classification"
    if data.get("synthetic_only") is not True:
        return False, "Synthetic-only constraint missing"
    browser = data.get("browser")
    if not isinstance(browser, str) or browser not in BROWSERS:
        return False, "Unknown browser"
    commit = data.get("source_commit")
    if commit is not None and (
        not isinstance(commit, str) or re.fullmatch(r"[0-9a-f]{40}", commit) is None
    ):
        return False, "Invalid source commit"
    if expected_commit is not None:
        if re.fullmatch(r"[0-9a-f]{40}", expected_commit) is None:
            return False, "Invalid expected source commit"
        if commit != expected_commit:
            return False, "Evidence does not match workflow source commit"
    if expected_browser is not None and browser != expected_browser:
        return False, "Evidence does not match selected browser"
    digest = data.get("wheel_sha256")
    if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
        return False, "Wheel digest absent"
    if data.get("result") != "PASS" or data.get("page_errors") != []:
        return False, "Browser smoke is not a recorded pass"
    scenarios = data.get("cases")
    if not isinstance(scenarios, list) or len(scenarios) != 4:
        return False, "Four scenarios required"
    if any(not isinstance(item, dict) for item in scenarios):
        return False, "Malformed scenario entries"
    scenario_names = [item.get("scenario") for item in scenarios]
    if any(not isinstance(name, str) for name in scenario_names):
        return False, "Malformed scenario identifier"
    if set(scenario_names) != SCENARIOS:
        return False, "Unexpected scenario set"
    if any(
        not isinstance(item, dict)
        or item.get("status") != "PASS"
        or item.get("parity") != "PASS"
        or item.get("export") != "PASS"
        or type(item.get("field_differences")) is not int
        or item.get("field_differences") != 0
        for item in scenarios
    ):
        return False, "Scenario parity or export failed"
    negative = data.get("negative_checks")
    if not isinstance(negative, list) or len(negative) != len(NEGATIVE):
        return False, "Required negative checks absent"
    if any(not isinstance(item, str) for item in negative):
        return False, "Malformed negative check"
    if set(negative) != NEGATIVE:
        return False, "Required negative checks absent"
    return True, "PASS"


def summary(
    data: dict[str, object],
    expected_commit: str | None = None,
    expected_browser: str | None = None,
) -> str:
    ok, reason = validated(data, expected_commit, expected_browser)
    # No raw URL, host, path, customer or free-text browser error is rendered.
    lines = [
        "## WEB-13 synthetic-only real-browser smoke",
        f"- Verification: **{'PASS' if ok else 'NOT VERIFIED'}**",
        "- Evidence scope: internal, synthetic, not publisher-attested",
    ]
    if ok:
        lines.extend(
            [
                f"- Browser: `{data['browser']}` (Linux runner; not iOS Safari)",
                "- Scenarios: four independent Python parity checks and four JSON export checks",
                "- Security negatives: five completed checks",
                f"- Wheel SHA-256: `{data['wheel_sha256']}`",
                f"- Source commit: `{data['source_commit']}`"
                if data.get("source_commit") is not None
                else "- Source commit: not supplied (local test)",
                "- Manual review of runtime network hosts, signed provenance, privacy and accessibility remains required.",
            ]
        )
    else:
        lines.append(f"- Reason: {reason}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", type=Path)
    parser.add_argument("--expected-commit", help="require receipt commit to match this SHA")
    parser.add_argument("--expected-browser", choices=sorted(BROWSERS))
    args = parser.parse_args(argv)
    try:
        document = read_raw_receipt(args.file)
    except (OSError, ValueError, UnicodeError, RecursionError) as exc:
        print(f"WEB-13 evidence invalid: {exc}", file=sys.stderr)
        return 2
    print(summary(document, args.expected_commit, args.expected_browser), end="")
    return 0 if validated(document, args.expected_commit, args.expected_browser)[0] else 1


if __name__ == "__main__":
    sys.exit(main())
