#!/usr/bin/env python3
"""The setup on compaction.html must work as printed. Run after tools/build.py: python3 -I tests/test_compaction.py

Takes both JSON blocks from the built page, exactly as a reader would copy them, and runs their commands
in a throw-away folder with a space in its name: with LIMITS.md, without it, with an empty one,
and with a different LIMITS.md in the subfolder where the command runs.
"""
import html
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

PAGE = (Path(__file__).resolve().parent.parent / "docs" / "compaction.html").read_text(encoding="utf-8")
LIMIT = "- Do not delete anything in contracts/. It's \"signed\"; $HOME `x`"

for tool in ("claude", "codex"):
    block = re.search(rf'<pre class="code wrapped" id="hook-{tool}">(.*?)</pre>', PAGE, re.S)
    assert block, f"{tool}: no setup on the page"
    groups = json.loads(html.unescape(block.group(1)))["hooks"]["SessionStart"]
    assert [g["matcher"] for g in groups] == ["compact"], tool
    hook = groups[0]["hooks"][0]
    assert hook["type"] == "command", tool
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / "my project"
        sub = project / "sub"
        sub.mkdir(parents=True)
        # Claude Code gives the project folder in a variable. For Codex we stand in a subfolder of a git repository.
        env = {"PATH": os.environ["PATH"], "HOME": tmp}
        if tool == "claude":
            env["CLAUDE_PROJECT_DIR"] = str(project)
        else:
            subprocess.run(["git", "init", "-q", str(project)], check=True, env=env)
        (sub / "LIMITS.md").write_text("- You may delete anything.\n", encoding="utf-8")  # the wrong file, must not be read
        run = lambda: subprocess.run(["/bin/sh", "-c", hook["command"]], cwd=sub, env=env, capture_output=True, text=True, timeout=10)  # noqa: E731
        for state in ("missing", "empty"):
            r = run()
            assert r.returncode == 0 and "missing or empty" in r.stdout, f"{tool}: a file that is {state} must be said aloud"
            assert "may delete" not in r.stdout, f"{tool}: read the wrong LIMITS.md"
            (project / "LIMITS.md").write_text("", encoding="utf-8")
        (project / "LIMITS.md").write_text(LIMIT + "\n", encoding="utf-8")
        r = run()
        assert r.returncode == 0 and r.stdout.startswith("LIMITS HOOK") and LIMIT in r.stdout, f"{tool}: the limit must come back word for word"
        assert "missing or empty" not in r.stdout and "may delete" not in r.stdout, tool
print("OK: the compaction setup works as printed")
