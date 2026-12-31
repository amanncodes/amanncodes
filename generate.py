"""Builds README.md and assets/*.svg from live GitHub data. Standard library only.
`python generate.py` runs live (needs GITHUB_TOKEN); `--seed` uses seed.json."""
import base64, hashlib, json, math, os, sys, textwrap, urllib.request
from datetime import date, datetime, timedelta, timezone
from html import escape

USER = "amanncodes"
NAME = "AMANN"
TOKEN = os.getenv("GITHUB_TOKEN", "")
TODAY = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()  # IST

ORANGE, CREAM, MUTED, PANEL = "#ff8a3d", "#f7f1e3", "#9a9ea6", "#111418"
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
@keyframes blink{0%,94%,98%,100%{opacity:0}95%,97%{opacity:1}}
@keyframes shine{0%{transform:translateX(0)}14%,100%{transform:translateX(420px)}}
@keyframes pulse{50%{opacity:.45}}
@keyframes draw{0%{stroke-dashoffset:1}22%,100%{stroke-dashoffset:0}}
@keyframes grow{0%{transform:scaleX(0)}22%,100%{transform:scaleX(1)}}
@keyframes fade{0%,8%{opacity:0}26%,100%{opacity:1}}
.in{animation:slide .9s ease-out both}
.lid{opacity:0;animation:blink 5s infinite}
.bar{transform-box:fill-box;transform-origin:left;animation:grow 12s ease-out infinite}
.line{stroke-dasharray:1;animation:draw 12s ease-in-out infinite}
.area{animation:fade 12s ease-out infinite}
</style>"""
# eyelid positions only fit this exact display picture
BLINK_AVATAR = "2c0e71ae4edba022cedbd1a457ad0a4f12971e2b"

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
             'name url description stargazerCount}}}'
             'contributionsCollection{contributionCalendar{'
             'totalContributions weeks{contributionDays{date contributionCount}}}}}}' % USER)
    user = get("https://api.github.com/graphql", json.dumps({"query": query}).encode())["data"]["user"]
    cal = user["contributionsCollection"]["contributionCalendar"]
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
               "stars": p["stargazerCount"]} for p in user["pinnedItems"]["nodes"] if p]
    # same numbers as the Repositories and Stars tabs on the profile
    return {"count": user["repositories"]["totalCount"],
            "stars": user["starredRepositories"]["totalCount"],
            "since": int(user["createdAt"][:4]), "languages": langs,
            "recent": [slim(r) for r in recent], "top": [slim(r) for r in top],
            "pinned": pinned or [slim(r) for r in top],
            "stats": [cal["totalContributions"], current, longest],
            "weeks": [sum(x["contributionCount"] for x in w["contributionDays"]) for w in cal["weeks"]],
            "avatar": f"data:{mime};base64,{base64.b64encode(img).decode()}"}

# ---------------------------------------------------------------- drawing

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
        "<mask id='soft'><rect x='430' y='30' width='530' height='530' fill='url(#in)'/></mask></defs>",
        "<g clip-path='url(#card)'><rect width='960' height='520' fill='#d6dde6'/>"]
    if d.get("avatar"):
        body.append(f"<image href='{d['avatar']}' x='430' y='30' width='530' height='530' "
                    "mask='url(#soft)' preserveAspectRatio='xMidYMid slice'/>")
    if d.get("avatar") and hashlib.sha1(
            base64.b64decode(d["avatar"].split(",", 1)[1])).hexdigest() == BLINK_AVATAR:
        body.append(
            "<svg x='430' y='30' width='530' height='530' viewBox='0 0 460 460'><g class='lid'>"
            "<path fill='#201f24' d='M153 193Q184 190 215 193Q204 216 186 216Q167 214 153 193Z'/>"
            "<path fill='#201f24' d='M259 193Q289 190 320 192Q308 215 290 215Q270 214 259 193Z'/>"
            "<path fill='none' stroke='#08070a' stroke-width='2.5' stroke-linecap='round' "
            "d='M156 198Q185 213 212 197M262 197Q290 212 317 196'/></g></svg>")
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
        f"<path d='M50 122l13 8-13 8z' fill='{ORANGE}'/>",
        text(72, 136, "NOW STREAMING", 15, ORANGE, weight=700, extra="letter-spacing='5'"),
        "</g><g class='in' style='animation-delay:.2s'>",
        text(44, 310, NAME, 196, CREAM, "Bebas"),
        f"<clipPath id='name'>{text(44, 310, NAME, 196, CREAM, 'Bebas')}</clipPath>"
        "<linearGradient id='beam'><stop stop-color='#fff' stop-opacity='0'/>"
        f"<stop offset='.5' stop-color='{ORANGE}' stop-opacity='.9'/>"
        "<stop offset='1' stop-color='#fff' stop-opacity='0'/></linearGradient>"
        "<g clip-path='url(#name)'><rect x='-260' y='140' width='200' height='190' fill='url(#beam)' "
        "style='animation:sweep 6s ease-in-out infinite'/></g>"
        "</g><g class='in' style='animation-delay:.45s'>",
        f"<rect x='50' y='338' width='98' height='28' rx='5' fill='none' stroke='{ORANGE}' stroke-width='1.5'/>",
        text(99, 357, f"Season {season}", 15, ORANGE, weight=700, extra="text-anchor='middle'"),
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
        "</g></g><rect x='.5' y='.5' width='959' height='519' rx='18' fill='none' stroke='#3a3c42'/>"]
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

def card(i, r, art, caption, note, rank=None):
    left = 20 + 234 * i - 240 * i  # card position inside its 240-wide slice
    c1, c2, kind = art
    body = [panel(236, False, True, -240 * i),
            f"<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop stop-color='{c1}'/>"
            f"<stop offset='1' stop-color='{c2}'/></linearGradient>"
            "<linearGradient id='s' x1='0' y1='0' x2='0' y2='1'><stop offset='.4' stop-opacity='0'/>"
            "<stop offset='1' stop-opacity='.7'/></linearGradient>"
            "<clipPath id='c'><rect width='218' height='150' rx='10'/></clipPath></defs>",
            f"<g transform='translate({left} 0)'><g clip-path='url(#c)'>"
            f"<rect width='218' height='150' fill='url(#g)'/>{decoration(kind)}"
            "<rect width='218' height='150' fill='url(#s)'/>"
            "<path d='M-90 0h38l-50 150h-38z' fill='#fff' opacity='.16' "
            f"style='animation:shine 8s ease-in-out {i * 0.5}s infinite'/></g>"]
    if rank:
        body.append(text(208, 50, f"{rank:02d}", 56, "none", "Bebas",
                         extra="text-anchor='end' stroke='#fff' stroke-width='1.6'"))
    lines = title_lines(r["name"], 34, 190)
    for n, line in enumerate(lines):
        body.append(text(12, 138 - (len(lines) - 1 - n) * 33, line, 34, "#fff", "Bebas"))
    if not rank:
        body.append(f"<rect y='158' width='218' height='4' rx='2' fill='{ORANGE}'/>")
    body.append(text(2, 184, caption, 13, "#d5d7db"))
    body.append(text(2, 204, note if len(note) <= 32 else note[:30].rstrip() + "...", 12, MUTED))
    body.append("</g>")
    return svg(240, 236, "".join(body))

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
        files[path] = card(i, r, art[i], caption, r["description"] or "No description yet",
                           i + 1 if ranked else None)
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
        f"<rect x='10' y='4' width='4' height='96' rx='2' fill='{ORANGE}'/></g>",
        "<rect x='26' y='12' width='140' height='80' rx='9' fill='url(#g)'/>",
        text(38, 82, f"E{i + 1}", 28, "#fff", "Bebas"),
        "<circle cx='96' cy='50' r='20' fill='#000' opacity='.45'/><path d='M90 40l17 10-17 10z' fill='#fff'/>",
        f"<circle cx='96' cy='50' r='24' fill='none' stroke='#fff' stroke-width='2' "
        f"style='opacity:0;animation:on {timing}'/>",
        text(188, 40, title[0], 32, CREAM, "Bebas"),
        "".join(text(188, 62 + 18 * n, line, 14, MUTED) for n, line in enumerate(lines)),
        text(930, 40, f"\u2605 {r['stars']}", 18, ORANGE, weight=700, extra="text-anchor='end'"),
        f"<rect x='188' y='90' width='742' height='3' rx='1.5' fill='#fff' opacity='.1'/>"
        f"<g style='opacity:0;animation:on {timing}'><rect x='188' y='90' width='742' height='3' rx='1.5' "
        f"fill='{ORANGE}' style='transform-box:fill-box;transform-origin:left;animation:fill {timing}'/></g>"]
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
    cast = shares(d)[:8]
    if not cast:
        return frame(960, 260, "Cast", "No languages yet", "")
    marks = {"Jupyter Notebook": "Jy", "Python": "Py", "HTML": "</>", "C": "C", "C++": "C++",
             "TypeScript": "TS", "JavaScript": "JS", "CSS": "{ }"}
    step, n = 156, len(cast)
    span = step * n
    cards = []
    for copy in range(math.ceil(960 / span) + 1):
        for i, (name, p) in enumerate(cast):
            role = "Lead" if i == 0 else "Supporting" if p >= 2.5 else "Cameo"
            c1, c2, _ = (TOP_ART + RECENT_ART)[i % 8]
            size = min(24, 24 * 124 / max(width(name.upper(), 24), 1))
            x = copy * span + i * step
            cards.append(
                f"<g transform='translate({x} 60)'><rect width='142' height='180' rx='12' fill='#1b1f25'/>"
                f"<linearGradient id='c{copy}-{i}' x1='0' y1='0' x2='1' y2='1'><stop stop-color='{c1}'/>"
                f"<stop offset='1' stop-color='{c2}'/></linearGradient>"
                f"<circle cx='71' cy='60' r='44' fill='url(#c{copy}-{i})'/>"
                + text(71, 72, marks.get(name, name[:2]), 36, "#fff", "Bebas", extra="text-anchor='middle'")
                + text(71, 132, name.upper(), f"{size:.1f}", CREAM, "Bebas", extra="text-anchor='middle'")
                + text(71, 153, role, 12, ORANGE, weight=700, extra="text-anchor='middle'")
                + text(71, 170, f"{percent(p)} of code", 11, MUTED, extra="text-anchor='middle'")
                + f"<rect x='1' y='1' width='140' height='178' rx='11' fill='none' stroke='{ORANGE}' "
                  f"stroke-width='2' style='opacity:0;animation:spot {2 * n}s linear {2 * i}s infinite'/></g>")
    share = 100 / n
    style = (f"<style>@keyframes reel{{to{{transform:translateX(-{span}px)}}}}"
             f"@keyframes spot{{0%,100%{{opacity:0}}3%,{share - 2:.1f}%{{opacity:1}}{share + 2:.1f}%{{opacity:0}}}}</style>")
    return frame(960, 260, "Cast", "Languages by share of code",
                 style + "<clipPath id='reel'><rect x='14' y='56' width='932' height='190'/></clipPath>"
                 f"<g clip-path='url(#reel)'><g style='animation:reel {5 * n}s linear infinite'>"
                 + "".join(cards) + "</g></g>")

def odometer(cx, y, value, key):
    """Digits that roll from 0 up to their value, like a counter."""
    digits, cell, adv = str(value), 72, 27
    x = cx - adv * len(digits) / 2 + adv / 2
    out = [f"<clipPath id='{key}'><rect x='{cx - 90}' y='{y - 56}' width='180' height='66'/></clipPath>"
           f"<g clip-path='url(#{key})'>"]
    for i, ch in enumerate(digits):
        end = 10 + int(ch)
        strip = "".join(text(x + adv * i, y - (end - k) * cell, k % 10, 64, CREAM, "Bebas",
                             extra="text-anchor='middle'") for k in range(end + 1))
        out.append(f"<style>@keyframes {key}{i}{{0%{{transform:translateY({end * cell}px)}}"
                   f"22%,100%{{transform:translateY(0)}}}}</style>"
                   f"<g style='animation:{key}{i} 12s cubic-bezier(.3,.6,.3,1) infinite'>{strip}</g>")
    return "".join(out) + "</g>"

def ratings(d):
    contributions, current, longest = d["stats"]
    items = [(contributions, "Contributions (last year)"), (current, "Current streak (days)"),
             (longest, "Longest streak (days)"), (d["stars"], "Stars"), (d["count"], "Repositories")]
    body = []
    for i, (value, label) in enumerate(items):
        cx = 96 + 192 * i
        if i in (1, 2):
            part = 1 if i == 2 else current / longest if longest else 0
            body.append(f"<circle cx='{cx}' cy='116' r='52' fill='none' stroke='#fff' stroke-opacity='.1' stroke-width='6'/>")
            if part:
                body.append(f"<style>@keyframes arc{i}{{0%{{stroke-dashoffset:{part:.3f}}}22%,100%{{stroke-dashoffset:0}}}}</style>"
                            f"<g transform='rotate(-90 {cx} 116)'><circle cx='{cx}' cy='116' r='52' fill='none' "
                            f"stroke='{ORANGE}' stroke-width='6' pathLength='1' style='stroke-dasharray:{part:.3f} 2;"
                            f"animation:arc{i} 12s ease-in-out infinite'/></g>")
        body.append(odometer(cx, 139, value, f"n{i}"))
        body.append(text(cx, 196, label, 13, MUTED, extra="text-anchor='middle'"))
    body.append(text(22, 244, "Top languages", 15, "#fff", weight=700))
    top = shares(d)[:5]
    for i, (name, p) in enumerate(top):
        y = 268 + 28 * i
        body.append(text(22, y + 9, name, 13, "#d5d7db")
                    + f"<rect x='170' y='{y}' width='700' height='10' rx='5' fill='#fff' opacity='.08'/>"
                    f"<rect class='bar' x='170' y='{y}' width='{max(7 * p, 4):.0f}' height='10' rx='5' fill='{ORANGE}'/>"
                    + text(938, y + 9, percent(p), 13, MUTED, extra="text-anchor='end'"))
    weeks = d.get("weeks") or [0, 0]
    peak = max(weeks) or 1
    pts = [(22 + 916 * i / max(len(weeks) - 1, 1), 530 - 90 * v / peak) for i, v in enumerate(weeks)]
    line = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    body.append(text(22, 428, "Audience graph", 15, "#fff", weight=700)
                + text(938, 428, "Weekly contributions, last 12 months", 13, MUTED, extra="text-anchor='end'")
                + f"<path class='area' d='{line}L938 530L22 530Z' fill='{ORANGE}' fill-opacity='.18'/>"
                f"<path class='line' d='{line}' pathLength='1' fill='none' stroke='{ORANGE}' "
                "stroke-width='2.5' stroke-linejoin='round'/>")
    return frame(960, 552, "Ratings", "Live from GitHub", "".join(body))

def build(d):
    files = {"assets/banner.svg": banner(d)}
    fresh = row(files, "recent", "Continue building", "Most recently updated",
                d["recent"], RECENT_ART, False)
    best = row(files, "top", "Top on GitHub", "Ranked by stars", d["top"], TOP_ART, True)
    listing = episodes(files, d["pinned"])
    files["assets/cast.svg"] = cast_reel(d)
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
"""
    os.makedirs("assets", exist_ok=True)
    for path, content in files.items():
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

if __name__ == "__main__":
    build(json.load(open("seed.json")) if "--seed" in sys.argv else live())
