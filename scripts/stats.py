"""Draws all-time commits and merged pull requests, GitHub and GitLab combined.

Needs signed-in `gh` and `glab`. Only two rounded totals leave this script.
Usage: GITHUB_USER=name GITLAB_HOST=gitlab.example.com GITLAB_AUTHORS="name,mail" python3 scripts/stats.py
GITLAB_AUTHORS lists parts of the names and emails that you commit with.
"""
import json
import os
import pathlib
import subprocess

GH_USER, HOST = os.environ["GITHUB_USER"], os.environ["GITLAB_HOST"]
AUTHORS = [a.strip().lower() for a in os.environ["GITLAB_AUTHORS"].split(",") if a.strip()]
ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
THEMES = {
    "dark": dict(fg="#e6edf3", muted="#8d96a0", line="#30363d", accent="#f0883e"),
    "light": dict(fg="#1f2328", muted="#59636e", line="#d1d9e0", accent="#bc4c00"),
}


def run(*cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def github(kind, query):
    return json.loads(run("gh", "api", f"search/{kind}?q=author:{GH_USER}{query}&per_page=1"))["total_count"]


def pages(path):
    page = 1
    while True:
        sep = "&" if "?" in path else "?"
        try:
            items = json.loads(run("glab", "api", f"{path}{sep}per_page=100&page={page}", "--hostname", HOST))
        except subprocess.CalledProcessError:
            if path.startswith("projects/"):
                return  # a project without a repository
            raise
        if not items:
            return
        yield from items
        page += 1


gl_prs = sum(1 for _ in pages("merge_requests?scope=created_by_me&state=merged"))
gl_commits = sum(c["commits"] for p in pages("projects?membership=true&simple=true")
                 for c in pages(f"projects/{p['id']}/repository/contributors")
                 if any(a in (c["name"] + c["email"]).lower() for a in AUTHORS))
gh_commits, gh_prs = github("commits", ""), github("issues", "+type:pr+is:merged")
print(f"commits: {gh_commits} + {gl_commits}, merged: {gh_prs} + {gl_prs}")
commits, prs = (f"{n // 10 * 10:,}+" for n in (gh_commits + gl_commits, gh_prs + gl_prs))

for name, t in THEMES.items():
    stat = lambda x, n, label: (
        f'<text x="{x}" y="58" font-size="40" font-weight="600" letter-spacing="-.8" fill="{t["fg"]}">{n}</text>'
        f'<text x="{x + 1}" y="88" font-size="19" fill="{t["muted"]}">{label}</text>')
    (ASSETS / f"stats-{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 116" width="840" height="116" role="img" '
        f'aria-label="{commits} commits and {prs} merged pull requests">\n'
        f'<path d="M0 1H840" stroke="{t["line"]}"/><path d="M0 1H48" stroke="{t["accent"]}" stroke-width="2"/>\n'
        f'<g font-family="{FONT}">{stat(0, commits, "commits")}{stat(280, prs, "merged pull requests")}'
        f'<text x="840" y="88" font-size="16" text-anchor="end" fill="{t["muted"]}">GitHub + GitLab</text></g>\n</svg>\n')
