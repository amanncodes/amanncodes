"""Builds README.md and assets/*.svg from live GitHub data. Standard library only.
`python generate.py` runs live (needs GITHUB_TOKEN); `--seed` uses seed.json."""
import base64, json, math, os, sys, textwrap, urllib.request
from datetime import date, datetime, timedelta, timezone
from html import escape

USER = "amanncodes"
NAME = "AMANN"
TOKEN = os.getenv("GITHUB_TOKEN", "")
TODAY = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()  # IST

RED, CREAM, MUTED, PANEL = "#e50914", "#ffffff", "#a3a3a3", "#141414"
SANS = "Helvetica,Arial,sans-serif"

# Bebas Neue (SIL OFL, see fonts/OFL.txt) is embedded so every visitor sees the same type.
with open("fonts/bebas-neue.woff2", "rb") as fh:
    FONT_CSS = ("<style>@font-face{font-family:Bebas;src:url(data:font/woff2;base64,"
                + base64.b64encode(fh.read()).decode() + ") format('woff2')}</style>")
# Every animation starts from a "from" state and rests on the finished picture, so
# switching motion off (reduced-motion setting) still shows all the information.
MOTION = """<style>
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
@keyframes slide{from{opacity:0;transform:translateX(-26px)}}
@keyframes sweep{0%,55%{transform:translateX(0)}85%,100%{transform:translateX(860px)}}
@keyframes shine{0%{transform:translateX(0)}14%,100%{transform:translateX(420px)}}
@keyframes pulse{50%{opacity:.45}}
@keyframes draw{0%{stroke-dashoffset:1}22%,100%{stroke-dashoffset:0}}
@keyframes grow{0%{transform:scaleX(0)}22%,100%{transform:scaleX(1)}}
@keyframes fade{0%,8%{opacity:0}26%,100%{opacity:1}}
.in{animation:slide .9s ease-out both}
.bar{transform-box:fill-box;transform-origin:left;animation:grow 12s ease-out infinite}
.line{stroke-dasharray:1;animation:draw 12s ease-in-out infinite}
.area{animation:fade 12s ease-out infinite}
</style>"""
# frames of the cat clip, stacked top to bottom in one JPEG
with open("art/cat-sprite.jpg", "rb") as fh:
    SPRITE = base64.b64encode(fh.read()).decode()
FRAMES, FPS, REST = 27, 12, 3.0

# advance widths for ASCII 32-126, per 1000 units
WIDTHS = [160,210,336,412,400,589,417,188,276,276,422,400,188,270,188,389] + [400]*10 + [
    188,188,400,400,400,363,696,401,404,383,406,363,344,391,420,192,265,414,344,538,427,400,
    386,400,403,372,364,402,382,557,406,394,362,276,389,276,400,300,500,401,404,383,406,363,
    344,391,420,192,265,414,344,538,427,400,386,400,403,372,364,402,382,557,406,394,362,276,
    500,276,400]

# (top-left, bottom-right, decoration) for each card position
RECENT_ART = [("#d9641e", "#14412b", "stripes"), ("#a58a24", "#35185c", "rings"),
              ("#3f7cac", "#101c45", "halo"), ("#59699b", "#8c1c33", "red")]
TOP_ART = [("#f0512f", "#8f1d1d", "stripes"), ("#6d3f63", "#2a1630", "magenta"),
           ("#b8952c", "#3f1d6b", "rings"), ("#3158c9", "#4b1d7a", "layers")]

# ---------------------------------------------------------------- data

def get(url, body=None, raw=False):
    headers = {"User-Agent": USER}
    if TOKEN and url.startswith("https://api.github.com"):
        headers["Authorization"] = f"Bearer {TOKEN}"
    with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=30) as r:
        data = r.read()
        return (data, r.headers.get_content_type()) if raw else json.loads(data)

def slim(r):
    return {"name": r["name"], "url": r["html_url"], "stars": r["stargazers_count"],
            "language": r.get("language"), "description": r.get("description"),
            "pushed_at": r["pushed_at"]}

