"""Draw the cards on my profile that keep themselves up to date.

Usage: GITHUB_TOKEN=... python live_cards.py <username> <output folder>

Every card is drawn twice, for GitHub's dark and light themes:
  pull-requests   how many of my pull requests are merged, in review or closed
  projects        the biggest projects that merged my work
  merged          my latest merged pull request in each project
  in-review       my open pull requests and where they stand
  year            my last 12 months on GitHub
  languages       the languages in my own public repositories
  repo/<name>     a small label with my numbers for one project
"""

import json
import os
import re
import sys
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path

THEMES = {
    "dark": {
        "surface": "#0D1117", "border": "#30363D", "ink": "#F0F6FC",
        "text": "#C9D1D9", "muted": "#9198A1", "track": "#21262D",
        "merged": "#F0F6FC", "open": "#9198A1", "closed": "#656C76",
    },
    "light": {
        "surface": "#FFFFFF", "border": "#D1D9E0", "ink": "#1F2328",
        "text": "#424A53", "muted": "#59636E", "track": "#EAEEF2",
        "merged": "#1F2328", "open": "#59636E", "closed": "#8C959F",
    },
}
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"

# Icons from GitHub's Octicons set (MIT licence), 16 by 16.
ICONS = {
    "merged": "M5.45 5.154A4.25 4.25 0 0 0 9.25 7.5h1.378a2.251 2.251 0 1 1 0 1.5H9.25A5.734 5.734 0 0 1 5 7.123v3.505a2.25 2.25 0 1 1-1.5 0V5.372a2.25 2.25 0 1 1 1.95-.218ZM4.25 13.5a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm8.5-4.5a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5ZM5 3.25a.75.75 0 1 0 0 .005V3.25Z",
    "open": "M1.5 3.25a2.25 2.25 0 1 1 3 2.122v5.256a2.251 2.251 0 1 1-1.5 0V5.372A2.25 2.25 0 0 1 1.5 3.25Zm5.677-.177L9.573.677A.25.25 0 0 1 10 .854V2.5h1A2.5 2.5 0 0 1 13.5 5v5.628a2.251 2.251 0 1 1-1.5 0V5a1 1 0 0 0-1-1h-1v1.646a.25.25 0 0 1-.427.177L7.177 3.427a.25.25 0 0 1 0-.354ZM3.75 2.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm0 9.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm8.25.75a.75.75 0 1 0 1.5 0 .75.75 0 0 0-1.5 0Z",
    "closed": "M3.25 1A2.25 2.25 0 0 1 4 5.372v5.256a2.251 2.251 0 1 1-1.5 0V5.372A2.251 2.251 0 0 1 3.25 1Zm9.5 5.5a.75.75 0 0 1 .75.75v3.378a2.251 2.251 0 1 1-1.5 0V7.25a.75.75 0 0 1 .75-.75Zm-2.03-5.273a.75.75 0 0 1 1.06 0l.97.97.97-.97a.748.748 0 0 1 1.265.332.75.75 0 0 1-.205.729l-.97.97.97.97a.751.751 0 0 1-.018 1.042.751.751 0 0 1-1.042.018l-.97-.97-.97.97a.749.749 0 0 1-1.275-.326.749.749 0 0 1 .215-.734l.97-.97-.97-.97a.75.75 0 0 1 0-1.06ZM2.5 3.25a.75.75 0 1 0 1.5 0 .75.75 0 0 0-1.5 0ZM3.25 12a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm9.5 0a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Z",
}
STATUS = {"MERGED": "merged", "OPEN": "open", "CLOSED": "closed"}
NAMES = {"merged": "Merged", "open": "In review", "closed": "Closed, not merged"}

WIDTH = 415  # two of these fit side by side on a profile, and stack on a phone
PAD = 22
ROWS = 6  # projects listed on a card
TITLE_LIMIT = 55

PULLS = """
query($search: String!, $after: String) {
  search(query: $search, type: ISSUE, first: 50, after: $after) {
    pageInfo { hasNextPage endCursor }
    nodes {
      ... on PullRequest {
        title state isDraft reviewDecision createdAt mergedAt
        repository { nameWithOwner stargazerCount }
      }
    }
  }
}
"""
ACCOUNT = """
query($login: String!) {
  user(login: $login) {
    createdAt
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes { languages(first: 20) { edges { size node { name } } } }
    }
  }
}
"""
YEAR = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions totalPullRequestContributions totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


