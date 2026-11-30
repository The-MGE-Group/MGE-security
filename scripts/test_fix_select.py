#!/usr/bin/env python3
"""fix_select.py: Claude only gets the findings asked for, and never licenses or keys."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fix_select import pick, plain, render  # noqa: E402

REPORT = {
    "findings": [
        {"id": "a1", "tool": "opengrep", "severity": "medium", "title": "Risky code pattern: html-in-template-string",
         "where": "[src/a.ts line 3](https://github.com/o/r/blob/x/src/a.ts#L3)", "proof": "Rule matched", "fix": "x"},
        {"id": "b2", "tool": "opengrep", "severity": "high", "title": "Risky code pattern: insecure-innerhtml",
         "where": "src/b.tsx line 9", "proof": "p", "fix": "x"},
        {"id": "c3", "tool": "osv", "severity": "high", "title": "License risk: x@1 uses GPL-3.0", "where": "package-lock.json", "proof": "p", "fix": "x"},
        {"id": "d4", "tool": "gitleaks", "severity": "critical", "title": "Secret in code: aws-access-token", "where": "a.env", "proof": "p", "fix": "x"},
    ]
}

chosen, skipped = pick(REPORT, "all")
assert [f["id"] for f in chosen] == ["a1", "b2"], chosen
assert [f["id"] for f in skipped] == ["c3", "d4"], "licenses and keys are never handed to Claude"

chosen, skipped = pick(REPORT, "b2, c3 zz")
assert [f["id"] for f in chosen] == ["b2"] and [f["id"] for f in skipped] == ["c3"]

chosen, _ = pick(REPORT, "")
assert chosen == [], "no ids means nothing, never everything"

assert plain("[src/a.ts line 3](https://x/y)") == "src/a.ts line 3"
text = render(pick(REPORT, "a1")[0])
assert "- where: src/a.ts line 3" in text and "https://" not in text, text
print("fix_select: ok")