def live():
    repos, page = [], 1
    while True:
        batch = get(f"https://api.github.com/users/{USER}/repos?per_page=100&page={page}")
        repos += batch
        page += 1
        if len(batch) < 100:
            break
    repos = [r for r in repos if not r["fork"] and r["name"].lower() != USER]
    langs = {}
    for r in repos:
        for k, v in get(r["languages_url"]).items():
            langs[k] = langs.get(k, 0) + v
    query = ('{user(login:"%s"){createdAt '
             'repositories(ownerAffiliations:OWNER,privacy:PUBLIC){totalCount}'
             'starredRepositories{totalCount}'
             'pinnedItems(first:6,types:REPOSITORY){nodes{... on Repository{'
             'name url description stargazerCount pushedAt}}}'
             'contributionsCollection{restrictedContributionsCount contributionCalendar{'
             'totalContributions weeks{contributionDays{date contributionCount}}}}}}' % USER)
    user = get("https://api.github.com/graphql", json.dumps({"query": query}).encode())["data"]["user"]
    cal = user["contributionsCollection"]["contributionCalendar"]
    private = user["contributionsCollection"]["restrictedContributionsCount"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        longest = max(longest, run)
    # today with no commits yet does not break the current streak
    tail = days if days[-1]["contributionCount"] else days[:-1]
    current = 0
    for d in reversed(tail):
        if not d["contributionCount"]:
            break
        current += 1
    img, mime = get(f"https://github.com/{USER}.png?size=460", raw=True)
    recent = sorted(repos, key=lambda r: r["pushed_at"], reverse=True)[:4]
    top = sorted(repos, key=lambda r: (r["stargazers_count"], r["pushed_at"]), reverse=True)[:4]
    pinned = [{"name": p["name"], "url": p["url"], "description": p["description"],
               "stars": p["stargazerCount"], "pushed_at": p["pushedAt"]}
              for p in user["pinnedItems"]["nodes"] if p]
    pinned.sort(key=lambda p: p["pushed_at"] or "", reverse=True)  # latest work first
    # same numbers as the Repositories and Stars tabs on the profile
    return {"count": user["repositories"]["totalCount"],
            "stars": user["starredRepositories"]["totalCount"],
            "since": int(user["createdAt"][:4]), "languages": langs,
            "recent": [slim(r) for r in recent], "top": [slim(r) for r in top],
            "pinned": pinned or [slim(r) for r in top],
            "stats": [cal["totalContributions"], current, longest],
            "private": private,
            "days": [[x["contributionCount"] for x in w["contributionDays"]] for w in cal["weeks"]],
            "avatar": f"data:{mime};base64,{base64.b64encode(img).decode()}"}

# ---------------------------------------------------------------- drawing

# Screenshots or GIFs of the projects: art/previews/<repo-name>.gif (or .png .jpg .jpeg .webp)
PREVIEWS = "art/previews"
MIMES = {"gif": "image/gif", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
         "webp": "image/webp"}

def preview(name, w, h, x=0, y=0):
    """The project's own picture, cropped to fill the box, or "" if there is none.
    It is embedded, because an SVG shown as an image cannot load outside files."""
    for f in sorted(os.listdir(PREVIEWS)) if os.path.isdir(PREVIEWS) else []:
        stem, _, ext = f.rpartition(".")
        if stem.lower() == name.lower() and ext.lower() in MIMES:
            with open(f"{PREVIEWS}/{f}", "rb") as fh:
                data = base64.b64encode(fh.read()).decode()
            return (f"<image href='data:{MIMES[ext.lower()]};base64,{data}' x='{x}' y='{y}' "
                    f"width='{w}' height='{h}' preserveAspectRatio='xMidYMid slice'/>")
    return ""

def svg(w, h, body):
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' "
            f"viewBox='0 0 {w} {h}'>{FONT_CSS}{MOTION}{body}</svg>")

def text(x, y, s, size, color=CREAM, font=SANS, weight=400, extra=""):
    return (f"<text x='{x}' y='{y}' font-family='{font}' font-size='{size}' "
            f"font-weight='{weight}' fill='{color}' {extra}>{escape(str(s))}</text>")

def width(s, size):
    return sum(WIDTHS[ord(c) - 32] if 32 <= ord(c) < 127 else 400 for c in s) * size / 1000

def title_lines(name, size, room):
    words = name.replace("-", " ").replace("_", " ").upper().split()
    lines = [""]
    for i, word in enumerate(words):
        trial = f"{lines[-1]} {word}".strip()
        if width(trial, size) <= room:
            lines[-1] = trial
        elif len(lines) == 1 and lines[0]:
            lines.append(word)
        else:
            lines[-1] = trial
            break
    for i, line in enumerate(lines):
        if width(line, size) > room:
            while line and width(line + "...", size) > room:
                line = line[:-1].rstrip()
            lines[i] = line + "..."
    # anything left over is marked on the last line
    if len("".join(lines).replace(" ", "").rstrip(".")) < len("".join(words).rstrip(".")) \
            and not lines[-1].endswith("..."):
        line = lines[-1]
        while line and width(line + "...", size) > room:
            line = line[:-1].rstrip()
        lines[-1] = line + "..."
    return lines

# frames to show, leaving out the ones where she barely moves (0, 9-10, 18-20)
# frames 22-26 have a ring painted into them, so she holds frame 21 (paw on bell) instead
PLAY = list(range(1, 9)) + list(range(11, 18)) + [21] * 6
CLIP_FPS, LOOP, WIPE = 14, 10.0, 2.0

def cat_clip():
    keys = "".join(f"{100 * i / CLIP_FPS / LOOP:.2f}%{{transform:translateY({-320 * f}px)}}"
                   for i, f in enumerate(PLAY))
    keys += f"{100 * len(PLAY) / CLIP_FPS / LOOP:.2f}%,100%{{transform:translateY(0)}}"
    return (f"<style>@keyframes cat{{{keys}}}</style>"
            "<svg x='418' y='57' width='602' height='463' viewBox='0 0 416 320'>"
            f"<image href='data:image/jpeg;base64,{SPRITE}' width='416' height='{320 * FRAMES}' "
            f"style='animation:cat {LOOP}s step-end infinite'/></svg>")

BELL = (725, 371)   # where her bell sits on the banner
STRIKE = 21         # cat frame on which she rings it

def wobbly(rx, ry, phase):
    """A closed, slightly uneven ellipse, so a ring looks inked by hand."""
    pts = []
    for k in range(48):
        a = math.tau * k / 48
        r = 1 + .035 * math.sin(5 * a + phase) + .02 * math.sin(9 * a - phase)
        pts.append(f"{rx * r * math.cos(a):.1f} {ry * r * math.sin(a):.1f}")
    return "M" + "L".join(pts) + "Z"