# ---------- Reading from GitHub ----------

def ask(query, **variables):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        sys.exit(f"GitHub API error: {result['errors']}")
    return result["data"]


def fetch_pulls(username):
    """Return every public pull request I sent to someone else's project."""
    search = f"author:{username} type:pr is:public -user:{username} sort:created-desc"
    pulls, after = [], None
    while True:
        page = ask(PULLS, search=search, after=after)["search"]
        pulls += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return pulls
        after = page["pageInfo"]["endCursor"]


def fetch_year(username, end):
    start = end - timedelta(days=364)
    data = ask(YEAR, login=username, **{"from": f"{start}T00:00:00Z", "to": f"{end}T23:59:59Z"})
    return data["user"]["contributionsCollection"]


def count_days(collection):
    weeks = collection["contributionCalendar"]["weeks"]
    return {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]}


def streaks(days, today):
    """Return the current and the longest run of days with a contribution."""
    longest = run = 0
    for day in sorted(d for d in days if d <= today.isoformat()):
        run = run + 1 if days[day] else 0
        longest = max(longest, run)
    # Today still counts as part of the streak until it is over.
    day, current = today, 0
    if not days.get(day.isoformat()):
        day -= timedelta(days=1)
    while days.get(day.isoformat()):
        current += 1
        day -= timedelta(days=1)
    return current, longest


# ---------- Text ----------

def tidy(title):
    """Drop tags such as "fix(ui):", "[Docs]" and "#123" from a title."""
    title = re.sub(r"^\s*\[[^\]]+\]\s*", "", title)
    title = re.sub(
        r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|security|ui)(\([^)]*\))?!?:\s*",
        "", title, flags=re.IGNORECASE)
    title = re.sub(r"[\s(\-]*(fixes\s+)?#\d+\)?\s*$", "", title, flags=re.IGNORECASE)
    return title[:1].upper() + title[1:]


def shorten(text, limit):
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,:;") + "…"


def compact(number):
    return f"{number / 1000:.1f}k".replace(".0k", "k") if number >= 1000 else str(number)


def short_date(stamp):
    day = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return f"{day.day} {day:%b %Y}"


