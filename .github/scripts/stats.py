#!/usr/bin/env python3
"""Live GitHub stats card for the profile README.

Pulls real numbers from the GitHub GraphQL API and draws stats-dark.svg / stats-light.svg:
contributions this year, current and longest streak (all time), commits, PRs, issues,
reviews, repos contributed to, stars, top languages and a full-year heatmap.

Token: STATS_TOKEN (a personal token, so private-repo work is counted) if set,
otherwise GITHUB_TOKEN (public activity, plus private counts if "Private contributions" is on).
Usage: python3 stats.py OUTDIR   (or: python3 stats.py OUTDIR sample.json to render saved data)
"""
import datetime as dt, json, os, sys, urllib.request
from html import escape as e

LOGIN = os.environ.get("GH_LOGIN", "Taksh254")
TOKEN = os.environ.get("STATS_TOKEN") or os.environ.get("GITHUB_TOKEN", "")

def gql(query, **vars):
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": vars}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-stats"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors"): raise SystemExit(f"GraphQL error: {out['errors']}")
    return out["data"]

CAL = "contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } }"

def fetch():
    d = gql("""query($l:String!){ user(login:$l){ createdAt
      contributionsCollection{ totalCommitContributions totalPullRequestContributions totalIssueContributions
        totalPullRequestReviewContributions restrictedContributionsCount totalRepositoriesWithContributedCommits %s }
      repositories(ownerAffiliations:OWNER,isFork:false,first:100){ totalCount nodes{ stargazerCount
        languages(first:10,orderBy:{field:SIZE,direction:DESC}){ edges{ size node{ name color } } } } } } }""" % CAL, l=LOGIN)["user"]
    # every day since the account was made, for all-time streaks
    days = {}
    start = dt.date.fromisoformat(d["createdAt"][:10]); today = dt.date.today()
    y = start
    while y <= today:
        end = min(dt.date(y.year, 12, 31), today)
        c = gql("query($l:String!,$f:DateTime!,$t:DateTime!){ user(login:$l){ contributionsCollection(from:$f,to:$t){ %s } } }" % CAL,
                l=LOGIN, f=f"{y}T00:00:00Z", t=f"{end}T23:59:59Z")["user"]["contributionsCollection"]["contributionCalendar"]
        for w in c["weeks"]:
            for x in w["contributionDays"]: days[x["date"]] = x["contributionCount"]
        y = dt.date(y.year + 1, 1, 1)
    d["allDays"] = days
    return d

def streaks(days):
    today = dt.date.today(); ds = sorted(days)
    longest = run = 0; best = (None, None); s0 = None
    for k in ds:
        if days[k] > 0:
            run += 1; s0 = s0 or k
            if run > longest: longest, best = run, (s0, k)
        else: run = 0; s0 = None
    cur = 0; d = today
    if days.get(str(d), 0) == 0: d -= dt.timedelta(days=1)   # today isn't over yet
    while days.get(str(d), 0) > 0: cur += 1; d -= dt.timedelta(days=1)
    return cur, longest, best

TH = {
 "dark":  dict(bg="#0A101F", line="#1E293B", text="#F8FAFC", sub="#94A3B8", dim="#64748B", cyan="#22D3EE", violet="#A78BFA", green="#10B981",
               lv=["#161D2E", "#3B2A6B", "#6D28D9", "#A78BFA", "#22D3EE"]),
 "light": dict(bg="#FFFFFF", line="#E2E8F0", text="#0F172A", sub="#475569", dim="#94A3B8", cyan="#0891B2", violet="#7C3AED", green="#059669",
               lv=["#EEF2F7", "#DDD6FE", "#A78BFA", "#7C3AED", "#0891B2"]),
}
fmt = lambda n: f"{n:,}"
nice = lambda s: dt.date.fromisoformat(s).strftime("%b %-d") if s else ""