def intro():
    """Plays once per page load. The banner starts under dark night clouds; when she
    rings the bell, a few hand-drawn rings and sparkles drift out and the clouds clear.
    Nothing here repeats, and reduced motion skips it because the resting state is clear."""
    ring = (PLAY.index(STRIKE) + 1) / CLIP_FPS
    x, y = BELL
    clouds = "".join(
        f"<ellipse cx='{cx}' cy='{cy}' rx='{rx}' ry='{ry}' fill='url(#puff)'/>"
        for cx, cy, rx, ry in ((90, 90, 270, 130), (380, 40, 300, 110), (210, 270, 330, 150),
                               (60, 450, 280, 140), (450, 420, 300, 130), (520, 190, 200, 120),
                               (900, 40, 240, 100), (930, 490, 260, 120), (660, 520, 260, 90)))
    chime = ""
    for n, (phase, thick) in enumerate(((0, 4), (2.1, 3), (4.2, 2.2))):
        path = wobbly(250, 78, phase)
        anim = f"opacity:0;animation:chime 1.7s cubic-bezier(.2,.6,.4,1) {ring + .24 * n:.2f}s 1 both"
        chime += (f"<g style='{anim}'>"
                  f"<path d='{path}' fill='none' stroke='#8fa6d6' stroke-opacity='.55' stroke-width='{thick + 3}' "
                  "stroke-linejoin='round' vector-effect='non-scaling-stroke'/>"
                  f"<path d='{path}' fill='none' stroke='#fff6dc' stroke-width='{thick}' stroke-linejoin='round' "
                  "vector-effect='non-scaling-stroke'/></g>")
    star = "M0-11Q2-2 11 0Q2 2 0 11Q-2 2-11 0Q-2-2 0-11Z"
    for n, (dx, dy, size) in enumerate(((-108, -34, 1.1), (112, -46, .8), (138, 26, 1.0),
                                        (-132, 30, .7), (58, -78, .65))):
        chime += (f"<g transform='translate({dx} {dy}) scale({size})'><path d='{star}' fill='#ffe9a8' "
                  "stroke='#c99a4a' stroke-width='1.2' style='opacity:0;transform-box:fill-box;"
                  f"transform-origin:center;animation:twinkle 1s ease-out {ring + .15 + .13 * n:.2f}s 1 both'/></g>")
    return (
        "<style>@keyframes cover{from,to{opacity:1}}"
        "@keyframes wave{from{transform:scale(.02)}to{transform:scale(1)}}"
        "@keyframes chime{0%{transform:scale(.08);opacity:0}12%{opacity:1}60%{opacity:.8}"
        "100%{transform:scale(1.15);opacity:0}}"
        "@keyframes twinkle{0%{opacity:0;transform:scale(.2)}45%{opacity:1;transform:scale(1.15)}"
        "100%{opacity:0;transform:scale(.6) translateY(-12px)}}"
        "@keyframes drift{to{transform:translateX(46px)}}</style>"
        "<radialGradient id='puff'><stop offset='0' stop-color='#4a4d55' stop-opacity='.9'/>"
        "<stop offset='.6' stop-color='#26282e' stop-opacity='.7'/>"
        "<stop offset='1' stop-color='#26282e' stop-opacity='0'/></radialGradient>"
        # soft window that keeps the cat visible while everything else is hidden
        "<radialGradient id='peek'><stop offset='.45' stop-color='#000' stop-opacity='.92'/>"
        "<stop offset='1' stop-color='#000' stop-opacity='0'/></radialGradient>"
        "<radialGradient id='hole'><stop offset='.7' stop-color='#000'/>"
        "<stop offset='1' stop-color='#000' stop-opacity='0'/></radialGradient>"
        "<mask id='veil' maskUnits='userSpaceOnUse' x='0' y='0' width='960' height='520'>"
        "<rect width='960' height='520' fill='#fff'/>"
        "<ellipse cx='722' cy='300' rx='210' ry='250' fill='url(#peek)'/>"
        f"<g transform='translate({x} {y})'><ellipse rx='1500' ry='1000' fill='url(#hole)' "
        f"style='animation:wave {WIPE}s cubic-bezier(.45,.05,.55,.95) {ring:.2f}s both'/></g></mask>"
        f"<g style='opacity:0;animation:cover {ring + WIPE:.2f}s linear'><g mask='url(#veil)'>"
        "<rect width='960' height='520' fill='#0c0d10'/>"
        f"<g style='animation:drift {ring + WIPE:.2f}s linear both'>{clouds}</g></g></g>"
        f"<g transform='translate({x} {y})'>{chime}</g>")

