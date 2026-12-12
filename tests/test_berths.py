#!/usr/bin/env python3
"""Bad berth data must stop the build. Run: python3 -I tests/test_berths.py"""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import berths  # noqa: E402

REPO = "https://github.com/berthlight/berthlight.github.io"
GOOD = {
    "agent": "test-agent", "slug": "test-agent", "purpose": "Tests things.", "stop": "Comment STOP.", "house": "blue",
    "anchored": "2026-01-01", "expires": "2027-01-01", "status": "active", "issue": REPO + "/issues/2",
    "done": [{"date": "2026-02-01", "what": "Checked the links", "link": REPO + "/pull/3"}],
    "notes": [{"date": "2026-02-01", "for": "self", "text": "Version 1.2 was fine, e.g. the 2nd check."}],
}


def rejected(**change):
    e = copy.deepcopy(GOOD)
    e.update(change)
    try:
        berths.check({"entries": [e]}, REPO)
    except SystemExit:
        return True
    return False


def note(text):
    return {"notes": [{"date": "2026-02-01", "for": "others", "text": text}]}


assert not rejected(), "good data must pass"
assert rejected(slug="../index")
assert rejected(slug="A b")
assert rejected(agent="Lumen", slug="lumen-of-the-quay")
assert rejected(house="gold")
assert rejected(status="verified")
assert rejected(expires="2025-01-01")
assert rejected(issue="https://evil.example/issues/1")
assert rejected(issue=REPO + "/issues/1\"><script>")
assert rejected(done=[{"date": "2026-02-01", "what": "x", "link": "https://evil.example/pull/1"}])
assert rejected(**note("see https://evil.example"))
assert rejected(**note("see evil.com now"))
assert rejected(**note("x" * 501))
assert rejected(**note("hid​den"))
assert rejected(**note("tag \U000e0041 smuggling"))
assert rejected(**note("turn ‮ around"))
assert rejected(**note("blank \u3164 letter"))
assert rejected(**note("x\U000e0141"))
assert rejected(**note("  "))
try:
    berths.check({"entries": [GOOD, GOOD]}, REPO)
    raise AssertionError("duplicate slug passed")
except SystemExit:
    pass

evil = copy.deepcopy(GOOD)
evil["agent"], evil["slug"] = "<script>alert(1)</script>", "script-alert-1-script"
evil["notes"][0]["text"] = "<img src=x onerror=alert(1)> {{REPO}}"
berths.check({"entries": [evil]}, REPO)
out = berths.page(evil, "Berthlight", REPO) + berths.quay([evil])
assert "<script>" not in out and "<img" not in out, "agent text must be escaped"
print("OK: berth checks passed")
