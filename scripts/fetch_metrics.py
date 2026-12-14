#!/usr/bin/env python3
"""Collect public social metrics for @agaeb.elbahr and write data/metrics.json.

Runs hourly on GitHub Actions. No API keys: every number comes from a public
page. When a platform cannot be read, its previous value is carried over and
marked with connected=false + a note, so the app never shows a fake zero.
"""
import json, os, re, sys, datetime, urllib.parse, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "metrics.json")

ACCOUNTS = {
    "youtube":   {"handle": "@agaeb.elbahr", "url": "https://www.youtube.com/@agaeb.elbahr/about"},
    "tiktok":    {"handle": "@agaeb.elbahr", "url": "https://www.tiktok.com/@agaeb.elbahr"},
    "instagram": {"handle": "agaeb.elbahr",  "url": "https://www.instagram.com/agaeb.elbahr/embed/"},
    "pinterest": {"handle": "agaebelbahr",   "url": "https://www.pinterest.com/agaebelbahr/"},
    "rumble":    {"handle": "agaebalbahr",   "url": "https://rumble.com/user/agaebalbahr"},
    "patreon":   {"handle": "agaebalbahr",   "campaign_id": "17266662",
                  "url": "https://www.patreon.com/cw/agaebalbahr"},
    "telegram":  {"handle": "@ajaeb_albahr", "url": "https://t.me/ajaeb_albahr"},
    "facebook":  {"handle": "Agaeb Elbahr",  "url": "https://www.facebook.com/profile.php?id=61596908047378"},
}
ORDER = ["youtube", "tiktok", "instagram", "pinterest", "rumble", "patreon", "telegram", "facebook"]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
MOBILE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
             "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
HISTORY_DAYS = 90

# A browser can read the platforms that refuse datacenter clients. Its hourly job
# can pass those numbers into this workflow (workflow_dispatch inputs -> env),
# and they win over a failed scrape.
BROWSER_PUSH = {
    "instagram": ("IG_FOLLOWERS", "IG_POSTS"),
    "facebook":  ("FB_FOLLOWERS", "FB_POSTS"),
    "rumble":    ("RUMBLE_FOLLOWERS", "RUMBLE_POSTS"),
}

# Same numbers can arrive as an issue body (a JSON block). The workflow puts the
# issue text in PUSH_JSON; these are the only keys it accepts. Public counts only:
# anything that needs a permission or a token stays out of the public issue path.
PUSH_JSON_KEYS = {
    "instagram_followers": ("instagram", "followers"),
    "instagram_posts":     ("instagram", "posts"),
    "rumble_followers":    ("rumble", "followers"),
    "rumble_posts":        ("rumble", "posts"),
}
PUSH_RESULT = os.environ.get("PUSH_RESULT_FILE") or "/tmp/push_result.txt"
PUSH_EXAMPLE = ('{"instagram_followers": 90, "instagram_posts": 42, '
                '"rumble_followers": 1, "rumble_posts": null}')