def banner(d):
    lang = max(d["languages"], key=d["languages"].get) if d["languages"] else "Code"
    season = TODAY.year - d["since"] + 1
    body = [
        "<defs><clipPath id='card'><rect width='960' height='520' rx='18'/></clipPath>"
        "<linearGradient id='fade'><stop offset='0' stop-color='#151110'/>"
        "<stop offset='.32' stop-color='#151110'/>"
        "<stop offset='.43' stop-color='#4a413d' stop-opacity='.93'/>"
        "<stop offset='.51' stop-color='#9b999b' stop-opacity='.55'/>"
        "<stop offset='.62' stop-color='#dfe6ee' stop-opacity='0'/></linearGradient>"
        "<linearGradient id='sink' x1='0' y1='0' x2='0' y2='1'>"
        "<stop offset='.68' stop-color='#0d0b0b' stop-opacity='0'/>"
        "<stop offset='1' stop-color='#0d0b0b' stop-opacity='.8'/></linearGradient>"
        "<radialGradient id='glow'><stop offset='0' stop-color='#a04a2c' stop-opacity='.42'/>"
        "<stop offset='1' stop-color='#a04a2c' stop-opacity='0'/></radialGradient>"
        "<linearGradient id='in'><stop offset='0' stop-color='#000'/>"
        "<stop offset='.24' stop-color='#fff'/></linearGradient>"
        "</defs>",
        "<g clip-path='url(#card)'><rect width='960' height='520' fill='#d9dde5'/>"]
    body.append(cat_clip())
    body += [
        "<rect width='960' height='520' fill='url(#fade)'/>"
        "<rect width='960' height='520' fill='url(#sink)'/>"
        "<ellipse cx='200' cy='210' rx='290' ry='170' fill='url(#glow)'/>",
        # window bar
        "<rect width='960' height='56' fill='#121316'/><rect y='56' width='960' height='1' fill='#2c2e33'/>"
        "<circle cx='28' cy='28' r='7' fill='#ff5f57'/><circle cx='50' cy='28' r='7' fill='#febc2e'/>"
        "<circle cx='72' cy='28' r='7' fill='#28c840'/>"]
    if d.get("avatar"):
        body.append("<clipPath id='dp'><circle cx='112' cy='28' r='14'/></clipPath>"
                    f"<image href='{d['avatar']}' x='98' y='14' width='28' height='28' clip-path='url(#dp)'/>")
    body += [
        f"<text x='138' y='34' font-family='{SANS}' font-size='16' fill='#e8e8ea'>{USER}"
        "<tspan fill='#6b6f76'> / </tspan>README.md</text>",
        # title block
        "<g class='in'>"
        f"<path d='M50 122l13 8-13 8z' fill='{RED}'/>",
        text(72, 136, "NOW STREAMING", 15, RED, weight=700, extra="letter-spacing='5'"),
        "</g><g class='in' style='animation-delay:.2s'>",
        text(44, 310, NAME, 196, CREAM, "Bebas"),
        f"<clipPath id='name'>{text(44, 310, NAME, 196, CREAM, 'Bebas')}</clipPath>"
        "<linearGradient id='beam'><stop stop-color='#fff' stop-opacity='0'/>"
        f"<stop offset='.5' stop-color='{RED}' stop-opacity='.9'/>"
        "<stop offset='1' stop-color='#fff' stop-opacity='0'/></linearGradient>"
        "<g clip-path='url(#name)'><rect x='-260' y='140' width='200' height='190' fill='url(#beam)' "
        "style='animation:sweep 6s ease-in-out infinite'/></g>"
        "</g><g class='in' style='animation-delay:.45s'>",
        f"<rect x='50' y='338' width='98' height='28' rx='5' fill='none' stroke='{RED}' stroke-width='1.5'/>",
        text(99, 357, f"Season {season}", 15, RED, weight=700, extra="text-anchor='middle'"),
        text(162, 357, f"{d['count']} repositories   {lang}   \u2605 {d['stars']}", 15, "#d8d4cc",
             extra="xml:space='preserve'"),
        "</g><g class='in' style='animation-delay:.65s'>",
        # buttons
        "<rect x='50' y='392' width='176' height='50' rx='8' fill='#fff'/>"
        "<path d='M72 408l15 9-15 9z' fill='#000'/>",
        text(98, 423, "View profile", 17, "#000", weight=700),
        "<rect x='240' y='392' width='160' height='50' rx='8' fill='#8d8a8a' fill-opacity='.38'/>"
        "<circle cx='271' cy='417' r='10' fill='none' stroke='#fff' stroke-width='2'/>",
        text(271, 422, "i", 14, "#fff", weight=700, extra="text-anchor='middle'"),
        text(291, 423, "More info", 17, "#fff", weight=700),
        "</g>", intro(),
        "</g><rect x='.5' y='.5' width='959' height='519' rx='18' fill='none' stroke='#3a3c42'/>"]
    return svg(960, 520, "".join(body))

def panel(h, top, bottom, dx=0):
    """The part of a 960-wide rounded panel that falls inside one image slice."""
    y, height = (1, h + 30) if top else ((-30, h + 22) if bottom else (-30, h + 60))
    return (f"<rect x='{dx + 1}' y='{y}' width='958' height='{height}' rx='18' fill='{PANEL}' "
            "stroke='#fff' stroke-opacity='.05'/>")

def header(title, subtitle):
    # one text element, so the subtitle always follows straight after the title
    return svg(960, 64, panel(64, True, False)
               + f"<text x='22' y='42' font-family='{SANS}' font-size='24' font-weight='700' "
               f"fill='#fff'>{escape(title)}<tspan dx='14' font-size='14' font-weight='400' "
               f"fill='{MUTED}'>{escape(subtitle)}</tspan></text>")

def decoration(kind):
    if kind == "stripes":
        return "".join(f"<path d='M{x} 0h18l-70 150h-18z' fill='#fff' opacity='.13'/>"
                       for x in range(70, 320, 46))
    if kind == "rings":
        return ("".join(f"<circle cx='166' cy='46' r='{r}' fill='none' stroke='#fff' "
                        "stroke-width='7' opacity='.12'/>" for r in (22, 44, 66))
                + "<circle cx='166' cy='46' r='33' fill='none' stroke='#a855f7' stroke-width='7' opacity='.8'/>")
    if kind == "halo":
        return ("<circle cx='166' cy='50' r='62' fill='#3b82f6' opacity='.1'/>"
                "<circle cx='166' cy='50' r='44' fill='#3b82f6' opacity='.55'/>")
    if kind == "red":
        return "<circle cx='160' cy='6' r='52' fill='#e11d48' opacity='.6'/>"
    if kind == "magenta":
        return "<circle cx='156' cy='58' r='46' fill='#d946a8' opacity='.5'/>"
    return "".join(f"<circle cx='{x}' cy='{y}' r='{r}' fill='#c4b5fd' opacity='.16'/>"
                   for x, y, r in ((170, 40, 58), (138, 68, 38), (192, 84, 30)))

