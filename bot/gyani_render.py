import functools, re, random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS = Path(__file__).parent / "fonts"
SYS = [Path("/usr/share/fonts/truetype/dejavu"), Path("/usr/share/fonts/truetype/liberation")]
STACK = {
    "display":  ["Anton-Regular.ttf", "DejaVuSans-Bold.ttf"],
    "black":    ["Poppins-ExtraBold.ttf", "DejaVuSans-Bold.ttf"],
    "bold":     ["Poppins-Bold.ttf", "DejaVuSans-Bold.ttf"],
    "semi":     ["Poppins-SemiBold.ttf", "DejaVuSans-Bold.ttf"],
    "ui":       ["Poppins-SemiBold.ttf", "DejaVuSans-Bold.ttf"],
    "body":     ["Inter-Regular.ttf", "DejaVuSans.ttf"],
    "bodybold": ["Poppins-Bold.ttf", "DejaVuSans-Bold.ttf"],
    "serif":    ["DejaVuSerif-Bold.ttf"],
    "hand":     ["Caveat-Bold.ttf", "DejaVuSerif.ttf"],
}
EMOJI = Path("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf")
STRIKE = 109

@functools.lru_cache(maxsize=256)
def _find(name):
    p = FONTS / name
    if p.exists(): return str(p)
    for d in SYS:
        if (d / name).exists(): return str(d / name)
    return None

@functools.lru_cache(maxsize=512)
def font(role, size):
    for n in STACK.get(role, STACK["body"]):
        p = _find(n)
        if p:
            try: return ImageFont.truetype(p, size)
            except OSError: continue
    return ImageFont.load_default(size)

@functools.lru_cache(maxsize=1)
def _ef():
    try: return ImageFont.truetype(str(EMOJI), STRIKE) if EMOJI.exists() else None
    except OSError: return None

_RE = re.compile("([\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF"
                 "\U00002B00-\U00002BFF\U0000FE0F\U0000200D\U000020E3]+)")

def _seg(t):
    return [("emo" if _RE.fullmatch(p) else "txt", p) for p in _RE.split(t) if p]

def _toks(c):
    out, cur = [], ""
    for ch in c:
        if cur and ch not in "\u200d\ufe0f\u20e3" and not cur.endswith("\u200d"):
            out.append(cur); cur = ch
        else: cur += ch
    if cur: out.append(cur)
    return out

def tw(t, f):
    w = 0
    for k, c in _seg(t):
        w += int(f.getlength(c)) if k == "txt" else int(len(_toks(c)) * f.size * 1.15)
    return w

def draw_text(img, xy, t, f, fill=(0, 0, 0)):
    d = ImageDraw.Draw(img); x, y = xy; ef = _ef(); asc, _ = f.getmetrics()
    for k, c in _seg(t):
        if k == "txt":
            d.text((x, y), c, font=f, fill=fill); x += int(f.getlength(c))
        else:
            box = int(f.size * 1.15)
            for tok in _toks(c):
                if ef:
                    try:
                        s = Image.new("RGBA", (STRIKE + 24, STRIKE + 24), (0, 0, 0, 0))
                        ImageDraw.Draw(s).text((12, 12), tok, font=ef, embedded_color=True)
                        bb = s.getbbox()
                        if bb:
                            g = s.crop(bb); sc = f.size / max(g.height, 1)
                            g = g.resize((max(1, int(g.width * sc)), max(1, int(g.height * sc))), Image.LANCZOS)
                            img.paste(g, (int(x + (box - g.width) / 2), int(y + asc - g.height)), g)
                    except Exception: pass
                x += box
    return x

def wrap(t, f, mw):
    lines = []
    for para in t.split("\n"):
        if not para.strip(): lines.append(""); continue
        cur = ""
        for w in para.split(" "):
            trial = (cur + " " + w).strip()
            if tw(trial, f) <= mw or not cur: cur = trial
            else: lines.append(cur); cur = w
        if cur: lines.append(cur)
    return lines

def autofit(t, role, mw, mh, hi=140, lo=18, lr=1.18):
    best = (lo, wrap(t, font(role, lo), mw))
    for s in range(hi, lo - 1, -2):
        f = font(role, s); ls = wrap(t, f, mw)
        if all(tw(l, f) <= mw for l in ls) and len(ls) * s * lr <= mh: return s, ls
        best = (s, ls)
    return best