def plural(count, word):
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def text(x, y, words, size, color, weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{anchor}">{escape(str(words))}</text>')


def icon(name, x, y, color, size=16):
    return (f'<path transform="translate({x} {y}) scale({size / 16})" fill="{color}" '
            f'fill-rule="evenodd" d="{ICONS[name]}"/>')


# ---------- Drawing ----------

def card(theme, height, label, heading, side, body):
    c = THEMES[theme]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" role="img" aria-label="{escape(label)}" font-family="{FONT}">
<title>{escape(label)}</title>
<rect x=".5" y=".5" width="{WIDTH - 1}" height="{height - 1}" rx="10" fill="{c['surface']}" stroke="{c['border']}"/>
{text(PAD, 34, heading, 15, c['ink'], 600)}
{text(WIDTH - PAD, 34, side, 12, c['muted'], anchor='end')}
{body}
</svg>
"""


LIST_HEIGHT = 62 + ROWS * 44


def draw_pull_requests(theme, pulls):
    c = THEMES[theme]
    counts = Counter(STATUS[p["state"]] for p in pulls)
    shown = [s for s in ("merged", "open", "closed") if counts[s]]
    inner, gap = WIDTH - 2 * PAD, 2
    scale = (inner - gap * (len(shown) - 1)) / len(pulls)
    parts, x = [], PAD
    for status in shown:
        width = counts[status] * scale
        parts.append(f'<rect x="{x:.1f}" y="140" width="{width:.1f}" height="10" fill="{c[status]}"/>')
        x += width + gap
    bar = (f'<clipPath id="bar"><rect x="{PAD}" y="140" width="{inner}" height="10" rx="5"/></clipPath>'
           f'<g clip-path="url(#bar)">{"".join(parts)}</g>')
    legend = []
    for i, status in enumerate(("merged", "open", "closed")):
        y = 196 + i * 44
        legend.append(icon(status, PAD, y - 13, c[status]))
        legend.append(text(PAD + 28, y, NAMES[status], 14, c["text"]))
        legend.append(text(WIDTH - PAD, y, counts[status], 14, c["ink"], 600, "end"))
        if i < 2:
            legend.append(f'<path d="M{PAD} {y + 17.5}H{WIDTH - PAD}" stroke="{c["border"]}"/>')
    hero = (text(PAD - 3, 112, counts["merged"], 58, c["ink"], 600)
            + text(PAD + 10 + 33 * len(str(counts["merged"])), 112, "merged", 18, c["muted"]))
    label = (f'{plural(len(pulls), "pull request")} sent to other projects: {counts["merged"]} merged, '
             f'{counts["open"]} in review, {counts["closed"]} closed without merging')
    return card(theme, LIST_HEIGHT, label, "Pull requests", f"{len(pulls)} sent to other projects",
                hero + bar + "".join(legend))


def draw_projects(theme, pulls):
    c = THEMES[theme]
    merged = Counter(p["repository"]["nameWithOwner"] for p in pulls if p["state"] == "MERGED")
    stars = {p["repository"]["nameWithOwner"]: p["repository"]["stargazerCount"] for p in pulls}
    biggest = sorted(merged, key=lambda name: stars[name], reverse=True)[:ROWS]
    rows = []
    for i, name in enumerate(biggest):
        y = 74 + i * 44
        rows.append(text(PAD, y, shorten_name(name), 14, c["ink"], 600))
        rows.append(text(PAD, y + 18, f"{compact(stars[name])} stars", 12, c["muted"]))
        rows.append(text(WIDTH - PAD, y + 8, f"{merged[name]} merged", 13, c["text"], anchor="end"))
    label = (f'My work is merged in {plural(len(merged), "project")}. The biggest: '
             + ", ".join(f"{name} ({merged[name]} merged)" for name in biggest))
    return card(theme, LIST_HEIGHT, label, "Biggest projects", f'{plural(len(merged), "project")} in total',
                "".join(rows))


def shorten_name(name, limit=38):
    return name if len(name) <= limit else name[: limit - 1] + "…"


def newest_per_project(pulls, key):
    newest = {}
    for pull in sorted(pulls, key=lambda p: p[key], reverse=True):
        newest.setdefault(pull["repository"]["nameWithOwner"], pull)
    return list(newest.values())[:ROWS]


def review_state(pull):
    if pull["isDraft"]:
        return "Draft"
    return {"APPROVED": "Approved", "CHANGES_REQUESTED": "Changes requested"}.get(
        pull["reviewDecision"], "In review")


def draw_list(theme, pulls, status, heading, side, note):
    """List one pull request per project, newest first."""
    c = THEMES[theme]
    rows = []
    for i, pull in enumerate(pulls):
        y = 74 + i * 44
        rows.append(icon(status, PAD, y - 13, c["muted"]))
        rows.append(text(PAD + 26, y, shorten_name(pull["repository"]["nameWithOwner"], 32), 14, c["ink"], 600))
        rows.append(text(WIDTH - PAD, y, note(pull), 12, c["muted"], anchor="end"))
        rows.append(text(PAD + 26, y + 18, shorten(tidy(pull["title"]), TITLE_LIMIT), 13, c["text"]))
    if not pulls:
        rows.append(text(PAD, 74, "Nothing here right now.", 14, c["muted"]))
    label = f"{heading}, {side}. " + "; ".join(
        f'{p["repository"]["nameWithOwner"]}: {tidy(p["title"])} ({note(p)})' for p in pulls)
    return card(theme, LIST_HEIGHT, label, heading, side, "".join(rows))


def draw_year(theme, year, current, longest, today):
    c = THEMES[theme]
    total = year["contributionCalendar"]["totalContributions"]
    tiles = [
        (f"{total:,}", "contributions"), (year["totalPullRequestContributions"], "pull requests"),
        (year["totalCommitContributions"], "commits"), (year["totalIssueContributions"], "issues opened"),
        (current, "days, current streak"), (longest, "days, longest streak"),
    ]
    body = []
    for i, (value, name) in enumerate(tiles):
        x, y = PAD + (i % 2) * 192, 86 + (i // 2) * 62
        body.append(text(x, y, value, 28, c["ink"], 600) + text(x, y + 20, name, 13, c["muted"]))
    label = "My last 12 months on GitHub: " + ", ".join(f"{value} {name}" for value, name in tiles)
    return card(theme, 246, label, "Last 12 months", f"to {today.day} {today:%b %Y}", "".join(body))


def draw_languages(theme, repositories):
    c = THEMES[theme]
    sizes = Counter()
    for repository in repositories:
        for edge in repository["languages"]["edges"]:
            sizes[edge["node"]["name"]] += edge["size"]
    # Notebooks store their output with the code, so their size says little.
    sizes.pop("Jupyter Notebook", None)
    total, top = sum(sizes.values()) or 1, sizes.most_common(5)
    body, left, right = [], 122, WIDTH - PAD - 48
    longest = top[0][1] if top else 1
    for i, (name, size) in enumerate(top):
        y = 76 + i * 34
        width = max(4, (right - left) * size / longest)
        body.append(text(PAD, y, name, 14, c["text"]))
        body.append(f'<path d="M{left} {y - 10}h{width - 4:.1f}a4 4 0 0 1 4 4v2a4 4 0 0 1-4 4h-{width - 4:.1f}z" fill="{c["open"]}"/>')
        body.append(text(WIDTH - PAD, y, f"{size / total:.0%}", 13, c["ink"], 600, "end"))
    label = "Languages in my public repositories: " + ", ".join(f"{n} {s / total:.0%}" for n, s in top)
    return card(theme, 246, label, "Languages", "notebooks not counted", "".join(body))


LETTER_WIDTHS = {" ": 3.4, "i": 3, "r": 4.3, "m": 10.6, "w": 8.8, "v": 5.8, "e": 6.4}  # at 12px


def draw_label(theme, merged, in_review):
    """A small label such as "7 merged · 4 in review"."""
    c = THEMES[theme]
    pieces = [(s, f"{n} {w}") for s, n, w in
              (("merged", merged, "merged"), ("open", in_review, "in review")) if n]
    body, x = [], 0
    for status, words in pieces:
        width = 35 + round(sum(LETTER_WIDTHS.get(letter, 6.8) for letter in words))
        body.append(f'<rect x="{x + .5}" y=".5" width="{width - 1}" height="21" rx="10.5" fill="{c["track"]}" stroke="{c["border"]}"/>'
                    + icon(status, x + 9, 5, c["ink"] if status == "merged" else c["muted"], 12)
                    + text(x + 25, 15.2, words, 12, c["ink"] if status == "merged" else c["text"], 500))
        x += width + 4
    label = ", ".join(words for _, words in pieces) or "closed"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{max(x - 4, 1)}" height="22" viewBox="0 0 {max(x - 4, 1)} 22" '
            f'role="img" aria-label="{label}" font-family="{FONT}"><title>{label}</title>{"".join(body)}</svg>\n')


def main():
    username, folder = sys.argv[1], Path(sys.argv[2])
    today = datetime.now(timezone.utc).date()

    pulls = fetch_pulls(username)
    merged = [p for p in pulls if p["state"] == "MERGED"]
    in_review = [p for p in pulls if p["state"] == "OPEN"]
    if not merged:
        sys.exit("No merged pull requests found, so the old cards are kept.")

    account = ask(ACCOUNT, login=username)["user"]
    year = fetch_year(username, today)
    days, end = count_days(year), today - timedelta(days=365)
    while end >= date.fromisoformat(account["createdAt"][:10]):
        days.update(count_days(fetch_year(username, end)))
        end -= timedelta(days=365)
    current, longest = streaks(days, today)

    (folder / "repo").mkdir(parents=True, exist_ok=True)

    def save(name, theme, svg):
        (folder / f"{name}-{theme}.svg").write_text(svg, encoding="utf-8", newline="\n")

    per_repo = Counter((p["repository"]["nameWithOwner"], p["state"]) for p in pulls)
    for theme in THEMES:
        save("pull-requests", theme, draw_pull_requests(theme, pulls))
        save("projects", theme, draw_projects(theme, pulls))
        save("merged", theme, draw_list(
            theme, newest_per_project(merged, "mergedAt"), "merged", "Recently merged",
            "latest per project", lambda p: short_date(p["mergedAt"])))
        save("in-review", theme, draw_list(
            theme, newest_per_project(in_review, "createdAt"), "open", "In review now",
            f"{len(in_review)} open, latest per project", review_state))
        save("year", theme, draw_year(theme, year, current, longest, today))
        save("languages", theme, draw_languages(theme, account["repositories"]["nodes"]))
        for name in {p["repository"]["nameWithOwner"] for p in pulls}:
            save(f"repo/{name.replace('/', '-')}", theme,
                 draw_label(theme, per_repo[name, "MERGED"], per_repo[name, "OPEN"]))


if __name__ == "__main__":
    main()
