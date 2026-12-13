#!/usr/bin/env python3
"""Collect public social metrics for @agaeb.elbahr and write data/metrics.json.

Runs hourly on GitHub Actions. No API keys: every number comes from a public
page. When a platform cannot be read, its previous value is carried over and
marked with connected=false + a note, so the app never shows a fake zero.
"""
import json, os, re, sys, datetime, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "metrics.json")

ACCOUNTS = {
    "youtube":   {"handle": "@agaeb.elbahr", "url": "https://www.youtube.com/@agaeb.elbahr/about"},
    "tiktok":    {"handle": "@agaeb.elbahr", "url": "https://www.tiktok.com/@agaeb.elbahr"},
    "instagram": {"handle": "agaeb.elbahr",  "url": "https://www.instagram.com/agaeb.elbahr/embed/"},
    "pinterest": {"handle": "agaebelbahr",   "url": "https://www.pinterest.com/agaebelbahr/"},
    "telegram":  {"handle": "@ajaeb_albahr", "url": "https://t.me/ajaeb_albahr"},
    "facebook":  {"handle": "Agaeb Elbahr",  "url": "https://www.facebook.com/profile.php?id=61596908047378"},
}
ORDER = ["youtube", "tiktok", "instagram", "pinterest", "telegram", "facebook"]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
MOBILE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
             "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
HISTORY_DAYS = 90


def fetch(url, tries=2, ua=None):
    last = None
    for _ in range(tries):
        req = urllib.request.Request(url, headers={
            "User-Agent": ua or UA,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en-US,en;q=0.9",
        })
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last = e
    raise last


def num(text):
    """'34,523 views' / '1.2K subscribers' / '3.4M' -> int"""
    if text is None:
        return None
    m = re.search(r"([\d][\d,\.]*)\s*([KMB])?", text, re.I)
    if not m:
        return None
    raw, suf = m.group(1).replace(",", ""), (m.group(2) or "").upper()
    try:
        val = float(raw)
    except ValueError:
        return None
    val *= {"": 1, "K": 1_000, "M": 1_000_000, "B": 1_000_000_000}[suf]
    return int(round(val))


def now_iso():
    tz = datetime.timezone(datetime.timedelta(hours=2))
    return datetime.datetime.now(tz).isoformat(timespec="seconds")


def blank(handle):
    return {"handle": handle, "followers": None, "posts": None, "views": None,
            "likes": None, "comments": None, "connected": False, "source": None,
            "note": None, "updated_at": None, "stale": False, "stale_since": None}


def collect_youtube(p):
    html = fetch(ACCOUNTS["youtube"]["url"])
    subs = re.search(r'"subscriberCountText":"([^"]+)"', html)
    vids = re.search(r'"videoCountText":"([^"]+)"', html)
    views = re.search(r'"viewCountText":"([^"]+)"', html)
    if not (subs or views):
        raise ValueError("channel page had no counters")
    p["followers"] = num(subs.group(1)) if subs else None
    p["posts"] = num(vids.group(1)) if vids else None
    p["views"] = num(views.group(1)) if views else None
    p["connected"] = p["followers"] is not None
    p["source"] = "youtube channel page"
    p["likes"] = None
    p["comments"] = None
    p["note"] = "يوتيوب مابيديش إجمالي لايكات القناة ولا عدد التعليقات"
    return p


def collect_tiktok(p):
    html = fetch(ACCOUNTS["tiktok"]["url"])
    f = re.search(r'"followerCount":(\d+)', html)
    v = re.search(r'"videoCount":(\d+)', html)
    h = re.search(r'"heartCount":(\d+)', html)
    if not f:
        raise ValueError("tiktok page had no followerCount")
    p["followers"] = int(f.group(1))
    p["posts"] = int(v.group(1)) if v else None
    p["likes"] = int(h.group(1)) if h else None
    p["connected"] = True
    p["source"] = "tiktok profile page"
    return p


def collect_instagram(p):
    """Instagram blocks datacenter IPs: the profile redirects to /accounts/login/
    and the public API answers 429, so a GitHub runner cannot read it. The value
    is kept from the last trusted browser read and flagged connected=false."""
    raise ValueError("إنستجرام محتاج قراءة من متصفح — GitHub Actions مش بيوصله")


