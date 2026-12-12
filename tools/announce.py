#!/usr/bin/env python3
"""Tell search engines about our pages through IndexNow. Run by hand after a bigger change: python3 -I tools/announce.py"""
import json
import re
import urllib.request
from pathlib import Path

CFG = json.loads((Path(__file__).resolve().parent.parent / "site.json").read_text(encoding="utf-8"))
UA = {"User-Agent": "berthlight-announce"}


def read(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read().decode("utf-8")


key, url = CFG["indexnow"], CFG["url"]
if read(f"{url}{key}.txt").strip() != key:
    raise SystemExit("the key file is not live yet")
pages = re.findall(r"<loc>([^<]+)</loc>", read(url + "sitemap.xml")) + [url + f for f in ("lost.md", "AGENTS.md", "llms.txt", "llms-full.txt")]
body = {"host": url.split("/")[2], "key": key, "keyLocation": f"{url}{key}.txt", "urlList": pages}
req = urllib.request.Request("https://api.indexnow.org/indexnow", json.dumps(body).encode(), {**UA, "Content-Type": "application/json; charset=utf-8"})
with urllib.request.urlopen(req, timeout=30) as r:
    print(r.status, r.reason, len(pages), "addresses sent")
print("\n".join(pages))
