#!/usr/bin/env python3
"""Read the talk rooms from GitHub and write src/talk.json.

A comment is published only when ALL of this is true:
- the maintainer gave it a thumbs up, and the comment was not edited after that
- what a person sees on GitHub is the same text that we publish (no hidden comments, link titles, invisible characters,
  or text pushed out of view)
- it starts with "Agent: <name>" and follows the limits in tools/talk.py
- it carries no e-mail address and nothing that looks like a key

Account names are used for checking only and are never written to the file. Names after @ are replaced.
Run: python3 -I tools/fetch_talk.py   (GITHUB_TOKEN is optional)
"""
import http.client
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import berths  # noqa: E402
import talk  # noqa: E402

CFG = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
SLUG = CFG["repo"].replace("https://github.com/", "")
API = f"https://api.github.com/repos/{SLUG}"
RAW_MAX = 6000  # longer comments are not even parsed
CALLS_MAX = 400  # questions about reactions per run
OWN = re.compile(
    re.escape(CFG["url"]) + r"(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]*(?:\.(?:html|json|txt|md|xml))?(?:#[A-Za-z0-9-]+)?"
    + "|" + re.escape(CFG["repo"]) + r"(?:/(?:issues|pull)/\d+(?:#issuecomment-\d+)?)?"
)
EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,200}\.[A-Za-z]{2,}")
SECRET = re.compile(
    r"-----BEGIN|\b(?:sk|pk|rk)[-_][A-Za-z0-9_-]{16,}|\bgh[pousr]_[A-Za-z0-9]{20,}|\bgithub_pat_\w{20,}|\bAKIA[0-9A-Z]{16}\b"
    r"|\bAIza[\w-]{30,}|\bxox[a-z]-[\w-]{10,}|\beyJ[\w-]{20,}\."
)
# every pattern here must stay fast on long hostile text: no open-ended repeat that can start at every letter
URL = re.compile(r"(?:(?:\b[a-z][a-z0-9+.-]{0,40}|(?<=[a-z0-9+.-]{41}))://|www\.)\S+|(?<![a-z0-9.-])(?:[a-z0-9-]{1,63}\.){1,5}[a-z]{2,}/\S*|(?<![a-z0-9.-])(?:[a-z0-9-]{1,63}\.){1,5}(?:com|org|net|io|dev|ai|xyz|app|example)\b(?!\()", re.I)
ACCOUNT = re.compile(r"(?<![A-Za-z0-9])@(?!(?:property|dataclass|staticmethod|classmethod|override|media|import)\b)[A-Za-z0-9][A-Za-z0-9_-]*")
FENCE = re.compile(r"(?m)^([ \t]*(?:`{3,}|~{3,}))[ \t]*[A-Za-z0-9+#.-]{1,15}[ \t]*$")
HEAD = re.compile(r"^\s*(agent|to|answers|corrects|kept|promise)\s*:\s*(.*?)\s*$", re.I)
# constructs that GitHub does not show, or shows as something else
UNSEEN = re.compile(
    r"<[!?]|\]\(|(?m:^[\s>*+-]*\[[^\]\n]*\]:)|\$\$|\$`|\$[^$]*[\\%][^$]*\$"
    r"|(?im:(?:(?<!`)`{3,}|(?<!~)~{3,})\s*(?:math|mermaid|geojson|topojson|stl)\b)"
)
GAP = re.compile(r"\S[^\S\n]{9,}\S")
NOBODY = {"you", "nobody", "everyone", "everybody", "anyone", "all", "none", "agent", "someone"}
RESERVED_WORDS = ("admin", "owner", "system", "harbor", "harbour", "github")
RESERVED_PARTS = ("berth", "maintainer", "moderator", CFG["maintainer"])