def card(d, t):
    c = TH[t]; cc = d["contributionsCollection"]; cal = cc["contributionCalendar"]
    cur, longest, (ls, le) = streaks(d["allDays"])
    stars = sum(r["stargazerCount"] for r in d["repositories"]["nodes"])
    langs = {}
    for r in d["repositories"]["nodes"]:
        for ed in r["languages"]["edges"]:
            n = ed["node"]; langs.setdefault(n["name"], [0, n["color"] or c["dim"]])[0] += ed["size"]
    top = sorted(langs.items(), key=lambda x: -x[1][0])[:6]; tot = sum(v[0] for _, v in top) or 1
    W, H = 1180, 540; o = []
    a = o.append
    a(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" role="img" aria-label="{LOGIN} GitHub stats">')
    a(f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="18" fill="{c["bg"]}" stroke="{c["line"]}"/>')
    # three big numbers
    big = [(fmt(cal["totalContributions"]), "Contributions", "last 12 months", c["text"]),
           (str(cur), "Current streak", "days in a row" if cur != 1 else "day", c["cyan"]),
           (str(longest), "Longest streak", f"{nice(ls)} to {nice(le)}" if ls else "", c["violet"])]
    for i, (n, lab, sub, col) in enumerate(big):
        x = 200 + i * 390
        if i: a(f'<line x1="{x-195}" y1="44" x2="{x-195}" y2="150" stroke="{c["line"]}"/>')
        a(f'<text x="{x}" y="96" text-anchor="middle" font-size="40" font-weight="700" fill="{col}">{e(n)}</text>')
        a(f'<text x="{x}" y="124" text-anchor="middle" font-size="13" fill="{c["sub"]}">{e(lab)}</text>')
        a(f'<text x="{x}" y="143" text-anchor="middle" font-size="11" fill="{c["dim"]}">{e(sub)}</text>')
    a(f'<line x1="36" y1="176" x2="{W-36}" y2="176" stroke="{c["line"]}"/>')
    # stat rows
    rows = [("Commits", cc["totalCommitContributions"]), ("Pull requests", cc["totalPullRequestContributions"]),
            ("Issues", cc["totalIssueContributions"]), ("Code reviews", cc["totalPullRequestReviewContributions"]),
            ("Repos contributed to", cc["totalRepositoriesWithContributedCommits"]), ("Private contributions", cc["restrictedContributionsCount"]),
            ("Stars earned", stars)]
    a(f'<text x="40" y="206" font-size="12" font-weight="700" letter-spacing="2" fill="{c["cyan"]}">THIS YEAR</text>')
    for i, (k, v) in enumerate(rows):
        y = 232 + i * 22
        a(f'<text x="40" y="{y}" font-size="13" fill="{c["sub"]}">{e(k)}</text><text x="470" y="{y}" text-anchor="end" font-size="13" font-weight="700" fill="{c["text"]}">{fmt(v)}</text>')
    # languages
    a(f'<text x="540" y="206" font-size="12" font-weight="700" letter-spacing="2" fill="{c["cyan"]}">TOP LANGUAGES</text>')
    x = 540; bw = W - 40 - 540
    for name, (sz, col) in top:
        w = bw * sz / tot; a(f'<rect x="{x:.1f}" y="220" width="{max(w,1):.1f}" height="10" fill="{col}"/>'); x += w
    for i, (name, (sz, col)) in enumerate(top):
        lx = 540 + (i % 2) * 300; ly = 256 + (i // 2) * 24
        a(f'<circle cx="{lx+5}" cy="{ly-4}" r="5" fill="{col}"/><text x="{lx+18}" y="{ly}" font-size="13" fill="{c["text"]}">{e(name)}</text>'
          f'<text x="{lx+270}" y="{ly}" text-anchor="end" font-size="12" fill="{c["sub"]}">{sz*100/tot:.1f}%</text>')
    # heatmap, last 53 weeks
    weeks = cal["weeks"][-53:]; mx = max([x["contributionCount"] for w in weeks for x in w["contributionDays"]] or [1]) or 1
    cs, x0, y0 = 13, (W - 53 * 16) // 2 + (53 - len(weeks)) * 16, 392
    for wi, w in enumerate(weeks):
        for x in w["contributionDays"]:
            n = x["contributionCount"]; wd = (dt.date.fromisoformat(x["date"]).weekday() + 1) % 7
            lv = 0 if n == 0 else min(4, 1 + int(3 * n / mx))
            a(f'<rect x="{x0+wi*16}" y="{y0+wd*16}" width="{cs}" height="{cs}" rx="3" fill="{c["lv"][lv]}"><title>{x["date"]}: {n}</title></rect>')
    a(f'<text x="{W-40}" y="{H-14}" text-anchor="end" font-size="10" fill="{c["dim"]}">updated {dt.datetime.now(dt.timezone.utc):%d %b %Y, %H:%M} UTC</text>')
    a('</svg>\n')
    return "\n".join(o)

def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    d = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else fetch()
    os.makedirs(out, exist_ok=True)
    for t in TH:
        open(f"{out}/stats-{t}.svg", "w").write(card(d, t))
    cal = d["contributionsCollection"]["contributionCalendar"]
    print(f"{LOGIN}: {cal['totalContributions']} contributions, streaks {streaks(d['allDays'])[:2]}")

if __name__ == "__main__":
    main()
