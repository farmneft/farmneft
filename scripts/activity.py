"""Draws a year of GitHub and GitLab contributions as one calendar.

Needs signed-in `gh` and `glab`. Only daily totals leave this script.
Usage: GITLAB_HOST=gitlab.example.com GITLAB_USER=name python3 scripts/activity.py
"""
import datetime as dt
import json
import os
import pathlib
import subprocess
from collections import Counter

HOST, USER = os.environ["GITLAB_HOST"], os.environ["GITLAB_USER"]
ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"
TZ = dt.timezone(dt.timedelta(hours=3))
SKIP = {"deleted", "joined", "left"}  # not work: removed branches, membership
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
THEMES = {
    "dark": dict(fg="#e6edf3", muted="#8d96a0", steps=["#30363d", "#6b3a14", "#a3571b", "#d9742a", "#ffa657"]),
    "light": dict(fg="#1f2328", muted="#59636e", steps=["#d1d9e0", "#f7c096", "#e88f4f", "#c9601a", "#8a3500"]),
}


def run(*cmd):
    return json.loads(subprocess.run(cmd, check=True, capture_output=True, text=True).stdout)


def github():
    q = "{viewer{contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"
    cal = run("gh", "api", "graphql", "-f", "query=" + q)["data"]["viewer"]["contributionsCollection"]
    return Counter({d["date"]: d["contributionCount"]
                    for w in cal["contributionCalendar"]["weeks"] for d in w["contributionDays"]})


def gitlab(since):
    days, page = Counter(), 1
    while True:
        events = run("glab", "api", f"users/{USER}/events?per_page=100&page={page}&after={since}", "--hostname", HOST)
        if not events:
            return days
        for e in events:
            if e["action_name"] not in SKIP:
                at = dt.datetime.fromisoformat(e["created_at"].replace("Z", "+00:00"))
                days[at.astimezone(TZ).date().isoformat()] += 1
        page += 1


today = dt.datetime.now(TZ).date()
start = today - dt.timedelta(days=364)
start -= dt.timedelta(days=start.weekday())  # begin on a Monday
span = [start + dt.timedelta(days=i) for i in range((today - start).days + 1)]
gh, gl = github(), gitlab(start - dt.timedelta(days=1))
count = {d: gh[d.isoformat()] + gl[d.isoformat()] for d in span}
active = sorted(v for v in count.values() if v)
cuts = [active[len(active) * q // 4] for q in (1, 2, 3)] if active else [1, 1, 1]
level = lambda v: 0 if not v else 1 + sum(v >= c for c in cuts)
total = sum(count.values())
print(f"github {sum(gh[d.isoformat()] for d in span)}, gitlab {sum(gl[d.isoformat()] for d in span)}, "
      f"total {total}, active days {len(active)}, cuts {cuts}")

STEP, TOP = 15.7, 66
for name, t in THEMES.items():
    out = []
    last = -9
    for i, d in enumerate(span):
        col, row = divmod(i, 7)
        x, y = 6 + col * STEP, TOP + row * STEP
        n = level(count[d])
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{3 if n == 0 else 4 + n * .6:.1f}" fill="{t["steps"][n]}"/>')
        if d.day == 1 and col - last > 2 and col < 51:
            out.append(f'<text x="{x - 5:.1f}" y="{TOP + 7 * STEP + 12:.1f}" font-size="14" fill="{t["muted"]}">{d:%b}</text>')
            last = col
    label = f"{total:,} contributions in the last year"
    (ASSETS / f"activity-{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 212" width="840" height="212" role="img" '
        f'aria-label="{label}, GitHub and GitLab combined">\n<g font-family="{FONT}">'
        f'<text x="1" y="30" font-size="20" font-weight="600" fill="{t["fg"]}">{label}</text>'
        f'<text x="834" y="30" font-size="16" text-anchor="end" fill="{t["muted"]}">GitHub + GitLab</text>\n'
        + "\n".join(out) + "\n</g>\n</svg>\n")