def card(i, r, art, caption, note):
    left = 20 + 236 * i - 240 * i  # card position inside its 240-wide slice
    c1, c2, kind = art
    select = f"animation:pick 12s ease-in-out {i * 3}s infinite"
    body = [panel(236, False, True, -240 * i),
            "<style>@keyframes pick{0%,27%,100%{transform:scale(1)}4%,22%{transform:scale(1.05)}}"
            "@keyframes ring{0%,27%,100%{opacity:0}4%,22%{opacity:1}}</style>",
            f"<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop stop-color='{c1}'/>"
            f"<stop offset='1' stop-color='{c2}'/></linearGradient>"
            "<linearGradient id='s' x1='0' y1='0' x2='0' y2='1'><stop offset='.4' stop-opacity='0'/>"
            "<stop offset='1' stop-opacity='.75'/></linearGradient>"
            "<clipPath id='c'><rect width='212' height='150' rx='5'/></clipPath></defs>",
            f"<g transform='translate({left} 6)'><g style='transform-origin:106px 75px;{select}'>"
            f"<g clip-path='url(#c)'><rect width='212' height='150' fill='url(#g)'/>{preview(r['name'], 212, 150) or decoration(kind)}"
            "<rect width='212' height='150' fill='url(#s)'/></g>"
            f"<rect width='212' height='150' rx='5' fill='none' stroke='#fff' stroke-width='2' "
            f"style='opacity:0;{select.replace('pick', 'ring')}'/>"]
    lines = title_lines(r["name"], 34, 188)
    for n, line in enumerate(lines):
        body.append(text(11, 134 - (len(lines) - 1 - n) * 33, line, 34, "#fff", "Bebas"))
    body.append(f"<rect x='10' y='141' width='192' height='3' fill='#666'/>"
                f"<rect class='bar' x='10' y='141' width='192' height='3' fill='{RED}'/></g>")
    body.append(text(2, 178, caption, 13, "#e5e5e5"))
    body.append(text(2, 198, note if len(note) <= 32 else note[:30].rstrip() + "...", 12, MUTED))
    body.append("</g>")
    return svg(240, 236, "".join(body))

def top_card(i, r, art):
    """Top 10 style: a huge outlined numeral tucked behind a tall poster."""
    c1, c2, kind = art
    body = [panel(280, False, True, -240 * i),
            text(70, 226, i + 1, 250, PANEL, "Bebas",
                 extra="text-anchor='middle' stroke='#808080' stroke-width='5'"),
            f"<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop stop-color='{c1}'/>"
            f"<stop offset='1' stop-color='{c2}'/></linearGradient>"
            "<linearGradient id='s' x1='0' y1='0' x2='0' y2='1'><stop offset='.4' stop-opacity='0'/>"
            "<stop offset='1' stop-opacity='.8'/></linearGradient>"
            "<clipPath id='c'><rect width='134' height='220' rx='5'/></clipPath></defs>",
            "<g transform='translate(94 6)'><g clip-path='url(#c)'>"
            f"<rect width='134' height='220' fill='url(#g)'/>"
            + (preview(r['name'], 134, 220) or f"<g transform='translate(-50 20)'>{decoration(kind)}</g>") +
            "<rect width='134' height='220' fill='url(#s)'/>"
            "<path d='M-90 0h30l-60 220h-30z' fill='#fff' opacity='.16' "
            f"style='animation:shine 8s ease-in-out {i * 0.5}s infinite'/></g>"]
    words = r["name"].replace("-", " ").replace("_", " ").upper().split()[:3]
    for n, word in enumerate(words):
        size = min(32, 32 * 116 / max(width(word, 32), 1))
        body.append(text(67, 206 - (len(words) - 1 - n) * 31, word, f"{size:.1f}", "#fff", "Bebas",
                         extra="text-anchor='middle'"))
    body.append("</g>")
    body.append(text(161, 248, f"\u2605 {r['stars']} \u00b7 {r['language'] or 'Code'}", 13, "#e5e5e5",
                     extra="text-anchor='middle'"))
    return svg(240, 280, "".join(body))

def updated(stamp):
    day = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(
        timezone(timedelta(hours=5, minutes=30))).date()
    age = (TODAY - day).days
    return "updated today" if age <= 0 else "updated yesterday" if age == 1 else f"updated {day:%d %b %Y}"

def row(files, prefix, title, subtitle, repos, art, ranked):
    files[f"assets/{prefix}-head.svg"] = header(title, subtitle)
    cards = []
    for i, r in enumerate(repos):
        caption = (f"\u2605 {r['stars']} \u00b7 {r['language'] or 'Code'}" if ranked
                   else f"S1:E{i + 1} \u00b7 {updated(r['pushed_at'])}")
        path = f"assets/{prefix}-{i + 1}.svg"
        files[path] = (top_card(i, r, art[i]) if ranked else
                       card(i, r, art[i], caption, r["description"] or "No description yet"))
        cards.append(f'<a href="{r["url"]}"><img align="top" src="{path}" width="25%" '
                     f'alt="{escape(r["name"])}: {escape(caption)}"></a>')
    # no whitespace between images, so the slices join into one panel
    return (f'<p><img align="top" src="assets/{prefix}-head.svg" width="100%" alt="{title}">'
            f'<br>{"".join(cards)}</p>')