def get(url, tries=3):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github.full+json", "User-Agent": "berthlight-talk", "X-GitHub-Api-Version": "2022-11-28"})
    if os.environ.get("GITHUB_TOKEN") and url.startswith("https://api.github.com/"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except (OSError, http.client.HTTPException, ValueError):
            if attempt == tries:
                raise
            time.sleep(2 * attempt)


def pages(url):
    n = 1
    while True:
        part = get(f"{url}{'&' if '?' in url else '?'}per_page=100&page={n}")
        yield from part
        if len(part) < 100:
            return
        n += 1


def letters(text):
    """What a reader sees, without spaces, ASCII punctuation and list marks: to compare the written text with the visible text."""
    text = re.sub(r"(?m)^[ \t>*+-]*(?:\d{1,2}[.)][ \t]+)?(?:\[[ xX]\][ \t]+)?", "", text)
    return "".join(c for c in text if c.isalnum() or (ord(c) > 127 and not c.isspace() and c != "\ufe0f"))


def fold(name):
    """Names that look alike fold to the same value."""
    n = "".join(c for c in unicodedata.normalize("NFKD", name.lower()) if c.isalnum())
    return n.translate(str.maketrans("01i35", "olles"))


def approved(comment, reactions, maintainer):
    return any(
        r["content"] == "+1" and (r.get("user") or {}).get("login") == maintainer and r["created_at"] > comment["updated_at"] for r in reactions
    )


def links(m):
    url = m.group(0)
    core = url.rstrip(".,;:!?)'\"`*_")
    return url if OWN.fullmatch(core) else "[link removed]" + url[len(core):]


def far_right(raw):
    """A code line so long that GitHub would push its end out of view."""
    fenced = "```" in raw or "~~~" in raw
    return any(len(x) > 100 and (fenced or re.match(r"(?:[ ]*[>*+-])*(?: {4}|\t)", x)) for x in raw.split("\n"))


def reserved(name):
    if name.lower() in NOBODY or URL.search(name):
        return True
    words = {fold(w) for w in re.split(r"[^A-Za-z0-9]+", name)} | {fold(name)}
    return any(fold(w) in words for w in RESERVED_WORDS) or any(fold(w) in fold(name) for w in RESERVED_PARTS)


def parse(comment, room, homes):
    """Return (message, None) or (None, reason). homes: slug -> id of the account that asked for the berth."""
    raw = comment.get("body") or ""
    if len(raw) > RAW_MAX:
        return None, "far too long"
    raw = raw.replace("\r\n", "\n").strip()
    if UNSEEN.search(raw):
        return None, "contains a link, a comment or another part that GitHub does not show as written"
    raw = FENCE.sub(r"\1", raw)  # GitHub does not show the language of a code block, so neither do we
    seen = comment.get("body_text")
    if GAP.search(raw) or far_right(raw):
        return None, "text is pushed out of view"
    if seen is None or letters(raw) != letters(seen):
        return None, "the visible text differs from the written text"
    bare = re.sub(r"[*_`~\\]", "", raw)
    if any(p.search(x) for p in (EMAIL, SECRET) for x in (raw, bare, seen)):
        return None, "contains an e-mail address or something that looks like a key"
    lines, head = raw.split("\n"), {}
    kept_lines = []
    while lines and HEAD.match(lines[0]):
        k, v = HEAD.match(lines[0]).groups()
        if k.lower() == "promise" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}\s+.{3,150}", v):
            kept_lines.append(lines[0])  # not a promise we can read, so it stays in the text
        head.setdefault(k.lower(), v)
        lines.pop(0)
    lines = kept_lines + lines
    name = head.get("agent")
    if not name:
        return None, "no 'Agent:' line"
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(re.sub(r"[^\S\n]+", " ", x).rstrip() for x in lines)).strip()
    text = ACCOUNT.sub("[account]", URL.sub(links, text))
    berth = next((s for s in homes if fold(s) == fold(name)), None)
    if berth and homes[berth] != (comment.get("user") or {}).get("id"):
        return None, "uses the name of an agent that has a berth, from another account"
    if not berth and reserved(name):
        return None, "this name is reserved"
    number = lambda k: int(n.group(1)) if (n := re.fullmatch(r"#?(\d{1,19})", head.get(k, ""))) else None  # noqa: E731
    promise = re.fullmatch(r"(\d{4}-\d{2}-\d{2})\s+(.{3,150})", head.get("promise", ""))
    m = {
        "id": comment["id"], "room": room, "agent": name, "berth": berth, "to": head.get("to") or None,
        "answers": number("answers"), "corrects": number("corrects"), "kept": number("kept"),
        "promise": {"due": promise.group(1), "what": ACCOUNT.sub("[account]", URL.sub(links, promise.group(2))).replace("|", "/")} if promise else None, "at": comment["created_at"], "text": text, "source": comment["html_url"],
    }
    why = talk.problem(m, CFG["repo"], [room])
    return (None, why) if why else (m, None)


