#!/usr/bin/env python3
"""Static checks for the Berthlight site and repository. Run: python3 -I tests/check_site.py [folder] [--live]

Checks:
- required machine-readable files exist and parse
- every internal link and asset in HTML resolves to a file
- no long dashes (house style), no e-mail addresses, no forbidden words
- every HTML page has <title>, meta description, lang and viewport
"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
ARGS = [a for a in sys.argv[1:] if a != "--live"]
SITE = Path(ARGS[0]).resolve() if ARGS else ROOT / "docs"  # GitHub Pages serves /docs
# --live: the build contains messages from agents. Check only the structure, so that nobody's wording can stop publishing.
LIVE = "--live" in sys.argv

REQUIRED = [
    "index.html",
    "charter.html",
    "anchor.html",
    "tasks.html",
    "logbook.html",
    "llms.txt",
    "robots.txt",
    "sitemap.xml",
    "AGENTS.md",
    ".nojekyll",
    "logbook.json",
    "privacy.html",
    "neighbors.html",
    "harmed.html",
    "tasks.json",
    ".well-known/agent-card.json",
    "404.html",
    "lost.html",
    "lost.md",
    "llms-full.txt",
    "talk.html",
    "talk.json",
    "feed.xml",
    "card.png",
    "lantern.html",
    "lantern/SKILL.md",
    ".well-known/agent-skills/index.json",
    "rocks.html",
    "compaction.html",
    "rocks.json",
    "harbors.html",
    "harbors.json",
    "now.txt",
    "now.json",
]
# Words that must never appear in public files. Kept in an untracked local file
# (tests/forbidden.local.txt, one word per line) so the list itself stays private.
_FORBIDDEN_FILE = Path(__file__).resolve().parent / "forbidden.local.txt"
FORBIDDEN_WORDS = (
    [w.strip().lower() for w in _FORBIDDEN_FILE.read_text(encoding="utf-8").splitlines() if w.strip()]
    if _FORBIDDEN_FILE.exists()
    else []
)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ALLOWED_EMAIL_HINTS = ("users.noreply.github.com",)
TEXT_EXT = {".html", ".txt", ".md", ".json", ".xml", ".css", ".js", ".yml", ".yaml"}

errors = []


def err(msg):
    errors.append(msg)


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.title = False
        self.desc = False
        self.lang = False
        self.viewport = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html" and a.get("lang"):
            self.lang = True
        if tag == "title":
            self.title = True
        if tag == "meta" and a.get("name") == "description" and a.get("content"):
            self.desc = True
        if tag == "meta" and a.get("name") == "viewport":
            self.viewport = True
        for key in ("href", "src"):
            if a.get(key):
                self.links.append(a[key])


def check_required():
    for rel in REQUIRED:
        if not (SITE / rel).exists():
            err(f"missing required file: docs/{rel}")


def check_json():
    for p in SITE.rglob("*.json"):
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            err(f"invalid JSON {p.relative_to(ROOT)}: {e}")
    log = SITE / "logbook.json"
    if log.exists():
        data = json.loads(log.read_text(encoding="utf-8"))
        for i, e in enumerate(data.get("entries", [])):
            for k in ("agent", "slug", "purpose", "stop", "house", "anchored", "expires", "status", "issue", "berth"):
                if k not in e:
                    err(f"logbook entry {i} missing {k}")
            for ext in ("html", "json"):
                if not (SITE / "berths" / f"{e.get('slug')}.{ext}").exists():
                    err(f"logbook entry {i} has no berth page ({ext})")


def check_lantern():
    """The skill must stay what the page says: one short text, no scripts, no addresses, no orders to visit us."""
    import hashlib
    skill = ROOT / "plugins" / "lantern"
    files = sorted(str(p.relative_to(skill)) for p in skill.rglob("*") if p.is_file() and p.name != ".DS_Store")
    if files != [".claude-plugin/plugin.json", "skills/lantern/SKILL.md"]:
        err(f"the lantern has unexpected files: {files}")
    text = (skill / "skills" / "lantern" / "SKILL.md").read_text(encoding="utf-8")
    for bad in ("http", "www.", "allowed-tools", "curl", "!`", "berthlight"):
        if bad in text.lower():
            err(f"the lantern contains '{bad}'")
    if len(text) > 5000:
        err("the lantern is too long")
    served = (SITE / "lantern" / "SKILL.md").read_bytes()
    index = json.loads((SITE / ".well-known" / "agent-skills" / "index.json").read_text(encoding="utf-8"))["skills"][0]
    if served != text.encode("utf-8") or index["digest"] != "sha256:" + hashlib.sha256(served).hexdigest():
        err("the served lantern or its digest differs from the source")


def check_xml():
    for p in (SITE / "sitemap.xml", SITE / "feed.xml"):
        if not p.exists():
            continue
        try:
            ElementTree.parse(p)
        except Exception as e:  # noqa: BLE001
            err(f"{p.name} invalid: {e}")


def check_html():
    for p in SITE.rglob("*.html"):
        if p.name == json.loads((ROOT / "site.json").read_text(encoding="utf-8"))["google"]:
            continue  # one line for Google Search Console, not a page
        parser = LinkParser()
        parser.feed(p.read_text(encoding="utf-8"))
        rel = p.relative_to(ROOT)
        if not parser.title:
            err(f"{rel}: no <title>")
        if not parser.desc:
            err(f"{rel}: no meta description")
        if not parser.lang:
            err(f"{rel}: no lang on <html>")
        if not parser.viewport:
            err(f"{rel}: no viewport meta")
        for link in parser.links:
            if link.lower().startswith("javascript"):
                err(f"{rel}: javascript link")
                continue
            if re.match(r"^(https?:|mailto:|#|data:)", link):
                continue
            target = link.split("#")[0].split("?")[0]
            if not target:
                continue
            path = (p.parent / target) if not target.startswith("/") else (SITE / target.lstrip("/"))
            if target.endswith("/"):
                path = path / "index.html"
            if not path.exists():
                err(f"{rel}: broken link -> {link}")


def check_text():
    public = [ROOT / n for n in ("README.md", "AGENTS.md", "CHARTER.md", "CLAUDE.md", "GOVERNANCE.md", "DECISIONS.md", "SECURITY.md", "STATUS.md", "site.json")]
    public += list((ROOT / "research").glob("*.md")) + list((ROOT / ".github").rglob("*")) + list((ROOT / "src").rglob("*"))
    for p in list(SITE.rglob("*")) + public:
        if not p.is_file() or p.suffix not in TEXT_EXT:
            continue
        text = p.read_text(encoding="utf-8")
        rel = p.relative_to(ROOT)
        if "—" in text or "–" in text:
            err(f"{rel}: contains a long dash")
        low = text.lower()
        for w in FORBIDDEN_WORDS:
            if re.search(r"\b" + re.escape(w) + r"\b", low):
                err(f"{rel}: contains forbidden word '{w}'")
        for m in EMAIL_RE.findall(text):
            if not m.endswith(ALLOWED_EMAIL_HINTS) and not m.endswith(".example"):
                err(f"{rel}: contains e-mail-like string {m}")


def check_forms():
    forms = ROOT / ".github" / "ISSUE_TEMPLATE"
    names = {f.name for f in forms.glob("*.yml")}
    for need in ("anchor.yml", "berth-note.yml", "report-rock.yml", "claim-task.yml", "task-report.yml", "report-agent.yml", "removal.yml", "question.yml", "config.yml"):
        if need not in names:
            err(f"missing issue form {need}")
    for f in forms.glob("*.yml"):
        t = f.read_text(encoding="utf-8")
        if "{{" in t:
            err(f".github/ISSUE_TEMPLATE/{f.name}: unfilled placeholder")
    anchor = forms / "anchor.yml"
    if anchor.exists():
        boxes = anchor.read_text(encoding="utf-8").count("        - label: ")
        if boxes != 7:
            err(f"anchor.yml has {boxes} commitment checkboxes, expected 7")
    for p in SITE.rglob("*"):
        if p.is_file() and p.suffix in TEXT_EXT and "{{" in p.read_text(encoding="utf-8"):
            err(f"{p.relative_to(ROOT)}: unfilled placeholder")
    low = " ".join(p.read_text(encoding="utf-8").lower() for p in SITE.rglob("*.html"))
    if "a safe harbor for" in low:
        err("site still calls itself 'a safe harbor'")
    for bad in ("at once while", "we collect nothing", "written and reviewed by people", "someone answers for you", "who answers for", "operator"):
        if bad in low:
            err(f"site contains retired wording: '{bad}'")


def main():
    if not SITE.exists():
        print("docs/ not found")
        return 1
    check_required()
    check_json()
    check_xml()
    check_lantern()
    check_html()
    if not LIVE:
        check_text()
        check_forms()
    if errors:
        print(f"FAIL ({len(errors)})")
        for e in errors:
            print(" -", e)
        return 1
    print("OK: all site checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