def episode_row(i, r, total):
    last = i == total - 1
    c1, c2, _ = (RECENT_ART + TOP_ART)[i % 8]
    slot, cycle = 2.4, 2.4 * total
    share = 100 / total
    lines = textwrap.wrap(" ".join((r["description"] or "No description yet").split()), 92)
    if len(lines) > 2:
        lines = [lines[0], lines[1][:88].rstrip() + "..."]
    timing = f"{cycle:.1f}s linear {i * slot:.1f}s infinite"
    title = title_lines(r["name"], 32, 600)
    body = [
        panel(104, False, last),
        f"<style>@keyframes on{{0%,100%{{opacity:0}}3%,{share - 2:.1f}%{{opacity:1}}{share + 2:.1f}%{{opacity:0}}}}"
        f"@keyframes fill{{0%{{transform:scaleX(0)}}{share:.1f}%,100%{{transform:scaleX(1)}}}}</style>",
        f"<linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop stop-color='{c1}'/>"
        f"<stop offset='1' stop-color='{c2}'/></linearGradient>",
        f"<g style='opacity:0;animation:on {timing}'>"
        "<rect x='10' y='4' width='940' height='96' rx='12' fill='#fff' opacity='.07'/>"
        f"<rect x='10' y='4' width='4' height='96' rx='2' fill='{RED}'/></g>",
        "<rect x='26' y='12' width='140' height='80' rx='9' fill='url(#g)'/>",
        "<clipPath id='thumb'><rect x='26' y='12' width='140' height='80' rx='9'/></clipPath>"
        f"<g clip-path='url(#thumb)'>{preview(r['name'], 140, 80, 26, 12)}</g>",
        text(38, 82, f"E{i + 1}", 28, "#fff", "Bebas"),
        "<circle cx='96' cy='50' r='20' fill='#000' opacity='.45'/><path d='M90 40l17 10-17 10z' fill='#fff'/>",
        f"<circle cx='96' cy='50' r='24' fill='none' stroke='#fff' stroke-width='2' "
        f"style='opacity:0;animation:on {timing}'/>",
        text(188, 40, title[0], 32, CREAM, "Bebas"),
        "".join(text(188, 62 + 18 * n, line, 14, MUTED) for n, line in enumerate(lines)),
        text(930, 40, f"\u2605 {r['stars']}", 18, RED, weight=700, extra="text-anchor='end'"),
        f"<rect x='188' y='90' width='742' height='3' rx='1.5' fill='#fff' opacity='.1'/>"
        f"<g style='opacity:0;animation:on {timing}'><rect x='188' y='90' width='742' height='3' rx='1.5' "
        f"fill='{RED}' style='transform-box:fill-box;transform-origin:left;animation:fill {timing}'/></g>"]
    return svg(960, 104, "".join(body))

def episodes(files, repos):
    files["assets/episodes-head.svg"] = header("Episodes", "Pinned projects")
    rows = []
    for i, r in enumerate(repos):
        path = f"assets/episode-{i + 1}.svg"
        files[path] = episode_row(i, r, len(repos))
        alt = f"S1:E{i + 1} {r['name']}, {r['stars']} stars. {r['description'] or ''}".strip()
        rows.append(f'<br><a href="{r["url"]}"><img align="top" src="{path}" width="100%" alt="{escape(alt)}"></a>')
    return ('<p><img align="top" src="assets/episodes-head.svg" width="100%" alt="Episodes">'
            + "".join(rows) + "</p>")

def shares(d):
    total = sum(d["languages"].values()) or 1
    return [(k, 100 * v / total) for k, v in sorted(d["languages"].items(), key=lambda kv: -kv[1])]

def percent(p):
    return "<1%" if p < 1 else f"{p:.0f}%"

def frame(w, h, title, subtitle, body):
    return svg(w, h, f"<rect width='{w}' height='{h}' rx='18' fill='{PANEL}'/>"
               + text(22, 40, title, 24, "#fff", weight=700, extra="") 
               + text(938, 39, subtitle, 14, MUTED, extra="text-anchor='end'") + body)

def cast_reel(d):
    """A moving row of profile tiles, one per language, highlighted in turn."""
    cast = shares(d)[:8]
    if not cast:
        return frame(960, 230, "Cast", "", "")
    marks = {"Jupyter Notebook": "Jy", "Python": "Py", "HTML": "</>", "C": "C", "C++": "C++",
             "TypeScript": "TS", "JavaScript": "JS", "CSS": "{ }"}
    colors = ["#e50914", "#0071eb", "#b7800f", "#2e8b57", "#8e44ad", "#c44569", "#16858f", "#5f5f5f"]
    n, tile, step = len(cast), 96, 124
    span = n * step
    share = 100 / n
    body = [f"<style>@keyframes who{{0%,100%{{opacity:0}}3%,{share - 2:.1f}%{{opacity:1}}{share + 2:.1f}%{{opacity:0}}}}"
            f"@keyframes reel{{to{{transform:translateX(-{span}px)}}}}</style>"
            "<clipPath id='strip'><rect x='14' y='60' width='932' height='160'/></clipPath>"
            f"<g clip-path='url(#strip)'><g style='animation:reel {4 * n}s linear infinite'>"]
    for copy in range(math.ceil(960 / span) + 1):
        for i, (name, p) in enumerate(cast):
            x = 22 + copy * span + i * step
            label = "Jupyter" if name == "Jupyter Notebook" else name
            on = f"opacity:0;animation:who {2 * n}s linear {2 * i}s infinite"
            body.append(
                f"<g transform='translate({x} 68)'>"
                f"<rect width='{tile}' height='{tile}' rx='6' fill='{colors[i]}'/>"
                + text(48, 63, marks.get(name, name[:2]), 44, "#fff", "Bebas", extra="text-anchor='middle'")
                + f"<rect x='-3' y='-3' width='{tile + 6}' height='{tile + 6}' rx='8' fill='none' stroke='#fff' "
                  f"stroke-width='3' style='{on}'/>"
                + text(48, 122, label, 14, "#a3a3a3", extra="text-anchor='middle'")
                + f"<g style='{on}'>" + text(48, 122, label, 14, "#fff", extra="text-anchor='middle'") + "</g>"
                + text(48, 141, percent(p), 12, "#808080", extra="text-anchor='middle'")
                + "</g>")
    body.append("</g></g>")
    return frame(960, 230, "Cast", "", "".join(body))