def block(img, box, t, role, fill=(0, 0, 0), align="center", valign="center",
          hi=140, lo=18, lr=1.18, size=None):
    x0, y0, x1, y1 = box; mw, mh = x1 - x0, y1 - y0
    fs, ls = (size, wrap(t, font(role, size), mw)) if size else autofit(t, role, mw, mh, hi, lo, lr)
    f = font(role, fs); lh = int(fs * lr); tot = len(ls) * lh
    y = y0 if valign == "top" else (y0 + (mh - tot) // 2 if valign == "center" else y1 - tot)
    for l in ls:
        w = tw(l, f)
        x = x0 if align == "left" else (x0 + (mw - w) // 2 if align == "center" else x1 - w)
        draw_text(img, (x, y), l, f, fill=fill); y += lh
    return tot

W, H, FOOT = 1080, 1350, 96
HANDLE = "@the_gyani_memer"
THEMES = [
    {"bg": (14, 14, 16),  "fg": (245, 245, 247), "accent": (255, 176, 32),  "muted": (140, 140, 150)},
    {"bg": (17, 20, 32),  "fg": (240, 244, 255), "accent": (91, 156, 255),  "muted": (130, 140, 165)},
    {"bg": (24, 14, 20),  "fg": (250, 240, 245), "accent": (255, 92, 122),  "muted": (160, 130, 145)},
    {"bg": (13, 24, 20),  "fg": (238, 250, 244), "accent": (46, 214, 148),  "muted": (125, 155, 145)},
    {"bg": (22, 16, 28),  "fg": (246, 240, 252), "accent": (178, 122, 255), "muted": (150, 135, 170)},
]

def _c(bg): return Image.new("RGB", (W, H), bg)
def _rr(d, b, r, f): d.rounded_rectangle(b, radius=r, fill=f)

def _foot(img, th, label=""):
    d = ImageDraw.Draw(img); y = H - FOOT
    d.rectangle((0, y, W, H), fill=th["bg"])
    d.line((56, y, W - 56, y), fill=th["muted"], width=2)
    draw_text(img, (56, y + 26), HANDLE, font("ui", 30), fill=th["accent"])
    if label:
        fl = font("ui", 26)
        draw_text(img, (W - 56 - tw(label, fl), y + 29), label, fl, fill=th["muted"])

def _wash(img, th):
    d = ImageDraw.Draw(img)
    for i in range(0, H, 3):
        a = max(0, 1 - i / (H * .75)) ** 2 * .16
        d.rectangle((0, i, W, i + 3),
                    fill=tuple(int(th["bg"][k] + (th["accent"][k] - th["bg"][k]) * a) for k in range(3)))
    return img

def gyan(c, th):
    img = _wash(_c(th["bg"]), th); d = ImageDraw.Draw(img)
    tag = c.get("tag", "AAJ KA GYAN"); ft = font("ui", 30); w = tw(tag, ft)
    d.rounded_rectangle((80, 118, 80 + w + 56, 186), radius=34, fill=th["accent"])
    draw_text(img, (108, 136), tag, ft, fill=(16, 16, 18))
    setup, punch = c.get("setup", ""), c.get("punch", "")
    top, bot, gap = 250, H - FOOT - 70, 64
    sc = Image.new("RGB", (W, H))
    h1 = block(sc, (110, 0, W - 80, 420), setup, "semi", align="left", valign="top", hi=64, lo=30)
    h2 = block(sc, (80, 0, W - 80, bot - top - h1 - gap), punch, "black",
               align="left", valign="top", hi=104, lo=40, lr=1.14)
    y = top + max(0, (bot - top - (h1 + gap + h2)) // 2)
    d.rectangle((80, y + 4, 86, y + h1 - 4), fill=th["accent"])
    block(img, (110, y, W - 80, y + h1), setup, "semi", fill=th["muted"], align="left", valign="top", hi=64, lo=30)
    block(img, (80, y + h1 + gap, W - 80, bot), punch, "black", fill=th["fg"],
          align="left", valign="top", hi=104, lo=40, lr=1.14)
    _foot(img, th, c.get("label", "")); return img

def chat(c, th):
    bg, fg, them, me = (11, 20, 20), (233, 237, 239), (32, 44, 51), (0, 92, 75)
    img = _c(bg); d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 150), fill=(31, 44, 52))
    name = c.get("contact", "Mummy")
    d.ellipse((44, 34, 156, 146), fill=th["accent"])
    fi = font("bold", 54); ini = name.strip()[:1].upper() or "?"
    draw_text(img, (100 - tw(ini, fi) // 2, 58), ini, fi, fill=(20, 20, 20))
    draw_text(img, (188, 52), name, font("ui", 42), fill=fg)
    draw_text(img, (188, 106), c.get("status", "online"), font("body", 27), fill=(140, 190, 175))
    pad, rad, maxw = 30, 34, 700
    msgs = c.get("messages", [])[:9]; avail = H - FOOT - 240
    for fs in range(38, 25, -2):
        laid, gap = [], 26 if fs >= 34 else 18
        for m in msgs:
            f = font("body", fs); ls = wrap(m.get("text", ""), f, maxw - 2 * pad); lh = int(fs * 1.3)
            bw = min(maxw, max((tw(l, f) for l in ls), default=0) + 2 * pad + 90)
            laid.append((m, f, ls, lh, bw, len(ls) * lh + 2 * pad + (26 if m.get("time") else 0)))
        tot = sum(l[5] for l in laid) + gap * max(len(laid) - 1, 0)
        if tot <= avail: break
    y = 200 + max(0, (avail - tot) // 2)
    for m, f, ls, lh, bw, bh in laid:
        mine = m.get("from") == "me"; x0 = W - 56 - bw if mine else 56
        _rr(d, (x0, y, x0 + bw, y + bh), rad, me if mine else them)
        ty = y + pad
        for l in ls: draw_text(img, (x0 + pad, ty), l, f, fill=fg); ty += lh
        ft = font("body", 22); st = m.get("time", "")
        if st: draw_text(img, (x0 + bw - pad - tw(st, ft) - (34 if mine else 0), y + bh - pad - 22), st, ft, fill=(130, 150, 150))
        if mine: draw_text(img, (x0 + bw - pad - 26, y + bh - pad - 24), "\u2713\u2713", font("body", 22), fill=(83, 189, 235))
        y += bh + gap
    _foot(img, th, c.get("label", "")); return img

def duo(c, th):
    img = _c(th["bg"]); d = ImageDraw.Draw(img); ps = c.get("panels", [])[:2]
    if len(ps) < 2: return gyan(c, th)
    body = H - FOOT
    for i, p in enumerate(ps):
        y0, y1 = int(i * body / 2), int((i + 1) * body / 2)
        d.rectangle((0, y0, W, y1), fill=th["bg"] if i == 0 else tuple(min(255, v + 14) for v in th["bg"]))
        lab = p.get("label", ""); fl = font("ui", 30); lw = tw(lab, fl)
        col = th["accent"] if i == 0 else th["fg"]
        d.rounded_rectangle((72, y0 + 56, 72 + lw + 52, y0 + 120), radius=32, fill=col)
        draw_text(img, (98, y0 + 74), lab, fl, fill=(16, 16, 18))
        block(img, (72, y0 + 156, W - 72, y1 - 60), p.get("text", ""), "black", fill=th["fg"],
              align="left", valign="center", hi=88, lo=32, lr=1.16)
    d.line((0, body // 2, W, body // 2), fill=th["accent"], width=5)
    _foot(img, th, c.get("label", "")); return img

def search(c, th):
    img = _c((255, 255, 255)); d = ImageDraw.Draw(img)
    logo = [("G", (66, 133, 244)), ("o", (219, 68, 55)), ("o", (244, 180, 0)),
            ("g", (66, 133, 244)), ("l", (15, 157, 88)), ("e", (219, 68, 55))]
    fl = font("bold", 96); x = (W - sum(tw(a, fl) for a, _ in logo)) // 2
    for ch, col in logo: draw_text(img, (x, 190), ch, fl, fill=col); x += tw(ch, fl)
    sug = c.get("suggestions", [])[:5]
    by = 300 + max(0, (H - 300 - 140 - (108 + 130 + 44 + 92 * len(sug))) // 2)
    d.rounded_rectangle((90, by, W - 90, by + 108), radius=54, fill=(255, 255, 255), outline=(218, 220, 224), width=3)
    d.ellipse((140, by + 36, 176, by + 72), outline=(120, 124, 130), width=6)
    d.line((170, by + 66, 190, by + 86), fill=(120, 124, 130), width=6)
    fq = font("body", 40); q = c.get("query", "")
    while tw(q, fq) > W - 380 and fq.size > 22: fq = font("body", fq.size - 2)
    draw_text(img, (222, by + 54 - fq.size // 2 - 4), q, fq, fill=(32, 33, 36))
    y = by + 130
    d.rounded_rectangle((90, y, W - 90, y + 44 + 92 * len(sug)), radius=28, fill=(255, 255, 255), outline=(232, 234, 237), width=3)
    y += 22; fs = font("body", 36)
    while sug and max(tw(t, fs) for t in sug) > W - 400 and fs.size > 30: fs = font("body", fs.size - 2)
    def clip(t):
        if tw(t, fs) <= W - 400: return t
        while t and tw(t + "\u2026", fs) > W - 400: t = t[:-1]
        return t.rstrip() + "\u2026"
    for it in [clip(t) for t in sug]:
        d.ellipse((140, y + 30, 172, y + 62), outline=(150, 154, 160), width=5)
        d.line((167, y + 57, 184, y + 74), fill=(150, 154, 160), width=5)
        draw_text(img, (222, y + 46 - fs.size // 2 - 4), it, fs, fill=(32, 33, 36)); y += 92
    ft = font("ui", 28); tail = (HANDLE + "   " + c.get("label", "")).rstrip()
    draw_text(img, (W // 2 - tw(tail, ft) // 2, H - 74), tail, ft, fill=(150, 154, 160))
    return img

def aichat(c, th):
    bg, fg = (18, 18, 20), (236, 236, 240)
    img = _c(bg); d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 118), fill=(24, 24, 27))
    draw_text(img, (56, 44), c.get("app", "Assistant"), font("ui", 34), fill=fg)
    d.ellipse((W - 104, 40, W - 56, 88), fill=(58, 58, 64))
    laid = []
    for t in c.get("turns", [])[:6]:
        mine = t.get("from") == "me"; f = font("body", 37)
        ls = wrap(t.get("text", ""), f, 640 if mine else W - 210); lh = int(37 * 1.42)
        laid.append((mine, f, ls, lh, len(ls) * lh + (56 if mine else 0)))
    tot = sum(l[4] for l in laid) + 46 * max(len(laid) - 1, 0)
    y = 170 + max(0, (H - FOOT - 210 - tot) // 2)
    for mine, f, ls, lh, h in laid:
        if mine:
            bw = max(tw(l, f) for l in ls) + 64; x0 = W - 56 - bw
            _rr(d, (x0, y, x0 + bw, y + h), 26, (44, 44, 50)); ty = y + 28
            for l in ls: draw_text(img, (x0 + 32, ty), l, f, fill=fg); ty += lh
        else:
            d.ellipse((56, y + 2, 106, y + 52), fill=(16, 132, 118))
            draw_text(img, (70, y + 10), "\u2726", font("bold", 30), fill=(255, 255, 255)); ty = y
            for l in ls: draw_text(img, (134, ty), l, f, fill=(214, 214, 220)); ty += lh
        y += h + 46
    d.rounded_rectangle((56, H - FOOT - 96, W - 56, H - FOOT - 20), radius=38, fill=(32, 32, 36))
    draw_text(img, (96, H - FOOT - 74), c.get("placeholder", "Ask anything"), font("body", 31), fill=(110, 110, 118))
    _foot(img, {"bg": bg, "fg": fg, "accent": (16, 190, 160), "muted": (150, 150, 158)}, c.get("label", ""))
    return img

def lockscreen(c, th):
    img = _c((10, 12, 20)); d = ImageDraw.Draw(img)
    for i in range(0, H, 3):
        a = i / H
        d.rectangle((0, i, W, i + 3), fill=(int(10 + 26 * a), int(12 + 20 * a), int(24 + 34 * a)))
    ft = font("body", 190); t = c.get("time", "2:47")
    draw_text(img, (W // 2 - tw(t, ft) // 2, 120), t, ft, fill=(250, 250, 252))
    fd = font("body", 34); dt = c.get("date", "")
    draw_text(img, (W // 2 - tw(dt, fd) // 2, 96), dt, fd, fill=(190, 192, 205))
    y = 400
    for n in c.get("notifications", [])[:5]:
        f = font("body", 32); ls = wrap(n.get("text", ""), f, W - 230)
        h = 96 + len(ls) * int(32 * 1.34)
        d.rounded_rectangle((56, y, W - 56, y + h), radius=30, fill=(58, 62, 78))
        d.rounded_rectangle((88, y + 26, 140, y + 78), radius=14, fill=tuple(n.get("tint", (120, 130, 150))))
        draw_text(img, (160, y + 36), n.get("app", "").upper(), font("ui", 25), fill=(206, 210, 225))
        fw = font("body", 25); wn = n.get("when", "")
        draw_text(img, (W - 92 - tw(wn, fw), y + 36), wn, fw, fill=(176, 180, 196))
        ty = y + 78
        for l in ls: draw_text(img, (92, ty), l, f, fill=(248, 248, 252)); ty += int(32 * 1.34)
        y += h + 22
        if y > H - FOOT - 120: break
    _foot(img, {"bg": (10, 12, 20), "fg": (240, 242, 250), "accent": (150, 170, 255), "muted": (120, 126, 150)}, c.get("label", ""))
    return img

def linkedin(c, th):
    img = _c((232, 233, 235)); d = ImageDraw.Draw(img)
    body = c.get("body", ""); avail = H - FOOT - 120
    for s in range(38, 17, -1):
        fb = font("body", s); ls = wrap(body, fb, W - 220); lead = int(s * 1.42)
        ch = 210 + len(ls) * lead + 150
        if ch <= avail: break
    top = max(60, (H - FOOT - ch) // 2)
    d.rounded_rectangle((50, top, W - 50, top + ch), radius=16, fill=(255, 255, 255))
    name = c.get("name", "Rahul Sharma")
    d.ellipse((92, top + 46, 196, top + 150), fill=(10, 102, 194))
    fi = font("bold", 46); ini = "".join(w[0] for w in name.split()[:2]).upper()
    draw_text(img, (144 - tw(ini, fi) // 2, top + 72), ini, fi, fill=(255, 255, 255))
    draw_text(img, (222, top + 52), name, font("ui", 36), fill=(0, 0, 0))
    fh = font("body", 27); hd = c.get("headline", "")
    while tw(hd, fh) > W - 300 and fh.size > 18: fh = font("body", fh.size - 1)
    draw_text(img, (222, top + 100), hd, fh, fill=(105, 105, 105))
    draw_text(img, (222, top + 136), c.get("age", "2h") + "  \u00b7  Edited", font("body", 25), fill=(140, 140, 140))
    y = top + 200
    for l in ls: draw_text(img, (92, y), l, fb, fill=(20, 20, 20)); y += lead
    y += 26; d.line((92, y, W - 92, y), fill=(226, 226, 228), width=2); y += 26
    for i, col in enumerate([(10, 102, 194), (201, 74, 74), (240, 180, 41)]):
        d.ellipse((92 + i * 34, y, 130 + i * 34, y + 38), fill=col, outline=(255, 255, 255), width=3)
    draw_text(img, (204, y + 4), c.get("reactions", "1,247") + "   \u00b7   " + c.get("comments", "89") + " comments",
              font("body", 27), fill=(105, 105, 105))
    ft = font("ui", 28); tail = (HANDLE + "   " + c.get("label", "")).rstrip()
    draw_text(img, (W // 2 - tw(tail, ft) // 2, H - 72), tail, ft, fill=(130, 132, 136))
    return img

def marksheet(c, th):
    paper, ink = (247, 244, 236), (28, 28, 32)
    img = _c(paper); d = ImageDraw.Draw(img)
    d.rectangle((44, 44, W - 44, H - 44), outline=(178, 170, 152), width=5)
    d.rectangle((60, 60, W - 60, H - 60), outline=(206, 198, 180), width=2)
    block(img, (100, 110, W - 100, 210), c.get("title", ""), "serif", fill=ink, hi=64, lo=30)
    block(img, (100, 214, W - 100, 274), c.get("subtitle", ""), "body", fill=(110, 104, 92), hi=32, lo=20)
    d.line((100, 300, W - 100, 300), fill=(178, 170, 152), width=3)
    rows = c.get("rows", [])[:8]; y = 340
    avail = (H - 430 - 340) if c.get("note") else (H - 300 - 340)
    rh = max(72, min(120, int(avail / max(len(rows), 1))))
    fr, fv = font("body", 36), font("bodybold", 36)
    for i, row in enumerate(rows):
        if i % 2 == 0: d.rectangle((100, y - 8, W - 100, y + rh - 16), fill=(240, 236, 226))
        left, right = (list(row) + ["", ""])[:2]
        f2 = fr
        while tw(left, f2) > W - 460 and f2.size > 20: f2 = font("body", f2.size - 2)
        draw_text(img, (120, y + rh // 2 - f2.size // 2 - 10), left, f2, fill=ink)
        draw_text(img, (W - 120 - tw(right, fv), y + rh // 2 - fv.size // 2 - 10), right, fv, fill=(178, 44, 44))
        d.line((100, y + rh - 14, W - 100, y + rh - 14), fill=(216, 208, 190), width=2); y += rh
    if c.get("note"):
        d.rectangle((100, y + 30, W - 100, y + 34), fill=(178, 170, 152))
        block(img, (100, y + 60, W - 100, H - 190), c["note"], "hand", fill=(178, 44, 44), valign="top", hi=52, lo=26)
    ft = font("ui", 28); tail = (HANDLE + "   " + c.get("label", "")).rstrip()
    draw_text(img, (W // 2 - tw(tail, ft) // 2, H - 120), tail, ft, fill=(150, 144, 130))
    return img

def news(c, th):
    img = _c((16, 18, 24)); d = ImageDraw.Draw(img)
    for i in range(0, H, 3):
        a = (i / H) ** 1.4 * .5
        d.rectangle((0, i, W, i + 3), fill=(int(16 + 26 * a), int(18 + 12 * a), int(24 + 10 * a)))
    sc = Image.new("RGB", (W, H))
    hh = block(sc, (100, 0, W - 100, 420), c.get("headline", ""), "black", align="left", valign="top", hi=76, lo=32, lr=1.14)
    card = hh + 76; y = max(120, (H - FOOT - (76 + 14 + card + 14 + 68)) // 2)
    kick = c.get("kicker", "BREAKING"); fk = font("black", 40)
    d.rectangle((70, y, 70 + tw(kick, fk) + 60, y + 76), fill=(210, 32, 42))
    draw_text(img, (100, y + 14), kick, fk, fill=(255, 255, 255))
    y += 90; d.rectangle((70, y, W - 70, y + card), fill=(248, 248, 250))
    block(img, (100, y + 38, W - 100, y + card - 38), c.get("headline", ""), "black",
          fill=(18, 18, 22), align="left", hi=76, lo=32, lr=1.14)
    y += card + 14; d.rectangle((70, y, W - 70, y + 68), fill=(24, 26, 34))
    ft = font("ui", 30); tk = c.get("ticker", "")
    while tw(tk, ft) > W - 200 and ft.size > 18: ft = font("ui", ft.size - 2)
    draw_text(img, (100, y + 18), tk, ft, fill=(255, 214, 120))
    _foot(img, {"bg": (16, 18, 24), "fg": (240, 240, 245), "accent": (255, 92, 92), "muted": (120, 124, 140)}, c.get("label", ""))
    return img

R = {"gyan": gyan, "chat": chat, "duo": duo, "search": search, "aichat": aichat,
     "lockscreen": lockscreen, "linkedin": linkedin, "marksheet": marksheet, "news": news}

def render(c):
    th = THEMES[int(c["theme"]) % len(THEMES)] if c.get("theme") is not None \
         else THEMES[abs(hash(c.get("punch") or c.get("label") or "x")) % len(THEMES)]
    return R.get(c.get("format", "gyan"), gyan)(c, th)