def fetch(url, tries=2, ua=None, extra=None):
    last = None
    for _ in range(tries):
        hdrs = {
            "User-Agent": ua or UA,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en-US,en;q=0.9",
        }
        if extra:
            hdrs.update(extra)
        req = urllib.request.Request(url, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location") if e.headers else None
            if e.code in (301, 302, 307, 308) and loc:
                loc = urllib.parse.urljoin(url, loc)
                req = urllib.request.Request(loc, headers={
                    "User-Agent": ua or UA,
                    "Accept": "text/html,application/xhtml+xml",
                    "Accept-Language": "en-US,en;q=0.9",
                })
                try:
                    with urllib.request.urlopen(req, timeout=30) as r:
                        return r.read().decode("utf-8", "replace")
                except Exception as e2:  # noqa: BLE001
                    last = e2
                    continue
            last = e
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


def extract_push_json(text):
    """Pull the first JSON object out of an issue body (fenced block or bare)."""
    if not text:
        return None
    candidates = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    candidates.append(None)
    for raw in candidates:
        if raw is None:
            start, end = text.find("{"), text.rfind("}")
            if start == -1 or end <= start:
                continue
            raw = text[start:end + 1]
        try:
            obj = json.loads(raw)
        except Exception:  # noqa: BLE001
            continue
        if isinstance(obj, dict):
            return obj
    return None


def apply_push_json(platforms, payload, prev_plats):
    """Apply an issue payload. Returns (lines written, error or None, changed)."""
    unknown = sorted(k for k in payload if k not in PUSH_JSON_KEYS)
    if unknown:
        return [], "مفاتيح غير معروفة: " + ", ".join(unknown), False
    applied = {}
    for key, value in payload.items():
        if value is None:
            continue
        if (isinstance(value, bool) or not isinstance(value, int)
                or value < 0 or value > 1000000000):
            return [], "قيمة غير صالحة لـ %s" % key, False
        plat, field = PUSH_JSON_KEYS[key]
        applied.setdefault(plat, {})[field] = value
    if not applied:
        return [], "مفيش أي رقم في البلوك (كله null أو فاضي)", False
    # A push always marks the platform as verified (fresh, connected); the
    # counts decide whether that is worth a commit.
    counts = {}
    for plat, fields in applied.items():
        old = prev_plats.get(plat) or {}
        diff = {f: v for f, v in fields.items() if old.get(f) != v}
        if diff:
            counts[plat] = diff
    stamp = now_iso()
    lines = []
    for plat in ORDER:
        fields = applied.get(plat)
        if not fields:
            continue
        p = platforms[plat]
        for field, value in fields.items():
            p[field] = value
        p["connected"] = True
        p["stale"] = False
        p["stale_since"] = None
        p["updated_at"] = stamp
        p["source"] = "browser push (issue)"
        p["note"] = "الرقم جاي من قراءة المتصفح عن طريق issue"
        if plat in counts:
            lines.append("%s: %s" % (plat, ", ".join(
                "%s=%s" % (f, counts[plat][f]) for f in sorted(counts[plat]))))
    return lines, None, bool(lines)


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
    """Instagram refuses datacenter clients on the profile page (login wall), so
    try the public web_profile_info JSON first, then the page's og:description."""
    handle = ACCOUNTS["instagram"]["handle"].lstrip("@")
    try:
        raw = fetch("https://www.instagram.com/api/v1/users/web_profile_info/?username=%s" % handle,
                    extra={"x-ig-app-id": "936619743392459", "Accept": "*/*",
                           "Referer": "https://www.instagram.com/%s/" % handle})
        u = json.loads(raw)["data"]["user"]
        p["followers"] = u["edge_followed_by"]["count"]
        p["posts"] = u["edge_owner_to_timeline_media"]["count"]
        p["connected"] = True
        p["source"] = "instagram web_profile_info"
        return p
    except Exception:
        pass
    try:
        html = fetch("https://www.instagram.com/%s/" % handle)
        f = re.search(r'"edge_followed_by":\{"count":(\d+)', html)
        c = re.search(r'"edge_owner_to_timeline_media":\{"count":(\d+)', html)
        if f:
            p["followers"] = int(f.group(1))
            p["posts"] = int(c.group(1)) if c else None
            p["connected"] = True
            p["source"] = "instagram profile page"
            return p
        og = re.search(r'<meta property="og:description" content="([^"]*)"', html)
        if og:
            m = re.search(r'([\d,\.]+[KMB]?)\s*Followers?,\s*([\d,\.]+[KMB]?)\s*Posts?', og.group(1), re.I)
            if m:
                p["followers"] = num(m.group(1))
                p["posts"] = num(m.group(2))
                p["connected"] = True
                p["source"] = "instagram og:description"
                return p
    except Exception:
        pass
    raise ValueError("إنستجرام بيرفض السيرفرات (لوجين/429) — محتاج قراءة من متصفح")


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



# --- Rumble and Patreon -------------------------------------------------------
# Neither handle is wired into ACCOUNTS/ORDER yet: add the handle there to turn a
# platform on. Both collectors keep the same shape as every other platform.

RUMBLE_URL = "https://rumble.com/c/%s"
PATREON_PROFILE = "https://www.patreon.com/%s"
PATREON_API = ("https://www.patreon.com/api/campaigns/{cid}"
               "?fields%5Bcampaign%5D=patron_count%2Cpaid_member_count%2Ccreation_count"
               "%2Cshow_patron_count&json-api-version=1.0"
               "&json-api-use-default-includes=false&json-api-use-default-fields=false")


def collect_rumble(p):
    """Rumble sits behind a Cloudflare JS challenge for every path, so a plain
    HTTP client is normally refused (403 'Just a moment...'). The parse below is
    what the rendered page shows, so it works whenever the fetch gets through."""
    handle = p["handle"].lstrip("@")
    html = ""
    for path in ("c", "user"):
        try:
            html = fetch("https://rumble.com/%s/%s" % (path, handle))
            break
        except Exception:
            continue
    if not html:
        raise ValueError("rumble رفض الطلب (Cloudflare)")
    if "Just a moment" in html or "Performing security verification" in html:
        raise ValueError("Rumble بيحجب الطلبات بسيرفر (Cloudflare) — محتاج متصفح")
    m = re.search(r'([\d,\.]+\s*[KMB]?)\s*Followers?', html, re.I)
    if not m:
        raise ValueError("rumble page had no follower count")
    p["followers"] = num(m.group(1))
    v = re.search(r'"videos"\s*:\s*(\d+)', html) or re.search(r'([\d,]+)\s*[Vv]ideos', html)
    if v:
        p["posts"] = num(v.group(1))
    p["connected"] = p["followers"] is not None
    p["source"] = "rumble channel page"
    return p


def collect_patreon(p):
    """Patreon's profile page carries the campaign id; the campaign API is public
    and returns patron_count / creation_count without a token. Some creators hide
    their member count (show_patron_count=false) - then followers stays null."""
    handle = p["handle"].lstrip("@")
    cid = ACCOUNTS["patreon"].get("campaign_id")
    if not cid:
        # fall back to scraping the profile page for the campaign id
        html = fetch(PATREON_PROFILE % handle)
        ids = (re.findall(r'/api/campaigns/(\d+)', html)
               or re.findall(r'"campaignId":"?(\d+)', html))
        if not ids:
            raise ValueError("patreon profile has no campaign id (wrong handle?)")
        cid = ids[0]
    api = json.loads(fetch(PATREON_API.format(cid=cid)))
    at = (api.get("data") or {}).get("attributes") or {}
    p["posts"] = at.get("creation_count")
    p["followers"] = at.get("patron_count")
    p["connected"] = p["posts"] is not None or p["followers"] is not None
    p["source"] = "patreon campaign api"
    if not at.get("show_patron_count"):
        p["followers"] = None
        p["note"] = "صاحب الصفحة مخفي عدد الأعضاء — عدد البوستات بس متاح"
    elif at.get("paid_member_count") is not None:
        p["note"] = "أعضاء مدفوعين: %s" % at.get("paid_member_count")
    return p


COLLECTORS = {
    "youtube": collect_youtube,
    "tiktok": collect_tiktok,
    "instagram": collect_instagram,
    "pinterest": collect_pinterest,
    "rumble": collect_rumble,
    "patreon": collect_patreon,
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
        if key in BROWSER_PUSH:
            f_env, p_env = BROWSER_PUSH[key]
            f_val = os.environ.get(f_env, "").strip()
            p_val = os.environ.get(p_env, "").strip()
            if f_val or p_val:
                if f_val:
                    p["followers"] = int(f_val)
                if p_val:
                    p["posts"] = int(p_val)
                p["connected"] = True
                p["stale"] = False
                p["stale_since"] = None
                p["updated_at"] = now_iso()
                p["source"] = "browser push"
                p["note"] = "الرقم جاي من قراءة المتصفح في نفس التشغيلة"
        platforms[key] = p

    push_lines, push_error, push_changed = [], None, False
    raw_push = os.environ.get("PUSH_JSON", "").strip()
    if raw_push:
        payload = extract_push_json(raw_push)
        if payload is None:
            push_error = "مفيش بلوك JSON صالح في نص الـissue"
        else:
            push_lines, push_error, push_changed = apply_push_json(
                platforms, payload, prev_plats)
    if push_error:
        try:
            with open(PUSH_RESULT, "w", encoding="utf-8") as fh:
                fh.write("REJECTED\n%s\n" % push_error)
        except Exception:  # noqa: BLE001
            pass
        print("PUSH_REJECTED: " + push_error)
        return 2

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
    if push_lines:
        try:
            with open(PUSH_RESULT, "w", encoding="utf-8") as fh:
                fh.write("APPLIED\n" + "\n".join(push_lines)
                         + "\ngenerated_at: %s\n" % out["generated_at"])
        except Exception:  # noqa: BLE001
            pass
    elif raw_push:
        try:
            with open(PUSH_RESULT, "w", encoding="utf-8") as fh:
                fh.write("NOCHANGE\n")
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    sys.exit(main())
