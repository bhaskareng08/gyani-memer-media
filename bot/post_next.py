"""Posts the next queued meme to @the_gyani_memer.

Runs inside the Composio workbench, which injects upload_local_file and
run_composio_tool, so those are passed in rather than imported.
"""
import json, os, sys, random, datetime

DIR = "/mnt/files/gyani"
IG_USER_ID = "30740725442184058"          # the_gyani_memer. Pinned: never beastudiospace.
ACCOUNT = "gyani-memer"
HASHTAGS = ["#memesdaily","#indianmemes","#hinglishmemes","#dankmemes","#relatablememes",
            "#memepage","#desimemes","#sarcasm","#memestagram","#darkhumour",
            "#indianmemepage","#memeoftheday","#funny","#comedy","#trending"]

def _caption(item):
    random.seed(item["n"])
    tags = " ".join(random.sample(HASHTAGS, 12) + ["#the_gyani_memer"])
    return f'{item["caption"]}\n\n.\n.\n#{item["n"]} | @the_gyani_memer\n{tags}'

def run(upload_local_file, run_composio_tool, dry_run=False):
    sys.path.insert(0, DIR)
    import gyani_render as g

    queue = json.load(open(f"{DIR}/queue.json"))
    nxt = next((x for x in queue if x.get("status") == "queued"), None)
    if not nxt:
        return {"ok": False, "reason": "queue empty, nothing left to post"}

    # already posted today? guard against a double fire
    today = datetime.date.today().isoformat()
    if any(x.get("posted_on") == today for x in queue):
        return {"ok": False, "reason": f"something was already posted today ({today})"}

    concept = dict(nxt)
    concept["label"] = f'#{nxt["n"]}'
    if "status_line" in concept:
        concept["status"] = concept.pop("status_line")
    else:
        concept.pop("status", None)
    for n in concept.get("notifications", []):
        if isinstance(n.get("tint"), list):
            n["tint"] = tuple(n["tint"])

    path = f'{DIR}/{nxt["n"]}.jpg'
    g.render(concept).convert("RGB").save(path, quality=88, optimize=True, progressive=True)
    if dry_run:
        return {"ok": True, "dry_run": True, "n": nxt["n"], "bytes": os.path.getsize(path)}

    up, err = upload_local_file(path)
    if err:
        return {"ok": False, "reason": f"upload failed: {err}"}
    s3key = (up.get("data") or up).get("s3key") or up.get("s3key")
    if not s3key:
        return {"ok": False, "reason": f"no s3key in upload response: {list(up)}"}

    cont, err = run_composio_tool("INSTAGRAM_POST_IG_USER_MEDIA", {
        "ig_user_id": IG_USER_ID, "caption": _caption(nxt),
        "alt_text": nxt.get("alt", "")[:1000],
        "image_file": {"name": f'{nxt["n"]}.jpg', "mimetype": "image/jpeg", "s3key": s3key},
    }, account=ACCOUNT)
    if err:
        return {"ok": False, "reason": f"container failed: {err}"}
    cid = (cont or {}).get("data", {}).get("id")
    if not cid:
        return {"ok": False, "reason": f"no container id: {cont}"}

    pub, err = run_composio_tool("INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH", {
        "ig_user_id": IG_USER_ID, "creation_id": cid, "max_wait_seconds": 120,
    }, account=ACCOUNT)
    if err:
        return {"ok": False, "reason": f"publish failed: {err}", "container": cid}
    mid = (pub or {}).get("data", {}).get("id")
    if not mid:
        return {"ok": False, "reason": f"no media id: {pub}"}

    link, _ = run_composio_tool("INSTAGRAM_GET_IG_MEDIA",
                                {"ig_media_id": mid, "fields": "permalink"}, account=ACCOUNT)
    permalink = ((link or {}).get("data") or {}).get("permalink", "")

    for x in queue:
        if x["n"] == nxt["n"]:
            x["status"] = "posted"; x["media_id"] = mid
            x["permalink"] = permalink; x["posted_on"] = today
    json.dump(queue, open(f"{DIR}/queue.json", "w"), indent=1, ensure_ascii=False)

    left = sum(1 for x in queue if x.get("status") == "queued")
    return {"ok": True, "n": nxt["n"], "format": nxt["format"],
            "permalink": permalink, "remaining": left}
