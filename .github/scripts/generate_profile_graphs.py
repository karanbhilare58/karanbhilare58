#!/usr/bin/env python3
"""Generate GitHub profile analytics SVGs using the GitHub REST and GraphQL APIs.

All generated images are written to dist/ and published to the repository's
output branch by the Generate Contribution Snake workflow.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = "karanbhilare58"
API = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = Path("dist")
OUT.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "github-profile-analytics-generator",
    "X-GitHub-Api-Version": "2022-11-28",
}
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"


def api_get(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def graphql(query, variables):
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is not available")
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    headers = dict(HEADERS)
    headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        "https://api.github.com/graphql", data=body, headers=headers, method="POST"
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if payload.get("errors"):
        raise RuntimeError(payload["errors"][0].get("message", "GraphQL query failed"))
    return payload["data"]


def svg_header(width, height, title):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">'
        '<defs><linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0%" stop-color="#38bdf8"/><stop offset="100%" stop-color="#818cf8"/>'
        '</linearGradient></defs>'
        '<rect width="100%" height="100%" rx="18" fill="#0d1117"/>'
        '<rect x="1" y="1" width="calc(100% - 2px)" height="calc(100% - 2px)" '
        'rx="17" fill="none" stroke="#30363d"/>'
    )


def write_svg(name, content):
    (OUT / name).write_text(content + "</svg>\n", encoding="utf-8")


def text(x, y, value, size=16, fill="#c9d1d9", weight="400", anchor="start"):
    return (
        f'<text x="{x}" y="{y}" fill="{fill}" font-family="Segoe UI,Arial,sans-serif" '
        f'font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>'
    )


def generate_stats(profile, repos):
    stars = sum(int(repo.get("stargazers_count", 0)) for repo in repos)
    forks = sum(int(repo.get("forks_count", 0)) for repo in repos)
    metrics = [
        ("PUBLIC REPOSITORIES", profile.get("public_repos", 0)),
        ("FOLLOWERS", profile.get("followers", 0)),
        ("STARS ON OWNED REPOS", stars),
        ("FORKS ON OWNED REPOS", forks),
    ]
    w, h = 1000, 210
    parts = [svg_header(w, h, "GitHub profile statistics")]
    parts.append(text(34, 42, "GITHUB OVERVIEW", 16, "#8b949e", "700"))
    card_w = 224
    for i, (label, value) in enumerate(metrics):
        x = 28 + i * 240
        parts.append(f'<rect x="{x}" y="62" width="{card_w}" height="112" rx="12" fill="#161b22" stroke="#30363d"/>')
        parts.append(text(x + 18, 111, f"{int(value):,}", 34, "#79c0ff", "700"))
        parts.append(text(x + 18, 145, label, 12, "#8b949e", "700"))
    parts.append(text(966, 196, f"Updated {datetime.now(timezone.utc).strftime('%Y-%m-%d')} UTC", 10, "#6e7681", "400", "end"))
    write_svg("stats.svg", "".join(parts))


def generate_languages(language_bytes):
    total = sum(language_bytes.values())
    colors = {
        "Python": "#3572A5", "Java": "#b07219", "C++": "#f34b7d",
        "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "Jupyter Notebook": "#DA5B0B",
        "HTML": "#e34c26", "CSS": "#563d7c", "Shell": "#89e051",
        "Go": "#00ADD8", "Rust": "#dea584", "C": "#555555",
    }
    items = sorted(language_bytes.items(), key=lambda item: item[1], reverse=True)[:7]
    w, h = 1000, 390
    parts = [svg_header(w, h, "Most used programming languages by code bytes")]
    parts.append(text(34, 42, "MOST USED LANGUAGES", 16, "#8b949e", "700"))
    if not items or total == 0:
        parts.append(text(40, 110, "No language statistics available yet.", 18))
    else:
        y = 85
        for language, count in items:
            pct = count / total * 100
            parts.append(text(42, y + 15, language, 15, "#c9d1d9", "600"))
            parts.append(text(950, y + 15, f"{pct:.1f}%", 14, "#8b949e", "600", "end"))
            parts.append(f'<rect x="42" y="{y + 27}" width="908" height="13" rx="6" fill="#21262d"/>')
            parts.append(f'<rect x="42" y="{y + 27}" width="{908 * pct / 100:.2f}" height="13" rx="6" fill="{colors.get(language, "#58a6ff")}"/>')
            y += 43
    parts.append(text(42, 365, "Based on GitHub language byte counts across public, non-fork, non-archived repositories; Jupyter Notebook files excluded.", 11, "#6e7681"))
    write_svg("languages.svg", "".join(parts))


def generate_repositories(repos):
    top = sorted(repos, key=lambda repo: (int(repo.get("stargazers_count", 0)), int(repo.get("forks_count", 0))), reverse=True)[:6]
    w, h = 1000, 390
    parts = [svg_header(w, h, "Top repositories by stars")]
    parts.append(text(34, 42, "TOP REPOSITORIES BY STARS", 16, "#8b949e", "700"))
    if not top:
        parts.append(text(42, 110, "No public repositories found.", 18))
    else:
        max_stars = max(1, max(int(repo.get("stargazers_count", 0)) for repo in top))
        y = 83
        for repo in top:
            name = repo.get("name", "repository")
            if len(name) > 31:
                name = name[:28] + "..."
            stars = int(repo.get("stargazers_count", 0))
            forks = int(repo.get("forks_count", 0))
            bar_width = 610 * stars / max_stars if stars else 3
            parts.append(text(42, y + 15, name, 14, "#c9d1d9", "600"))
            parts.append(f'<rect x="330" y="{y}" width="610" height="17" rx="8" fill="#21262d"/>')
            parts.append(f'<rect x="330" y="{y}" width="{bar_width:.2f}" height="17" rx="8" fill="url(#accent)"/>')
            parts.append(text(954, y + 14, f"★ {stars}  ·  forks {forks}", 12, "#8b949e", "600", "end"))
            y += 47
    parts.append(text(42, 365, "Public, non-archived repositories owned by this account; forks excluded.", 11, "#6e7681"))
    write_svg("repositories.svg", "".join(parts))


def generate_activity():
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=365)
    query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays { date contributionCount }
            }
          }
        }
      }
    }
    """
    variables = {
        "login": USERNAME,
        "from": start.isoformat().replace("+00:00", "Z"),
        "to": now.isoformat().replace("+00:00", "Z"),
    }
    w, h = 1000, 390
    parts = [svg_header(w, h, "Monthly GitHub contribution activity over the last 12 months")]
    parts.append(text(34, 42, "CONTRIBUTION ACTIVITY · LAST 12 MONTHS", 16, "#8b949e", "700"))
    try:
        data = graphql(query, variables)
        user = data.get("user")
        if not user:
            raise RuntimeError("GitHub did not return the requested public user")
        calendar = user["contributionsCollection"]["contributionCalendar"]
        totals = defaultdict(int)
        for week in calendar.get("weeks", []):
            for day in week.get("contributionDays", []):
                month = day["date"][:7]
                totals[month] += int(day.get("contributionCount", 0))
        labels = []
        for offset in range(11, -1, -1):
            month_number = now.month - offset
            year_number = now.year
            while month_number <= 0:
                month_number += 12
                year_number -= 1
            labels.append(f"{year_number:04d}-{month_number:02d}")
        values = [totals.get(key, 0) for key in labels]
        max_value = max(values) if values else 0
        max_scale = max(1, max_value)
        chart_x, chart_y, chart_w, chart_h = 70, 100, 860, 205
        for tick in range(5):
            y = chart_y + chart_h - tick * chart_h / 4
            val = round(max_scale * tick / 4)
            parts.append(f'<line x1="{chart_x}" y1="{y:.1f}" x2="{chart_x + chart_w}" y2="{y:.1f}" stroke="#30363d" stroke-dasharray="3 5"/>')
            parts.append(text(chart_x - 12, y + 4, val, 10, "#6e7681", "400", "end"))
        slot = chart_w / max(1, len(labels))
        for i, (label, value) in enumerate(zip(labels, values)):
            bar_h = value / max_scale * chart_h if value else 2
            x = chart_x + i * slot + slot * 0.2
            y = chart_y + chart_h - bar_h
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{slot * 0.6:.1f}" height="{bar_h:.1f}" rx="5" fill="url(#accent)"/>')
            month_label = datetime.strptime(label, "%Y-%m").strftime("%b")
            parts.append(text(x + slot * 0.3, chart_y + chart_h + 23, month_label, 11, "#8b949e", "400", "middle"))
        total = int(calendar.get("totalContributions", sum(values)))
        parts.append(text(42, 75, f"{total:,} contributions in the displayed period", 13, "#79c0ff", "600"))
        parts.append(text(42, 365, "Contribution counts are from GitHub's contribution calendar; private counts depend on profile visibility.", 11, "#6e7681"))
    except Exception as exc:
        parts.append(text(42, 125, "Contribution calendar data could not be retrieved in this run.", 16, "#f0b35a", "600"))
        parts.append(text(42, 155, str(exc)[:130], 11, "#8b949e"))
        parts.append(text(42, 365, "Other profile graphs are generated from GitHub's public repository API.", 11, "#6e7681"))
        print(f"WARNING: contribution graph unavailable: {exc}")
    write_svg("activity.svg", "".join(parts))


def main():
    print(f"Fetching GitHub profile data for {USERNAME}")
    profile = api_get(f"{API}/users/{USERNAME}")
    repos = api_get(f"{API}/users/{USERNAME}/repos?type=owner&per_page=100&sort=updated")
    repos = [r for r in repos if not r.get("fork", False) and not r.get("archived", False)]

    language_bytes = defaultdict(int)
    for repo in repos:
        full_name = repo.get("full_name")
        if not full_name:
            continue
        try:
            languages = api_get(f"{API}/repos/{full_name}/languages")
            for language, count in languages.items():
                # Notebook files are useful in data-science work, but including
                # them in the language mix can hide the actual application code.
                if language.strip().lower() in {"jupyter notebook", "ipython notebook"}:
                    continue
                language_bytes[language] += int(count)
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as exc:
            print(f"WARNING: skipped language data for {full_name}: {exc}")

    generate_stats(profile, repos)
    generate_languages(language_bytes)
    generate_repositories(repos)
    generate_activity()
    print("Generated: stats.svg, languages.svg, repositories.svg, activity.svg")


if __name__ == "__main__":
    main()