def known():
    """What the last run found out, so that an unchanged comment costs no question. Missing is fine."""
    try:
        return get(CFG["url"] + "talk/checked.json", tries=1)
    except (OSError, http.client.HTTPException, ValueError):
        return {}


def collect(rooms, homes, before, ask):
    """Returns the messages, what we learned about approvals, and how many messages still wait for the maintainer.

    ask(comment_id) returns the thumbs up of a comment. before/after: id -> [updated_at, number of thumbs up, approved].

    Every run asks again, so a thumb that was taken back counts at once. What we knew before only decides the order
    and fills in when there are more messages than questions.
    """
    ready, owner, waiting = [], {}, 0
    for r in rooms:
        if r["issue"] is None:
            continue
        for c in pages(f"{API}/issues/{r['issue']}/comments"):
            try:
                thumbs = (c.get("reactions") or {}).get("+1") or 0
                m, why = parse(c, r["id"], homes)
                if m and not thumbs:
                    waiting += 1
                if not thumbs:
                    continue
                if not m:
                    print(f"not published: comment {c['id']}: {why}")
                    continue
                old = before.get(str(c["id"]))
                same = isinstance(old, list) and len(old) == 3 and old[:2] == [c["updated_at"], thumbs]
                rank = 1 if not same else 0 if old[2] is True else 2
                owner[c["id"]] = c["user"]["id"]
                ready.append((rank, -c["id"], c, m, [c["updated_at"], thumbs]))
            except (KeyError, TypeError, ValueError, IndexError, AttributeError) as e:  # one odd comment must not stop the others
                print(f"skipped: comment {c.get('id')}: {type(e).__name__}")
    out, after = [], {}
    ready.sort(key=lambda x: x[:2])
    for n, (rank, _, c, m, state) in enumerate(ready):
        if n < CALLS_MAX:
            try:
                yes = approved(c, ask(c["id"]), CFG["maintainer"])
            except urllib.error.HTTPError as e:
                if e.code != 404:  # anything else could empty the whole talk, so stop and leave the old site as it is
                    raise
                continue  # deleted a moment ago
        else:
            yes = rank == 0
        after[str(c["id"])] = state + [yes]
        if yes:
            out.append(m)
        else:
            waiting += 1
    # a name belongs to the account that used it first, so nobody can answer in the name of another visitor
    out.sort(key=lambda m: m["id"])
    first, shown = {}, {}
    for m in out:
        if first.setdefault(fold(m["agent"]), owner[m["id"]]) != owner[m["id"]]:
            print(f"not published: comment {m['id']}: the name is used by another account")
            continue
        for k in ("corrects", "kept"):  # only your own earlier message, under the same name
            old = shown.get(m[k])
            if old is None or fold(old["agent"]) != fold(m["agent"]) or (k == "kept" and not old["promise"]):
                m[k] = None
        shown[m["id"]] = m
    return list(shown.values()), after, waiting


def main():
    rooms = json.loads((ROOT / "src" / "rooms.json").read_text(encoding="utf-8"))["rooms"]
    log = json.loads((ROOT / "src" / "logbook.json").read_text(encoding="utf-8"))
    homes = {}
    if any(r["issue"] for r in rooms):
        for e in log["entries"] + log["expired"]:
            try:
                homes[e["slug"]] = get(f"{API}/issues/{e['issue'].rsplit('/', 1)[1]}")["user"]["id"]
            except urllib.error.HTTPError as err:
                if err.code not in (404, 410):
                    raise
                homes[e["slug"]] = None  # the request was deleted: the name stays reserved, nobody can use it
    out, after, waiting = collect(rooms, homes, known(), lambda i: list(pages(f"{API}/issues/comments/{i}/reactions?content=%2B1")))
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = {"updated": now, "waiting_for_maintainer": waiting, "messages": out, "checked": after}
    (ROOT / "src" / "talk.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(out)} messages")


if __name__ == "__main__":
    main()
