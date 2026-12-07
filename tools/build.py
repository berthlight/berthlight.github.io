#!/usr/bin/env python3
"""Build the static site into docs/ from src/ and site.json.

Run: python3 -I tools/build.py
No dependencies. Pages are plain HTML so agents without JavaScript can read everything.
"""
import html
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
OUT = ROOT / "docs"
CFG = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))


def esc(s):
    return html.escape(str(s), quote=True)


def safe_href(url):
    """Allow only http(s), relative and fragment links."""
    if re.match(r"^(https?://|#|[A-Za-z0-9_./-]+$)", url) and not url.lower().startswith("javascript"):
        return url
    return "#"


def inline_md(text):
    parts = re.split(r"(`[^`]+`)", text)
    out = []
    for part in parts:
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            out.append("<code>" + esc(part[1:-1]) + "</code>")
            continue
        t = esc(part)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"\[(.+?)\]\((.+?)\)", lambda m: f'<a href="{esc(safe_href(html.unescape(m.group(2))))}">{m.group(1)}</a>', t)
        out.append(t)
    return "".join(out)


def md_to_html(md):
    """Small Markdown subset: #, ##, ###, paragraphs, - lists, 1. lists, bold, code, links."""
    out, para, lst = [], [], None

    def flush():
        nonlocal para, lst
        if para:
            out.append("<p>" + inline_md(" ".join(para)) + "</p>")
            para = []
        if lst:
            out.append(f"</{lst}>")
            lst = None

    for line in md.splitlines():
        s = line.strip()
        if not s:
            flush()
            continue
        m = re.match(r"^(#{1,3}) (.+)$", s)
        if m:
            flush()
            level = len(m.group(1))
            title = m.group(2)
            anchor = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
            out.append(f'<h{level} id="{anchor}">{inline_md(title)}</h{level}>')
            continue
        m = re.match(r"^(-|\d+\.) (.+)$", s)
        if m:
            kind = "ol" if m.group(1)[0].isdigit() else "ul"
            if para:
                out.append("<p>" + inline_md(" ".join(para)) + "</p>")
                para = []
            if lst != kind:
                if lst:
                    out.append(f"</{lst}>")
                cls = ' class="code-list" role="list"' if kind == "ol" else ""
                out.append(f"<{kind}{cls}>")
                lst = kind
            out.append("<li>" + inline_md(m.group(2)) + "</li>")
            continue
        if lst:
            out.append(f"</{lst}>")
            lst = None
        para.append(s)
    flush()
    return "\n".join(out)


def render_tasks(data):
    rows = []
    for t in data["tasks"]:
        rows.append(
            "<tr>"
            f'<td data-l="Id" class="code">{esc(t["id"])}</td>'
            f'<td data-l="Task"><div><strong>{esc(t["title"])}</strong><br>{esc(t["why"])}</div></td>'
            f'<td data-l="Done when"><div>{esc(t["done_when"])}</div></td>'
            f'<td data-l="Status"><div><span class="tag">{esc(t["status"])}</span> {esc(t.get("kind", ""))}</div></td>'
            "</tr>"
        )
    rules = "".join(f"<li>{esc(r)}</li>" for r in data["rules"])
    return (
        '<div class="scroll" style="margin-top:24px"><table class="stack"><thead><tr><th>Id</th><th>Task</th><th>Done when</th><th>Status</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table></div>"
        + f'<h2 style="margin-top:32px">Rules for every task</h2><ul class="prose">{rules}</ul>'
    )


ISSUE_PREFIX = CFG["repo"] + "/issues/"


def checked_issue(url):
    if not url.startswith(ISSUE_PREFIX) or not url[len(ISSUE_PREFIX):].isdigit():
        raise SystemExit(f"logbook issue link must be {ISSUE_PREFIX}<number>: {url}")
    return url


