"""Builds assets/stats.svg: GitHub stats + contribution streak, drawn in the profile's blueprint style.

Run by .github/workflows/stats.yml. Needs GH_TOKEN (the workflow's GITHUB_TOKEN works; a personal
token in the STATS_TOKEN secret also counts private contributions) and GH_USER.
"""
import datetime as dt
import json, math, os, sys, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from plot import Plotter, text_path, width  # noqa: E402

C = dict(sheet="#0F2D52", minor="#163A67", major="#1D4879", ink="#E3EEF9",
         soft="#A9C4E2", dim="#6F93BD", amb="#F5B841")


# ───────────────────────── data
def gql(query, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {os.environ['GH_TOKEN']}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors"):
        raise SystemExit(f"GitHub API error: {out['errors']}")
    return out["data"]


Q_USER = """query($login:String!){user(login:$login){createdAt
 repositories(ownerAffiliations:OWNER,isFork:false,first:100,orderBy:{field:STARGAZERS,direction:DESC}){totalCount nodes{stargazerCount}}
 pullRequests{totalCount}
 repositoriesContributedTo(contributionTypes:[COMMIT,PULL_REQUEST,ISSUE,REPOSITORY]){totalCount}
 contributionsCollection{totalCommitContributions restrictedContributionsCount}}}"""

Q_YEAR = """query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){
 contributionsCollection(from:$from,to:$to){contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""


def fetch(login):
    u = gql(Q_USER, {"login": login})["user"]
    start = int(u["createdAt"][:4])
    today = dt.date.today()
    days = {}
    for y in range(start, today.year + 1):
        f = f"{y}-01-01T00:00:00Z"
        t = f"{y}-12-31T23:59:59Z"
        cal = gql(Q_YEAR, {"login": login, "from": f, "to": t})["user"]["contributionsCollection"]["contributionCalendar"]
        for w in cal["weeks"]:
            for d in w["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
    return dict(
        stars=sum(n["stargazerCount"] for n in u["repositories"]["nodes"]),
        repos=u["repositories"]["totalCount"],
        prs=u["pullRequests"]["totalCount"],
        contributed=u["repositoriesContributedTo"]["totalCount"],
        commits_year=u["contributionsCollection"]["totalCommitContributions"]
        + u["contributionsCollection"]["restrictedContributionsCount"],
        days=days,
        today=today.isoformat(),
    )


def streaks(days, today):
    today = dt.date.fromisoformat(today)
    ds = sorted(d for d in days if dt.date.fromisoformat(d) <= today)
    longest = run = 0
    prev = None
    for d in ds:
        if days[d] > 0:
            cur = dt.date.fromisoformat(d)
            run = run + 1 if prev and (cur - prev).days == 1 else 1
            prev = cur
            longest = max(longest, run)
        else:
            prev = None
    cur = 0
    day = today
    if days.get(day.isoformat(), 0) == 0:  # today not over yet
        day -= dt.timedelta(days=1)
    while days.get(day.isoformat(), 0) > 0:
        cur += 1
        day -= dt.timedelta(days=1)
    total = sum(v for k, v in days.items() if dt.date.fromisoformat(k) <= today)
    return cur, longest, total


def weekly(days, today, n=52):
    today = dt.date.fromisoformat(today)
    out = []
    for i in range(n - 1, -1, -1):
        end = today - dt.timedelta(days=7 * i)
        out.append((end, sum(days.get((end - dt.timedelta(days=k)).isoformat(), 0) for k in range(7))))
    return out


# ───────────────────────── drawing
def fmt(n):
    return f"{n:,}"


def render(s):
    W, H = 960, 330
    cur, longest, total = streaks(s["days"], s["today"])
    wk = weekly(s["days"], s["today"])

    P = Plotter(10, speed=1600, penup=0.012, start=0.3)
    P.mindur = 0.012
    # streak number
    num = str(cur)
    P.text(num, 50, 130, 128, "amb big", anchor="middle")
    P.pause(0.1)
    # chart line
    cx0, cx1, cy0, cy1 = 300, 905, 64, 196
    mx = max(1, max(v for _, v in wk))
    pts = [(cx0 + (cx1 - cx0) * i / (len(wk) - 1), cy1 - (cy1 - cy0) * v / mx) for i, (_, v) in enumerate(wk)]
    P.speed = 700
    P.add_poly(pts, "amb line")
    css, els = P.render(hold=8, erase_len=0.7)
    T = P.period

    parts = [f'<rect width="{W}" height="{H}" rx="10" fill="{C["sheet"]}"/>',
             f'''<defs><pattern id="g" width="16" height="16" patternUnits="userSpaceOnUse"><path d="M16 0H0V16" stroke="{C['minor']}" fill="none"/></pattern>
<pattern id="G" width="80" height="80" patternUnits="userSpaceOnUse"><rect width="80" height="80" fill="url(#g)"/><path d="M80 0H0V80" stroke="{C['major']}" fill="none"/></pattern></defs>
<rect x="14" y="14" width="{W-28}" height="{H-28}" fill="url(#G)"/>
<rect class="o dim" x="12" y="12" width="{W-24}" height="{H-24}" rx="4"/>''']
    g = ['<g class="dim" stroke-width="1">']
    for x, y in ((26, 26), (W - 26, 26), (26, H - 26), (W - 26, H - 26)):
        g.append(f'<line x1="{x-5}" y1="{y}" x2="{x+5}" y2="{y}"/><line x1="{x}" y1="{y-5}" x2="{x}" y2="{y+5}"/>')
    g.append("</g>")
    parts += g

    # streak block
    t = []
    t.append(text_path("current streak", 10, 130, 60, "middle", cls="soft")[0])
    t.append(text_path("days" if cur != 1 else "day", 12, 130, 150, "middle", cls="soft")[0])
    t.append(text_path("longest", 9, 70, 186, "middle", cls="dim")[0])
    t.append(text_path(f"{longest} days", 13, 70, 204, "middle", cls="ink")[0])
    t.append(text_path("all time", 9, 190, 186, "middle", cls="dim")[0])
    t.append(text_path(fmt(total), 13, 190, 204, "middle", cls="ink")[0])
    parts.append('<g stroke-width="1.15">' + "".join(t) + "</g>")
    parts.append(f'<line class="dim" x1="262" y1="44" x2="262" y2="214" stroke-width="0.8"/>')

    # chart frame: baseline, gridlines, month ticks
    c = [f'<g class="dim" stroke-width="0.8">',
         f'<line x1="{cx0}" y1="{cy1}" x2="{cx1}" y2="{cy1}"/>',
         f'<line x1="{cx0}" y1="{cy0}" x2="{cx1}" y2="{cy0}" stroke-dasharray="2 5"/>',
         f'<line x1="{cx0}" y1="{(cy0+cy1)/2}" x2="{cx1}" y2="{(cy0+cy1)/2}" stroke-dasharray="2 5"/>']
    last_m = None
    for i, (d, _) in enumerate(wk):
        if d.month != last_m and i:
            x = cx0 + (cx1 - cx0) * i / (len(wk) - 1)
            c.append(f'<line x1="{x:.1f}" y1="{cy1}" x2="{x:.1f}" y2="{cy1+5}"/>')
            c.append(text_path(d.strftime("%b").lower(), 8, x, cy1 + 17, "middle")[0])
        last_m = d.month
    c.append("</g>")
    parts += c
    parts.append('<g stroke-width="1.05">'
                 + text_path("contributions per week, last 12 months", 10, cx0, 50, cls="soft")[0]
                 + text_path(f"peak {mx}", 9, cx1, 50, "end", cls="dim")[0] + "</g>")
    # filled area under the line (static, faint)
    area = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + f" L{cx1} {cy1} L{cx0} {cy1}Z"
    parts.append(f'<path d="{area}" fill="{C["amb"]}" fill-opacity=".07" stroke="none"/>')

    # title-block strip of totals
    cells = [("commits this year", fmt(s["commits_year"])), ("pull requests", fmt(s["prs"])),
             ("stars earned", fmt(s["stars"])), ("repositories", fmt(s["repos"])),
             ("contributed to", fmt(s["contributed"]))]
    bx, by, bw, bh = 40, 236, (W - 80) / 5, 56
    parts.append(f'<g class="soft" stroke-width="1"><rect class="o" x="{bx}" y="{by}" width="{W-80}" height="{bh}"/>'
                 + "".join(f'<line x1="{bx+bw*i:.1f}" y1="{by}" x2="{bx+bw*i:.1f}" y2="{by+bh}"/>' for i in range(1, 5)) + "</g>")
    cl = []
    for i, (k, v) in enumerate(cells):
        x = bx + bw * i + 12
        cl.append(text_path(k, 8.5, x, by + 17, cls="dim")[0])
        cl.append(text_path(v, 17, x, by + 43, cls="ink")[0])
    parts.append('<g stroke-width="1.2">' + "".join(cl) + "</g>")

    lines = els.split("\n")
    parts.append('<g stroke-width="2.6">' + "".join(e for e in lines if "amb big" in e) + "</g>")
    parts.append('<g stroke-width="1.8">' + "".join(e for e in lines if "amb line" in e) + "</g>")

    css_all = f"""
.ink{{stroke:{C['ink']}}} .soft{{stroke:{C['soft']}}} .dim{{stroke:{C['dim']}}} .amb{{stroke:{C['amb']}}}
path,line,rect.o{{fill:none;stroke-linecap:round;stroke-linejoin:round}}
.pl{{stroke-dasharray:1;stroke-dashoffset:1;animation-duration:{T}s;animation-timing-function:linear;animation-iteration-count:infinite;animation-fill-mode:both}}
{css}
@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}.pl{{stroke-dashoffset:0!important}}}}"""
    label = (f"GitHub activity: current streak {cur} days, longest {longest} days, {total} contributions all time. "
             f"{s['commits_year']} commits this year, {s['prs']} pull requests, {s['stars']} stars, "
             f"{s['repos']} repositories, contributed to {s['contributed']}.")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{label}">
<title>{label}</title>
<style>{css_all}</style>
{chr(10).join(parts)}
</svg>
'''


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "assets/stats.svg"
    if os.environ.get("STATS_SAMPLE"):  # local preview only
        import random
        rnd = random.Random(3)
        today = dt.date(2026, 12, 4)
        days = {(today - dt.timedelta(days=i)).isoformat(): (rnd.choice([0, 1, 2, 3, 5, 8]) if i > 9 else 3) for i in range(500)}
        data = dict(stars=48, repos=37, prs=61, contributed=9, commits_year=812, days=days, today=today.isoformat())
    else:
        data = fetch(os.environ["GH_USER"])
    svg = render(data)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    open(out, "w").write(svg)
    print("wrote", out, f"{len(svg)/1024:.1f} KB")
