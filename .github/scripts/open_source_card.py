"""Draw a card with my merged pull request count and my latest merged work.

Usage: GITHUB_TOKEN=... python open_source_card.py <username> <output.svg>
"""

import json
import os
import sys
import urllib.request
from datetime import datetime
from html import escape

QUERY = """
query($search: String!, $after: String) {
  search(query: $search, type: ISSUE, first: 100, after: $after) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes {
      ... on PullRequest { title mergedAt repository { nameWithOwner } }
    }
  }
}
"""
LATEST = 5
MAX_TITLE = 62


def fetch_merged(username):
    """Return the total count and every merged PR outside the user's own repos."""
    search = f"author:{username} type:pr is:merged is:public -user:{username}"
    pulls, after = [], None
    while True:
        body = json.dumps({"query": QUERY, "variables": {"search": search, "after": after}})
        request = urllib.request.Request(
            "https://api.github.com/graphql",
            data=body.encode(),
            headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.load(response)
        if result.get("errors"):
            sys.exit(f"GitHub API error: {result['errors']}")
        page = result["data"]["search"]
        pulls += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]
    if not pulls:
        sys.exit("No merged pull requests found, so the old card is kept.")
    return page["issueCount"], pulls


def latest_per_project(pulls):
    """Return the newest merged PR of each project, newest project first."""
    newest = {}
    for pull in sorted(pulls, key=lambda p: p["mergedAt"], reverse=True):
        newest.setdefault(pull["repository"]["nameWithOwner"], pull)
    return list(newest.values())


def shorten(text, limit):
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def draw(total, projects):
    rows = []
    for i, pull in enumerate(projects[:LATEST]):
        y = 72 + i * 40
        day = datetime.fromisoformat(pull["mergedAt"].replace("Z", "+00:00"))
        rows.append(
            f'<circle cx="262" cy="{y - 5}" r="4" fill="#FFD166"/>'
            f'<text x="278" y="{y}" font-size="14" font-weight="700">'
            f'{escape(pull["repository"]["nameWithOwner"])}</text>'
            f'<text x="820" y="{y}" font-size="12" text-anchor="end" opacity=".85">'
            f"{day.day} {day:%b %Y}</text>"
            f'<text x="278" y="{y + 17}" font-size="13" opacity=".9">'
            f'{escape(shorten(pull["title"], MAX_TITLE))}</text>'
        )
    height = 72 + min(len(projects), LATEST) * 40
    middle = height / 2
    label = f"{total} pull requests merged in {len(projects)} projects"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="846" height="{height}" viewBox="0 0 846 {height}" role="img" aria-label="{label}" font-family="'Segoe UI', Ubuntu, 'Helvetica Neue', sans-serif" fill="#FFFFFF">
<title>{label}</title>
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#5B2BE0"/><stop offset=".6" stop-color="#C2257A"/><stop offset="1" stop-color="#C8481F"/></linearGradient></defs>
<rect width="846" height="{height}" rx="12" fill="url(#bg)"/>
<g text-anchor="middle">
<text x="118" y="{middle - 32}" font-size="46" font-weight="800">{total}</text>
<text x="118" y="{middle - 10}" font-size="14">pull requests merged</text>
<text x="118" y="{middle + 52}" font-size="46" font-weight="800">{len(projects)}</text>
<text x="118" y="{middle + 74}" font-size="14">projects</text>
</g>
<line x1="232" y1="28" x2="232" y2="{height - 28}" stroke="#FFFFFF" stroke-opacity=".35"/>
<text x="258" y="38" font-size="15" font-weight="700" fill="#FFD166">Latest merged work</text>
{"".join(rows)}
</svg>
"""


def main():
    username, path = sys.argv[1:3]
    total, pulls = fetch_merged(username)
    with open(path, "w", encoding="utf-8") as file:
        file.write(draw(total, latest_per_project(pulls)))


if __name__ == "__main__":
    main()
