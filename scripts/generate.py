"""Generate the profile's stat cards as SVG files in assets/.

Runs in GitHub Actions with the built-in GITHUB_TOKEN, so nothing depends on
third-party image services. Pass --mock to render from sample data locally.
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from html import escape
from pathlib import Path

USER = os.environ.get("PROFILE_USER", "ZiyanRQ")
# Repo name -> title shown on its card.
PROJECTS = {
    "Poverty-Trap-Graduation-Bangladesh": "Poverty-Trap Graduation: Bangladesh",
    "SSA---GDP-vs-Satellite-Activity": "SSA Divergence Monitor",
    "Portfolio-Dashboard": "Trust Portfolio Analytics",
    "MarketSync-Prediction-Market-Screener-and-Autonomous-Bot": "MarketSync",
}
OUT = Path(__file__).resolve().parent.parent / "assets"

BG, BORDER, TEXT, MUTED, ACCENT, ACCENT_DIM = (
    "#0d1117", "#30363d", "#e6edf3", "#8b949e", "#39d353", "#0e4429")
FONT = "font-family=\"'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif\""


def gql(query, variables=None):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}",
                 "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise RuntimeError(body["errors"])
    return body["data"]


def fetch():
    user = gql("""
    query($login: String!) {
      user(login: $login) {
        createdAt
        followers { totalCount }
        repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100) {
          totalCount
          nodes {
            name description stargazerCount forkCount
            primaryLanguage { name color }
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges { size node { name color } }
            }
          }
        }
        contributionsCollection {
          totalCommitContributions totalPullRequestContributions
          totalIssueContributions totalRepositoryContributions
        }
      }
    }""", {"login": USER})["user"]

    # Full contribution history, one year per request, for the streak card.
    days = {}
    start = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)
    cursor = start
    while cursor < now:
        end = min(cursor + dt.timedelta(days=365), now)
        cal = gql("""
        query($login: String!, $from: DateTime!, $to: DateTime!) {
          user(login: $login) {
            contributionsCollection(from: $from, to: $to) {
              contributionCalendar { weeks { contributionDays { date contributionCount } } }
            }
          }
        }""", {"login": USER, "from": cursor.isoformat(), "to": end.isoformat()})
        for w in cal["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
        cursor = end
    user["days"] = dict(sorted(days.items()))
    return user


def mock():
    import random
    random.seed(4)
    today = dt.date.today()
    days = {}
    for i in range(400):
        d = today - dt.timedelta(days=399 - i)
        days[d.isoformat()] = random.choice([0, 0, 1, 2, 3, 5, 8]) if i < 380 else random.randint(1, 9)
    repos = [
        {"name": "Poverty-Trap-Graduation-Bangladesh", "description": "Replication of Balboni et al. (2022) in R.", "stargazerCount": 3, "forkCount": 1,
         "primaryLanguage": {"name": "R", "color": "#198CE7"},
         "languages": {"edges": [{"size": 90000, "node": {"name": "R", "color": "#198CE7"}}, {"size": 30000, "node": {"name": "HTML", "color": "#e34c26"}}]}},
        {"name": "SSA---GDP-vs-Satellite-Activity", "description": "Where official GDP growth and satellite night-lights disagree.", "stargazerCount": 2, "forkCount": 0,
         "primaryLanguage": {"name": "Python", "color": "#3572A5"},
         "languages": {"edges": [{"size": 120000, "node": {"name": "Python", "color": "#3572A5"}}]}},
        {"name": "Portfolio-Dashboard", "description": "Trustee decision-support dashboard.", "stargazerCount": 1, "forkCount": 0,
         "primaryLanguage": {"name": "TypeScript", "color": "#3178c6"},
         "languages": {"edges": [{"size": 150000, "node": {"name": "TypeScript", "color": "#3178c6"}}, {"size": 8000, "node": {"name": "CSS", "color": "#663399"}}]}},
        {"name": "MarketSync-Prediction-Market-Screener-and-Autonomous-Bot", "description": "Cross-exchange betting arbitrage scanner and analysis terminal.", "stargazerCount": 0, "forkCount": 0,
         "primaryLanguage": {"name": "Python", "color": "#3572A5"},
         "languages": {"edges": [{"size": 200000, "node": {"name": "Python", "color": "#3572A5"}}, {"size": 20000, "node": {"name": "JavaScript", "color": "#f1e05a"}}]}},
    ]
    return {"createdAt": "2025-01-01T00:00:00Z", "followers": {"totalCount": 4},
            "repositories": {"totalCount": len(repos), "nodes": repos},
            "contributionsCollection": {"totalCommitContributions": 412, "totalPullRequestContributions": 18,
                                        "totalIssueContributions": 5, "totalRepositoryContributions": 5},
            "days": days}


def card(w, h, body, title=None):
    t = (f'<text x="24" y="36" fill="{ACCENT}" font-size="16" font-weight="600">{escape(title)}</text>'
         if title else "")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" {FONT}>'
            f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="10" fill="{BG}" stroke="{BORDER}"/>'
            f'{t}{body}</svg>')


def fmt(n):
    return f"{n/1000:.1f}k" if n >= 1000 else str(n)


def stats_card(u):
    c = u["contributionsCollection"]
    stars = sum(r["stargazerCount"] for r in u["repositories"]["nodes"])
    rows = [
        ("Commits (last year)", c["totalCommitContributions"]),
        ("Pull requests", c["totalPullRequestContributions"]),
        ("Issues", c["totalIssueContributions"]),
        ("Public repos", u["repositories"]["totalCount"]),
        ("Total stars", stars),
    ]
    body = ""
    for i, (k, v) in enumerate(rows):
        y = 70 + i * 26
        body += (f'<circle cx="30" cy="{y-5}" r="4" fill="{ACCENT}"/>'
                 f'<text x="44" y="{y}" fill="{MUTED}" font-size="14">{k}</text>'
                 f'<text x="300" y="{y}" fill="{TEXT}" font-size="14" font-weight="600" text-anchor="end">{fmt(v)}</text>')
    return card(330, 200, body, "GitHub stats")


def langs_card(u):
    totals, colors = {}, {}
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            totals[n] = totals.get(n, 0) + e["size"]
            colors[n] = e["node"]["color"] or MUTED
    top = sorted(totals.items(), key=lambda x: -x[1])[:6]
    total = sum(v for _, v in top) or 1
    x, bar = 24, ""
    for n, v in top:
        w = 282 * v / total
        bar += f'<rect x="{x:.1f}" y="54" width="{max(w,0):.1f}" height="8" fill="{colors[n]}"/>'
        x += w
    bar = (f'<clipPath id="c"><rect x="24" y="54" width="282" height="8" rx="4"/></clipPath>'
           f'<g clip-path="url(#c)">{bar}</g>')
    legend = ""
    for i, (n, v) in enumerate(top):
        cx = 24 + (i % 2) * 150
        cy = 92 + (i // 2) * 26
        legend += (f'<circle cx="{cx+5}" cy="{cy-4}" r="5" fill="{colors[n]}"/>'
                   f'<text x="{cx+16}" y="{cy}" fill="{TEXT}" font-size="13">{escape(n)}</text>'
                   f'<text x="{cx+140}" y="{cy}" fill="{MUTED}" font-size="12" text-anchor="end">{100*v/total:.1f}%</text>')
    return card(330, 200, bar + legend, "Top languages")


def streaks(days):
    items = list(days.items())
    total = sum(v for _, v in items)
    longest = run = 0
    l_start = l_end = r_start = None
    for d, v in items:
        if v > 0:
            if run == 0:
                r_start = d
            run += 1
            if run > longest:
                longest, l_start, l_end = run, r_start, d
        else:
            run = 0
    # Current streak: today may still be empty without breaking the streak.
    cur, c_end = 0, None
    idx = len(items) - 1
    if idx >= 0 and items[idx][1] == 0:
        idx -= 1
    c_start = None
    while idx >= 0 and items[idx][1] > 0:
        cur += 1
        c_start = items[idx][0]
        c_end = c_end or items[idx][0]
        idx -= 1
    first = items[0][0] if items else ""
    return total, first, cur, c_start, c_end, longest, l_start, l_end


def nice(d):
    return dt.date.fromisoformat(d).strftime("%b {}, %Y").format(dt.date.fromisoformat(d).day) if d else "No streak yet"


def streak_card(u):
    total, first, cur, cs, ce, longest, ls, le = streaks(u["days"])
    w = 690
    col = w / 3

    def block(i, num, label, sub, big=False):
        cx = col * i + col / 2
        color = ACCENT if big else TEXT
        return (f'<text x="{cx}" y="{92 if big else 86}" fill="{color}" font-size="{30 if big else 26}" font-weight="700" text-anchor="middle">{fmt(num)}</text>'
                f'<text x="{cx}" y="{140}" fill="{ACCENT if big else TEXT}" font-size="14" font-weight="600" text-anchor="middle">{label}</text>'
                f'<text x="{cx}" y="{162}" fill="{MUTED}" font-size="12" text-anchor="middle">{sub}</text>')

    ring = (f'<circle cx="{col*1.5}" cy="82" r="40" fill="none" stroke="{ACCENT}" stroke-width="5"/>')
    seps = "".join(f'<line x1="{col*i}" y1="28" x2="{col*i}" y2="168" stroke="{BORDER}"/>' for i in (1, 2))
    cur_sub = f"{nice(cs)} – {nice(ce)}" if cur else "Start one today"
    long_sub = f"{nice(ls)} – {nice(le)}" if longest else "No streak yet"
    body = (seps + ring
            + block(0, total, "Total contributions", f"{nice(first)} – present")
            + block(1, cur, "Current streak", cur_sub, big=True)
            + block(2, longest, "Longest streak", long_sub))
    return card(w, 195, body)


def activity_card(u):
    items = list(u["days"].items())[-31:]
    w, h = 900, 300
    left, right, top, bottom = 50, 20, 56, 50
    pw, ph = w - left - right, h - top - bottom
    peak = max([v for _, v in items] + [1])
    step = pw / max(len(items) - 1, 1)
    pts = [(left + i * step, top + ph - ph * v / peak) for i, (_, v) in enumerate(items)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"{left},{top+ph} {line} {left+pw},{top+ph}"
    grid = ""
    for k in range(5):
        y = top + ph * k / 4
        grid += (f'<line x1="{left}" y1="{y:.1f}" x2="{left+pw}" y2="{y:.1f}" stroke="{BORDER}" stroke-dasharray="3 4"/>'
                 f'<text x="{left-10}" y="{y+4:.1f}" fill="{MUTED}" font-size="11" text-anchor="end">{round(peak*(4-k)/4)}</text>')
    labels = ""
    for i, (d, _) in enumerate(items):
        if i % 5 == 0 or i == len(items) - 1:
            labels += (f'<text x="{left+i*step:.1f}" y="{top+ph+22}" fill="{MUTED}" font-size="11" text-anchor="middle">'
                       f'{dt.date.fromisoformat(d).strftime("%b ") + str(dt.date.fromisoformat(d).day)}</text>')
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{TEXT}"/>' for x, y in pts)
    body = (f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{ACCENT}" stop-opacity="0.35"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/>'
            f'</linearGradient></defs>{grid}<polygon points="{area}" fill="url(#g)"/>'
            f'<polyline points="{line}" fill="none" stroke="{ACCENT}" stroke-width="2.5" stroke-linejoin="round"/>{dots}{labels}')
    return card(w, h, body, "Contributions, last 31 days")


def project_card(r):
    lang = r.get("primaryLanguage") or {"name": "", "color": MUTED}
    star = ('<path transform="translate(150,46) scale(0.9)" fill="{c}" d="M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z"/>').format(c=MUTED)
    fork = ('<path transform="translate(225,46) scale(0.9)" fill="{c}" d="M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878a2.25 2.25 0 1 1 1.5 0v.878a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128a2.251 2.251 0 1 1-1.5 0V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25v-.878a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.75.75a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z"/>').format(c=MUTED)
    body = (f'<circle cx="26" cy="54" r="6" fill="{lang["color"] or MUTED}"/>'
            f'<text x="38" y="59" fill="{TEXT}" font-size="13">{escape(lang["name"])}</text>'
            f'{star}<text x="170" y="59" fill="{TEXT}" font-size="13">{fmt(r["stargazerCount"])}</text>'
            f'{fork}<text x="243" y="59" fill="{TEXT}" font-size="13">{fmt(r["forkCount"])}</text>')
    title = f'<text x="20" y="30" fill="{ACCENT}" font-size="15" font-weight="600">{escape(PROJECTS.get(r["name"], r["name"]))}</text>'
    return card(420, 76, title + body)


LIBRARIES = ["fixest", "modelsummary", "ggplot2", "renv", "pandas", "linearmodels",
             "GeoPandas", "rasterio", "Recharts", "PySide6", "Pyodide"]


def libs_card():
    x, y, pills, widest = 0, 0, "", 0
    for name in LIBRARIES:
        w = 18 + 7.4 * len(name)
        if x + w > 720:
            x, y = 0, y + 34
        pills += (f'<rect x="{x+0.5:.1f}" y="{y+0.5}" width="{w:.1f}" height="26" rx="13" fill="{ACCENT_DIM}" stroke="#196c2e"/>'
                  f'<text x="{x+w/2:.1f}" y="{y+18}" fill="{TEXT}" font-size="12.5" text-anchor="middle">{name}</text>')
        x += w + 8
        widest = max(widest, x - 8)
    width, height = widest, y + 28
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height}" '
            f'viewBox="0 0 {width:.0f} {height}" {FONT}>{pills}</svg>')


def main():
    u = mock() if "--mock" in sys.argv else fetch()
    OUT.mkdir(exist_ok=True)
    (OUT / "libraries.svg").write_text(libs_card())
    (OUT / "stats.svg").write_text(stats_card(u))
    (OUT / "top-langs.svg").write_text(langs_card(u))
    (OUT / "streak.svg").write_text(streak_card(u))
    (OUT / "activity.svg").write_text(activity_card(u))
    by_name = {r["name"]: r for r in u["repositories"]["nodes"]}
    for name in PROJECTS:
        if name in by_name:
            (OUT / f"repo-{name}.svg").write_text(project_card(by_name[name]))
    print("wrote", sorted(p.name for p in OUT.glob("*.svg")))


if __name__ == "__main__":
    main()
