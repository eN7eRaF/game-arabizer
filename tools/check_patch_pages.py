#!/usr/bin/env python3
"""فحص أسبوعي لصفحات patches/publishers.json: هل ما زالت صفحة كل باتش موجودة؟ (.github/workflows/patch-pages.yml)

معطلة = محذوفة (404 أو 410) أو حُوّلت إلى الصفحة الرئيسية، في محاولتين بينهما وقت. موقع يطلب تحققاً بشرياً (verify) لا يُفحص: حاله غير
معروف لا معطل. وكذلك كل رد آخر (منع، عطل في الموقع، انقطاع)."""
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

INDEX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "patches", "publishers.json")


def fetch(url):
    """(رمز الرد، الرابط بعد التحويل)، أو (None, None) بلا رد."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (link check)"}), timeout=30) as r:
            return r.status, r.geturl()
    except urllib.error.HTTPError as ex:
        return ex.code, ex.geturl()
    except (OSError, ValueError, http.client.HTTPException):
        return None, None


def state(url, get=fetch):
    code, last = get(url)
    if code in (404, 410):
        return "dead"
    if code != 200:
        return "unknown"
    return "dead" if urllib.parse.urlparse(last).path.strip("/") == "" != urllib.parse.urlparse(url).path.strip("/") else "ok"


def check(d, get=fetch, wait=lambda: time.sleep(300)):
    """{الصفحة: ok أو dead أو unknown}."""
    pages = {x["page"]: bool(d["publishers"][x["by"]].get("verify")) for x in d["patches"]}
    got = {u: "unknown" if verify else state(u, get) for u, verify in pages.items()}
    if "dead" in got.values():
        wait()
        got = {u: state(u, get) if s == "dead" else s for u, s in got.items()}
    return got


if __name__ == "__main__":
    with open(INDEX, encoding="utf-8") as f:
        res = check(json.load(f))
    for page, s in sorted(res.items(), key=lambda x: x[1]):
        print({"ok": "تعمل        ", "dead": "معطلة       ", "unknown": "غير معروف   "}[s], page)
    sys.exit("dead" in res.values())
