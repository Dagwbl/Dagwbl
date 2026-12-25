"""Draw a year of GitHub contributions as perlite mortar: one grain per day.

Hotter, larger grains are busier days. Standard library only.
"""
import datetime as dt
import json
import math
import os
import random
import sys
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets"
W, H, ROWS, FIELD, PAD = 1200, 266, 7, 182, 7
THEMES = {
    # quiet grain, then the heat ramp from few to many contributions
    "light": {"ink": "#1f2328", "muted": "#59636e", "quiet": "#d5dde3", "pore": "#ffffff",
              "heat": ["#f7c873", "#f0913a", "#e4572e", "#b3261e", "#6d1023"]},
    "dark": {"ink": "#f0f6fc", "muted": "#9198a1", "quiet": "#26303b", "pore": "#0d1117",
             "heat": ["#7a2018", "#b8321f", "#e4572e", "#f59a3c", "#ffe08a"]},
}


def fetch(user, token):
    query = """query($u:String!){user(login:$u){contributionsCollection{
      contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": query, "variables": {"u": user}}).encode(),
        {"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors']}")
    cal = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return {d["date"]: d["contributionCount"] for w in cal["weeks"] for d in w["contributionDays"]}


def ramp(stops, t):
    x = max(0, min(1, t)) * (len(stops) - 1)
    i = min(int(x), len(stops) - 2)
    a, b = ([int(s[k:k + 2], 16) for k in (1, 3, 5)] for s in stops[i:i + 2])
    return "#" + "".join(f"{round(p + (q - p) * (x - i)):02x}" for p, q in zip(a, b))


def clip(poly, nx, ny, c):
    """Keep the part of poly where nx*x + ny*y <= c."""
    out = []
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        d1, d2 = nx * x1 + ny * y1 - c, nx * x2 + ny * y2 - c
        if d1 <= 0:
            out.append((x1, y1))
        if d1 * d2 < 0:
            s = d1 / (d1 - d2)
            out.append((x1 + (x2 - x1) * s, y1 + (y2 - y1) * s))
    return out


def pebble(poly):
    """Round a polygon by curving from edge midpoint to edge midpoint."""
    mids = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(poly, poly[1:] + poly[:1])]
    d = f"M{mids[-1][0]:.1f} {mids[-1][1]:.1f}"
    for (cx, cy), (mx, my) in zip(poly, mids):
        d += f"Q{cx:.1f} {cy:.1f} {mx:.1f} {my:.1f}"
    return d + "z"


def draw(days, t):
    dates = sorted(dt.date.fromisoformat(d) for d in days)
    start = dates[0] - dt.timedelta((dates[0].weekday() + 1) % 7)  # columns start on Sunday
    cols = (dates[-1] - start).days // 7 + 1
    px, py, top = (W - 2 * PAD) / cols, (FIELD - PAD) / ROWS, max(days.values())
    site = {}
    for c in range(-2, cols + 2):
        for r in range(-2, ROWS + 2):
            rng = random.Random(str(start + dt.timedelta(c * 7 + r)) + f"/{r}")
            site[c, r] = (PAD + (c + .5 + rng.uniform(-.27, .27)) * px,
                          PAD + (r + .5 + rng.uniform(-.27, .27)) * py)
    body = []
    for day in dates:
        c, r = divmod((day - start).days, 7)
        n = days[day.isoformat()]
        heat = math.log1p(n) / math.log1p(top) if top else 0
        x, y = site[c, r]
        poly = [(x - px, y - py), (x + px, y - py), (x + px, y + py), (x - px, y + py)]
        for i in range(-2, 3):
            for j in range(-2, 3):
                if i or j:
                    a, b = site[c + i, r + j]
                    dx, dy = a - x, b - y
                    dist = math.hypot(dx, dy)
                    dx, dy = dx / dist, dy / dist
                    poly = clip(poly, dx, dy, dx * x + dy * y + dist / 2 - .5)
        k = .62 if n == 0 else .84 + .24 * heat
        mx = sum(p[0] for p in poly) / len(poly)
        my = sum(p[1] for p in poly) / len(poly)
        poly = [(mx + (p[0] - mx) * k, my + (p[1] - my) * k) for p in poly]
        fill = ramp(t["heat"], heat) if n else t["quiet"]
        body.append(f'<path fill="{fill}" d="{pebble(poly)}"/>')
        if n:
            rng = random.Random(day.isoformat())
            for _ in range(rng.randint(1, 3)):
                body.append(f'<circle fill="{t["pore"]}" fill-opacity=".5" cx="{mx + rng.uniform(-4, 4):.1f}" '
                            f'cy="{my + rng.uniform(-4, 4):.1f}" r="{rng.uniform(.8, 1.7):.1f}"/>')
    for c in range(cols - 1):
        first = start + dt.timedelta(c * 7)
        if first.day <= 7 and (first.month - 1) % 2 == 0:
            body.append(f'<text x="{c * px + 2:.0f}" y="{FIELD + 26}" fill="{t["muted"]}">{first:%b}</text>')
    total = sum(days.values())
    y = H - 10
    body.append(f'<text x="0" y="{y}" fill="{t["ink"]}" font-weight="600">{total:,} contributions in the past year, one grain per day</text>')
    body.append(f'<text x="{W - 205}" y="{y}" fill="{t["muted"]}" text-anchor="end">quiet</text>')
    for i, f in enumerate([t["quiet"]] + t["heat"]):
        body.append(f'<circle fill="{f}" cx="{W - 182 + i * 23}" cy="{y - 7}" r="{6 + i * .7:.1f}"/>')
    body.append(f'<text x="{W}" y="{y}" fill="{t["muted"]}" text-anchor="end">busy</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" font-size="22" '
            'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">'
            f'<title>{total:,} GitHub contributions in the past year</title>{"".join(body)}</svg>\n')


if __name__ == "__main__":
    if len(sys.argv) > 1:  # local test: python draw.py days.json
        data = json.loads(Path(sys.argv[1]).read_text())
    else:
        data = fetch(os.environ["GITHUB_REPOSITORY_OWNER"], os.environ["GITHUB_TOKEN"])
    OUT.mkdir(exist_ok=True)
    for mode, theme in THEMES.items():
        (OUT / f"year-{mode}.svg").write_text(draw(data, theme), encoding="utf-8")