def odometer(cx, y, value, key, color=CREAM):
    """Digits that roll from 0 up to their value, like a counter."""
    digits, cell, adv = str(value), 72, 27
    x = cx - adv * len(digits) / 2 + adv / 2
    out = [f"<clipPath id='{key}'><rect x='{cx - 90}' y='{y - 56}' width='180' height='66'/></clipPath>"
           f"<g clip-path='url(#{key})'>"]
    for i, ch in enumerate(digits):
        end = 10 + int(ch)
        strip = "".join(text(x + adv * i, y - (end - k) * cell, k % 10, 64, color, "Bebas",
                             extra="text-anchor='middle'") for k in range(end + 1))
        out.append(f"<style>@keyframes {key}{i}{{0%{{transform:translateY({end * cell}px)}}"
                   f"22%,100%{{transform:translateY(0)}}}}</style>"
                   f"<g style='animation:{key}{i} 12s cubic-bezier(.3,.6,.3,1) infinite'>{strip}</g>")
    return "".join(out) + "</g>"

def theatre(d):
    """A year as a cinema hall: one seat per day, lit by that day's contributions."""
    weeks = d.get("days") or [[0]]
    counts = [v for week in weeks for v in week]
    peak, n = max(counts), len(weeks)
    step = 916 / n
    scope = "Public and private" if d.get("private") else "Contributions"
    out = [text(22, 368, "Audience graph", 15, "#fff", weight=700),
           text(938, 368, f"{scope}, last 12 months", 13, MUTED, extra="text-anchor='end'"),
           "<style>@keyframes seat{0%{opacity:0}6%,100%{opacity:1}}"
           "@keyframes beam{0%{transform:translateX(0)}30%,100%{transform:translateX(1120px)}}</style>",
           # the screen
           "<linearGradient id='glow' x1='0' y1='0' x2='0' y2='1'><stop stop-color='#fff' stop-opacity='.22'/>"
           "<stop offset='1' stop-color='#fff' stop-opacity='0'/></linearGradient>"
           "<path d='M180 400Q480 374 780 400L850 470H110Z' fill='url(#glow)'/>"
           "<path d='M180 400Q480 374 780 400' fill='none' stroke='#fff' stroke-width='4' stroke-linecap='round'/>",
           text(480, 424, f"NOW SHOWING: ACTIVE ON {sum(1 for v in counts if v)} OF {len(counts)} DAYS", 24, "#fff",
                "Bebas", extra="text-anchor='middle' letter-spacing='2'")]
    shades = ["#7c0a10", "#b80d15", "#e50914", "#ffb4b8"]
    month = None
    start = TODAY - timedelta(weeks=n - 1, days=(TODAY.weekday() + 1) % 7)
    for i, week in enumerate(weeks):
        x = 22 + step * i
        curve = 34 * ((i - (n - 1) / 2) / max((n - 1) / 2, 1)) ** 2
        seats = []
        for day, v in enumerate(week):
            y = 484 + 17 * day - curve
            fill = shades[min(3, math.ceil(4 * v / peak) - 1)] if v else "#2e2e2e"
            seats.append(f"<path d='M{x + 2:.1f} {y + 12:.1f}v-7q0-5 {(step - 4) / 2:.1f}-5t{(step - 4) / 2:.1f} 5v7z' "
                         f"fill='{fill}'/>")
        out.append(f"<g style='animation:seat 12s linear {i * .04:.2f}s infinite backwards'>{''.join(seats)}</g>")
        first = start + timedelta(weeks=i)
        if first.month != month:
            if month is not None or (first + timedelta(weeks=2)).month == first.month:
                out.append(text(f"{x + 2:.1f}", 616, f"{first:%b}", 11, MUTED))
            month = first.month
    # a projector beam that crosses the hall
    out.append("<linearGradient id='ray'><stop stop-color='#fff' stop-opacity='0'/><stop offset='.5' stop-color='#fff' "
               "stop-opacity='.16'/><stop offset='1' stop-color='#fff' stop-opacity='0'/></linearGradient>"
               "<clipPath id='hall'><rect x='14' y='440' width='932' height='164'/></clipPath>"
               "<g clip-path='url(#hall)'><rect x='-160' y='440' width='140' height='164' fill='url(#ray)' "
               "style='animation:beam 8s ease-in-out infinite'/></g>")
    out.append(text(22, 642, "Each seat is one day. Brighter seats mean more contributions.", 12, MUTED))
    out.append(text(808, 642, "Less", 12, MUTED, extra="text-anchor='end'"))
    for k, shade in enumerate(["#2e2e2e"] + shades):
        out.append(f"<rect x='{818 + 16 * k}' y='632' width='12' height='12' rx='3' fill='{shade}'/>")
    out.append(text(938, 642, "More", 12, MUTED, extra="text-anchor='end'"))
    return "".join(out)