def collect_pinterest(p):
    """Pinterest server-renders the profile into __PWS_INITIAL_PROPS__, so no
    browser is needed. follower_count/pin_count/board_count live on the
    UserResource entry with field_set_key=unauth_profile."""
    html = fetch(ACCOUNTS["pinterest"]["url"])
    m = re.search(r'<script[^>]*id="__PWS_INITIAL_PROPS__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("pinterest page had no __PWS_INITIAL_PROPS__")
    data = json.loads(m.group(1))
    user = None
    for key, val in (data.get("initialReduxState", {}).get("resources", {})
                     .get("UserResource", {}) or {}).items():
        d = val.get("data") or {}
        if d.get("username") == ACCOUNTS["pinterest"]["handle"].lstrip("@") and "follower_count" in d:
            user = d
            break
    if not user:
        raise ValueError("pinterest profile not found in page data")
    p["followers"] = user.get("follower_count")
    p["posts"] = user.get("pin_count")
    p["connected"] = p["followers"] is not None
    p["source"] = "pinterest profile page"
    if user.get("board_count") is not None:
        p["note"] = "عدد البوردات: %s" % user.get("board_count")
    return p


def collect_telegram(p):
    html = fetch(ACCOUNTS["telegram"]["url"])
    extra = re.search(r'tgme_page_extra">([^<]*)<', html)
    if not extra:
        raise ValueError("telegram page had no counter")
    p["followers"] = num(extra.group(1))
    p["connected"] = p["followers"] is not None
    p["source"] = "t.me public page"
    return p


def collect_facebook(p):
    raise ValueError("facebook needs a login or token; carried over from last run")


COLLECTORS = {
    "youtube": collect_youtube,
    "tiktok": collect_tiktok,
    "instagram": collect_instagram,
    "pinterest": collect_pinterest,
    "telegram": collect_telegram,
    "facebook": collect_facebook,
}


def main():
    prev = {"platforms": {}, "history": []}
    if os.path.exists(DATA):
        try:
            with open(DATA, encoding="utf-8") as fh:
                prev = json.load(fh)
        except Exception:
            pass
    prev_plats = prev.get("platforms") or {}
    history = prev.get("history") or []

    platforms = {}
    for key in ORDER:
        old = prev_plats.get(key) or {}
        p = blank(ACCOUNTS[key]["handle"])
        for field in ("followers", "posts", "views", "likes", "comments",
                      "updated_at", "stale", "stale_since"):
            p[field] = old.get(field)
        try:
            COLLECTORS[key](p)
            p["updated_at"] = now_iso()
            p["stale"] = False
            p["stale_since"] = None
        except Exception as e:  # noqa: BLE001
            p["connected"] = False
            p["stale"] = True
            p["stale_since"] = p.get("stale_since") or p.get("updated_at")
            p["source"] = old.get("source")
            msg = str(e)[:160]
            p["note"] = ("تعذر القراءة (%s) — الرقم آخر قيمة معروفة" % msg) if any(
                p[f] is not None for f in ("followers", "posts", "views", "likes")) else \
                "تعذر القراءة (%s)" % msg
        platforms[key] = p

    num_totals = {}
    for field in ("followers", "posts", "views", "likes", "comments"):
        vals = [platforms[k][field] for k in ORDER if platforms[k][field] is not None]
        num_totals[field] = sum(vals) if vals else None
    totals = dict(num_totals)
    totals["likes_source"] = "tiktok"
    totals["note"] = "الإعجابات = إعجابات تيك توك بس؛ يوتيوب مابيديش إجمالي لايكات القناة"

    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2)))
    today = now.strftime("%Y-%m-%d")
    point = {"date": today, "at": now.isoformat(timespec="seconds"),
             "totals": dict(num_totals),
             "followers": {k: platforms[k]["followers"] for k in ORDER}}
    history = [h for h in history if h.get("date") != today] + [point]
    history.sort(key=lambda h: h["date"])
    history = history[-HISTORY_DAYS:]

    out = {"generated_at": now.isoformat(timespec="seconds"),
           "accounts": {k: ACCOUNTS[k]["handle"] for k in ORDER},
           "platforms": platforms, "totals": totals, "history": history}
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    with open(DATA, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(json.dumps({"generated_at": out["generated_at"], "totals": totals,
                      "connected": {k: platforms[k]["connected"] for k in ORDER}},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
