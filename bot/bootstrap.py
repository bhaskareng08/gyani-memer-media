"""Restores the meme bot into a fresh workbench. Run this first, every time.

    import urllib.request
    exec(urllib.request.urlopen(BOOT_URL).read().decode())
    res = post_next(upload_local_file, run_composio_tool)
"""
import os, sys, json, random, datetime, urllib.request

RAW = "https://raw.githubusercontent.com/bhaskareng08/gyani-memer-media/main"
DIR = "/home/user/gyani"
IG_USER_ID = "30740725442184058"       # the_gyani_memer. Never beastudiospace.
ACCOUNT = "gyani-memer"
GH = {"owner": "bhaskareng08", "repo": "gyani-memer-media", "branch": "main"}
GH_ACCOUNT = "github_spin-lored"
HASHTAGS = ["#memesdaily","#indianmemes","#hinglishmemes","#dankmemes","#relatablememes",
            "#memepage","#desimemes","#sarcasm","#memestagram","#darkhumour",
            "#indianmemepage","#memeoftheday","#funny","#comedy","#trending"]
FONTS = {
  "Anton-Regular.ttf": "ofl/anton/Anton-Regular.ttf",
  "Poppins-Bold.ttf": "ofl/poppins/Poppins-Bold.ttf",
  "Poppins-SemiBold.ttf": "ofl/poppins/Poppins-SemiBold.ttf",
  "Poppins-ExtraBold.ttf": "ofl/poppins/Poppins-ExtraBold.ttf",
  "Poppins-Regular.ttf": "ofl/poppins/Poppins-Regular.ttf",
  "Inter-Regular.ttf": "ofl/inter/Inter%5Bopsz%2Cwght%5D.ttf",
  "Caveat-Bold.ttf": "ofl/caveat/Caveat%5Bwght%5D.ttf",
}

def _get(url):
    return urllib.request.urlopen(url, timeout=60).read()

def setup():
    os.makedirs(f"{DIR}/fonts", exist_ok=True)
    for name, path in FONTS.items():
        dest = f"{DIR}/fonts/{name}"
        if not os.path.exists(dest):
            open(dest, "wb").write(_get(f"https://raw.githubusercontent.com/google/fonts/main/{path}"))
    open(f"{DIR}/gyani_render.py", "wb").write(_get(f"{RAW}/bot/gyani_render.py"))
    if DIR not in sys.path:
        sys.path.insert(0, DIR)
    return json.loads(_get(f"{RAW}/bot/queue.json").decode())

def ist_today():
    return str((datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)).date())

def _caption(item):
    random.seed(item["n"])
    tags = " ".join(random.sample(HASHTAGS, 12) + ["#the_gyani_memer"])
    return f'{item["caption"]}\n\n.\n.\n#{item["n"]} | @the_gyani_memer\n{tags}'

def post_next(upload_local_file, run_composio_tool, dry_run=False):
    queue = setup()
    import gyani_render as g
    today = ist_today()

    # guard 1: queue already records a post today
    if any(x.get("posted_on") == today for x in queue):
        return {"ok": False, "skipped": True, "reason": f"queue says something already went out on {today}"}

    # guard 2: ask Instagram directly, in case the queue write failed last time
    live, err = run_composio_tool("INSTAGRAM_GET_IG_USER_MEDIA",
        {"ig_user_id": IG_USER_ID, "limit": 3, "fields": "id,timestamp"}, account=ACCOUNT)
    if not err:
        for m in ((live or {}).get("data") or {}).get("data", []):
            ts = m.get("timestamp", "")
            if ts:
                ist = datetime.datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S") + datetime.timedelta(hours=5, minutes=30)
                if str(ist.date()) == today:
                    return {"ok": False, "skipped": True, "reason": f"Instagram already has a post today ({ts})"}

    nxt = next((x for x in queue if x.get("status") == "queued"), None)
    if not nxt:
        return {"ok": False, "reason": "QUEUE EMPTY - no memes left to post"}

    c = dict(nxt)
    c["label"] = f'#{nxt["n"]}'
    c["status"] = c.pop("status_line", None)
    if c["status"] is None:
        c.pop("status")
    for n in c.get("notifications", []):
        if isinstance(n.get("tint"), list):
            n["tint"] = tuple(n["tint"])

    path = f'{DIR}/{nxt["n"]}.jpg'
    g.render(c).convert("RGB").save(path, quality=88, optimize=True, progressive=True)
    if dry_run:
        return {"ok": True, "dry_run": True, "n": nxt["n"], "bytes": os.path.getsize(path)}

    up, err = upload_local_file(path)
    if err:
        return {"ok": False, "reason": f"upload failed: {err}"}
    s3key = (up.get("data") or up).get("s3key") or up.get("s3key")
    if not s3key:
        return {"ok": False, "reason": f"no s3key: {list(up)}"}

    cont, err = run_composio_tool("INSTAGRAM_POST_IG_USER_MEDIA", {
        "ig_user_id": IG_USER_ID, "caption": _caption(nxt),
        "alt_text": nxt.get("alt", "")[:1000],
        "image_file": {"name": f'{nxt["n"]}.jpg', "mimetype": "image/jpeg", "s3key": s3key},
    }, account=ACCOUNT)
    cid = ((cont or {}).get("data") or {}).get("id")
    if err or not cid:
        return {"ok": False, "reason": f"container failed: {err or cont}"}

    pub, err = run_composio_tool("INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH", {
        "ig_user_id": IG_USER_ID, "creation_id": cid, "max_wait_seconds": 120}, account=ACCOUNT)
    mid = ((pub or {}).get("data") or {}).get("id")
    if err or not mid:
        return {"ok": False, "reason": f"publish failed: {err or pub}", "container": cid}

    link, _ = run_composio_tool("INSTAGRAM_GET_IG_MEDIA",
        {"ig_media_id": mid, "fields": "permalink"}, account=ACCOUNT)
    permalink = ((link or {}).get("data") or {}).get("permalink", "")

    for x in queue:
        if x["n"] == nxt["n"]:
            x.update(status="posted", media_id=mid, permalink=permalink, posted_on=today)

    # write state back to GitHub, which is the source of truth between runs
    _, gerr = run_composio_tool("GITHUB_COMMIT_MULTIPLE_FILES", {
        **GH, "message": f'posted #{nxt["n"]} on {today}',
        "upserts": [{"path": "bot/queue.json",
                     "content": json.dumps(queue, indent=1, ensure_ascii=False),
                     "encoding": "utf-8"}],
    }, account=GH_ACCOUNT)

    return {"ok": True, "n": nxt["n"], "format": nxt["format"], "permalink": permalink,
            "remaining": sum(1 for x in queue if x.get("status") == "queued"),
            "state_saved": not bool(gerr), "state_error": gerr or ""}