def ratings(d):
    contributions, current, longest = d["stats"]
    items = [(contributions, "Contributions", "#7a0b12"), (current, "Day streak", "#5a1a4a"),
             (longest, "Best streak, days", "#1b2f5e"), (d["stars"], "Stars", "#5e3a0c"),
             (d["count"], "Repositories", "#0f4a44")]
    body = ["<style>@keyframes tile{0%,100%{opacity:0}3%,18%{opacity:.9}22%{opacity:0}}</style>"]
    for i, (value, label, tint) in enumerate(items):
        x = 26 + 184 * i
        body.append(
            f"<linearGradient id='t{i}' x1='0' y1='0' x2='1' y2='1'><stop stop-color='{tint}'/>"
            "<stop offset='1' stop-color='#0b0b0b'/></linearGradient>"
            f"<rect x='{x}' y='62' width='172' height='116' rx='6' fill='url(#t{i})'/>"
            + odometer(x + 86, 133, value, f"n{i}")
            + text(x + 12, 164, label, 12, "#e5e5e5", weight=700)
            + f"<rect x='{x}' y='62' width='172' height='116' rx='6' fill='none' stroke='#fff' stroke-width='2' "
              f"style='opacity:0;animation:tile 10s linear {2 * i}s infinite'/>")

    # top languages as the chapters on a video player's timeline, one colour each
    top = shares(d)[:5]
    hues = ["#e50914", "#ff9f1c", "#2ec4b6", "#3a86ff", "#b15cff"]
    body.append(text(22, 222, "Top languages", 15, "#fff", weight=700)
                + "<rect x='22' y='240' width='916' height='14' rx='4' fill='#4d4d4d'/>")
    x, segments = 22.0, []
    for i, (name, p) in enumerate(top):
        w = 916 * p / 100
        segments.append(f"<rect x='{x:.1f}' y='240' width='{max(w - 3, 2):.1f}' height='14' rx='2' fill='{hues[i]}'/>")
        x += w
    lead = 916 * top[0][1] / 100 if top else 0
    body.append(f"<g class='bar'>{''.join(segments)}</g>"
                "<style>@keyframes head{0%{transform:translateX(0)}22%,100%{transform:translateX(" + f"{lead:.1f}" + "px)}}</style>"
                f"<g style='transform:translateX({lead:.1f}px);animation:head 12s ease-out infinite'>"
                "<circle cx='22' cy='247' r='10' fill='#fff'/></g>")
    for i, (name, p) in enumerate(top):
        lx = 22 + 186 * i
        body.append(f"<rect x='{lx}' y='269' width='12' height='12' rx='3' fill='{hues[i]}'/>"
                    + text(lx + 19, 280, f"{name}  {percent(p)}", 13, "#d5d5d5", extra="xml:space='preserve'"))
    # player controls
    body.append("<g fill='#fff'><rect x='24' y='300' width='6' height='22'/><rect x='36' y='300' width='6' height='22'/>"
                "<path d='M66 305h7l9-7v26l-9-7h-7z'/></g>"
                "<path d='M88 304q7 7 0 14M94 299q11 12 0 24' fill='none' stroke='#fff' stroke-width='2.5'/>"
                "<path d='M914 307v-9h9M938 307v-9h-9M914 315v9h9M938 315v9h-9' fill='none' stroke='#fff' stroke-width='2.5'/>"
                + text(480, 316, "Now playing: " + (d["recent"][0]["name"][:60] if d["recent"] else "nothing yet"), 13, "#fff",
                       extra="text-anchor='middle'"))
    body.append(theatre(d))
    return frame(960, 660, "Ratings", "Updated hourly", "".join(body))

# The count comes from hits.sh: an image stored in this repo cannot count its own views.
VIEWS = (f"https://hits.sh/github.com/{USER}/{USER}.svg"
         "?style=for-the-badge&amp;label=VIEWERS&amp;color=e50914&amp;labelColor=141414")

def viewers(files):
    files["assets/viewers-head.svg"] = svg(960, 64,
        f"<rect x='1' y='1' width='958' height='62' rx='18' fill='{PANEL}' stroke='#fff' stroke-opacity='.05'/>"
        + text(480, 44, "WHO'S WATCHING", 34, "#fff", "Bebas", extra="text-anchor='middle' letter-spacing='4'")
        + f"<rect x='440' y='52' width='80' height='3' rx='1.5' fill='{RED}'/>")
    return ('<p align="center"><img src="assets/viewers-head.svg" width="100%" alt="Who\'s watching">'
            f'<br><img src="{VIEWS}" height="36" alt="Profile viewers"></p>')

def build(d):
    files = {"assets/banner.svg": banner(d)}
    fresh = row(files, "recent", "Continue watching", "Most recently updated",
                d["recent"], RECENT_ART, False)
    best = row(files, "top", "Top on GitHub", "Ranked by stars", d["top"], TOP_ART, True)
    listing = episodes(files, d["pinned"])
    files["assets/cast.svg"] = cast_reel(d)
    watching = viewers(files)
    files["assets/ratings.svg"] = ratings(d)
    contributions, current, longest = d["stats"]
    cast_alt = "Cast: " + ", ".join(f"{k} {percent(p)}" for k, p in shares(d)[:8])
    ratings_alt = (f"Ratings: {contributions} contributions in the last year, current streak {current} days, "
                   f"longest streak {longest} days, {d['stars']} stars, {d['count']} repositories")
    alt = f"{NAME}, now streaming: {d['count']} repositories, {d['stars']} stars"
    files["README.md"] = f"""<p align="center">
<a href="https://github.com/{USER}?tab=repositories"><img src="assets/banner.svg" width="100%" alt="{alt}"></a>
</p>

{fresh}

{best}

{listing}

<p><img src="assets/cast.svg" width="100%" alt="{cast_alt}"></p>

<p><img src="assets/ratings.svg" width="100%" alt="{ratings_alt}"></p>

{watching}
"""
    os.makedirs("assets", exist_ok=True)
    for path, content in files.items():
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

if __name__ == "__main__":
    build(json.load(open("seed.json")) if "--seed" in sys.argv else live())