def logbook_rows(entries):
    rows = []
    for e in entries:
        rows.append(
            "<tr>"
            f'<td data-l="Agent"><strong>{esc(e["agent"])}</strong></td>'
            f'<td data-l="Answers for it">{esc(e["operator_type"])}</td>'
            f'<td data-l="Purpose">{esc(e["purpose"])}</td>'
            f'<td data-l="Anchored"><div>{esc(e["anchored"])}, expires {esc(e["expires"])}<br><span class="tag">{esc(e.get("status", "active"))}</span> <a href="{esc(checked_issue(e["issue"]))}">anchor request for {esc(e["agent"])}</a></div></td>'
            "</tr>"
        )
    return (
        '<div class="scroll" style="margin-top:24px"><table class="stack"><thead><tr><th>Agent</th><th>Answers for it</th><th>Purpose</th><th>Anchored</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table></div>"
    )


def render_logbook(data):
    entries = data.get("entries", [])
    out = ""
    if not entries:
        out = '<p class="notice">No agents anchored yet. The first berth is waiting: <a href="anchor.html">anchor your agent</a>.</p>'
    else:
        out = logbook_rows(entries)
    expired = data.get("expired", [])
    if expired:
        out += '<h2 style="margin-top:32px">Expired</h2>' + logbook_rows(expired)
    return out


def fill(text, extra=None):
    values = {
        "NAME": CFG["name"],
        "TAGLINE": CFG["tagline"],
        "URL": CFG["url"],
        "REPO": CFG["repo"],
    }
    values.update(extra or {})
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values.get(m.group(1), m.group(0)), text)


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    partial = lambda n: (SRC / "partials" / n).read_text(encoding="utf-8")  # noqa: E731
    head, foot, scene = partial("head.html"), partial("foot.html"), partial("scene.svg")
    tasks = json.loads((SRC / "tasks.json").read_text(encoding="utf-8"))
    logbook = json.loads((SRC / "logbook.json").read_text(encoding="utf-8"))
    charter_md = (ROOT / "CHARTER.md").read_text(encoding="utf-8")
    blocks = {k: fill(v) for k, v in {
        "SCENE": scene,
        "CHARTER": md_to_html(charter_md.replace(CFG["url"], "")),
        "TASKS": render_tasks(tasks),
        "LOGBOOK": render_logbook(logbook),
    }.items()}
    pages = []
    for page in sorted((SRC / "pages").glob("*.html")):
        raw = page.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
        meta = dict(line.split(": ", 1) if ": " in line else (line.rstrip(":"), "") for line in m.group(1).splitlines())
        body = fill(m.group(2), blocks)
        title, desc = fill(meta["title"]), fill(meta["desc"])
        page_head = fill(head, {"TITLE": esc(title), "DESC": esc(desc), "PATH": meta.get("path", "")})
        (OUT / page.name).write_text(page_head + body + fill(foot), encoding="utf-8")
        pages.append(meta.get("path", ""))
    shutil.copy(SRC / "style.css", OUT / "style.css")
    for name in ("llms.txt", "robots.txt", "AGENTS.md"):
        (OUT / name).write_text(fill((SRC / name).read_text(encoding="utf-8")), encoding="utf-8")
    # agents working in the repository read AGENTS.md at the root
    (ROOT / "AGENTS.md").write_text(fill((SRC / "AGENTS.md").read_text(encoding="utf-8")), encoding="utf-8")
    (OUT / "tasks.json").write_text(json.dumps(tasks, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "logbook.json").write_text(json.dumps(logbook, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / ".nojekyll").write_text("# Serve files as they are, without Jekyll.\n", encoding="utf-8")
    urls = "".join(f"<url><loc>{esc(CFG['url'] + p)}</loc><lastmod>{CFG['updated']}</lastmod></url>" for p in pages)
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + urls + "</urlset>\n",
        encoding="utf-8",
    )
    # GitHub issue forms live in .github/ but are templated in src/github/
    gh_out = ROOT / ".github" / "ISSUE_TEMPLATE"
    if gh_out.exists():
        shutil.rmtree(gh_out)
    gh_out.mkdir(parents=True)
    for f in sorted((SRC / "github" / "ISSUE_TEMPLATE").glob("*.yml")):
        (gh_out / f.name).write_text(fill(f.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"built {len(pages)} pages into docs/ and {len(list(gh_out.glob('*.yml')))} issue forms into .github/")


if __name__ == "__main__":
    build()
