#!/usr/bin/env python3
"""Pick the findings Claude may fix, and write them as a plain list for it.

Reads:   $REPORT     findings.json from the newest scan of the default branch
         $IDS        finding ids, comma or space separated, or "all" for every finding
Writes:  $OUT        markdown list for Claude (one section per finding)
Prints:  count=<n>, skipped=<n> and kinds=<text> lines for $GITHUB_OUTPUT

Never handed to Claude, because a person has to decide:
- licenses (keep the package or replace it is a business and legal choice),
- passwords and keys (the key must be changed where it was issued, not only removed from code).
"""
import json
import os
import re
import sys
from pathlib import Path

HUMAN_ONLY = {"gitleaks", "trufflehog"}


def plain(text):
    """Markdown links as their label: Claude reads paths, not URLs."""
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", str(text or "")).strip()


def pick(report, ids):
    findings = report.get("findings") or []
    wanted = None if ids.strip().lower() == "all" else {x for x in re.split(r"[\s,]+", ids) if x}
    chosen, skipped = [], []
    for f in findings:
        if wanted is not None and f.get("id") not in wanted:
            continue
        human = f.get("tool") in HUMAN_ONLY or str(f.get("title", "")).startswith("License risk:")
        (skipped if human else chosen).append(f)
    return chosen, skipped


def render(chosen):
    lines = ["# Findings to fix", ""]
    for n, f in enumerate(chosen, 1):
        lines += [
            f"## {n}. [{f.get('severity', 'unknown')}] {plain(f.get('title'))}",
            f"- id: {f.get('id')}",
            f"- tool: {f.get('tool')}",
            f"- where: {plain(f.get('where'))}",
            f"- what the scanner said: {plain(f.get('proof'))}",
            "",
        ]
    return "\n".join(lines)


if __name__ == "__main__":
    report = json.loads(Path(os.environ["REPORT"]).read_text())
    chosen, skipped = pick(report, os.environ.get("IDS", "all"))
    Path(os.environ["OUT"]).write_text(render(chosen))
    kinds = sorted({plain(f.get("title")).split(":")[-1].strip() for f in chosen})
    print(f"count={len(chosen)}")
    print(f"skipped={len(skipped)}")
    print(f"kinds={', '.join(kinds)[:300]}")
    sys.exit(0)
