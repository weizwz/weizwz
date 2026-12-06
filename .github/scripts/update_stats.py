import json
import os
import urllib.request

USERNAME = os.environ.get("GITHUB_ACTOR", "weizwz")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

THEMES = {
    "light": {
        "card_bg": "#f8fafc",
        "card_inner": "#ffffff",
        "border": "#e2e8f0",
        "text": "#0f172a",
        "text_muted": "#475569",
        "text_subtle": "#64748b",
        "accent": "#2563eb",
        "bar_bg": "#e2e8f0",
    },
    "dark": {
        "card_bg": "#161b22",
        "card_inner": "#0d1117",
        "border": "#30363d",
        "text": "#f0f6fc",
        "text_muted": "#8b949e",
        "text_subtle": "#6e7681",
        "accent": "#38bdf8",
        "bar_bg": "#21262d",
    },
}

MONO = 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace'
SANS = 'ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif'

DEFAULT_STATS = {
    "stars": 192,
    "repos": 36,
    "followers": 19,
    "commits": 420,
    "languages": [
        ("TypeScript", "#3178c6", 38.5),
        ("Vue", "#42b883", 28.2),
        ("JavaScript", "#f7df1e", 16.4),
        ("CSS", "#563d7c", 9.1),
        ("HTML", "#e34c26", 4.8),
        ("Other", "#64748b", 3.0),
    ],
}


def fetch_github_stats():
    if not TOKEN:
        return DEFAULT_STATS

    query = """
    query($login: String!) {
      user(login: $login) {
        followers { totalCount }
        contributionsCollection { totalCommitContributions restrictedContributionsCount }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
          totalCount
          nodes {
            stargazerCount
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name color }
              }
            }
          }
        }
      }
    }
    """
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "weizwz-stats-updater",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    user = payload["data"]["user"]
    repos = user["repositories"]["nodes"]
    stars = sum(r["stargazerCount"] for r in repos)
    commits = (
        user["contributionsCollection"]["totalCommitContributions"]
        + user["contributionsCollection"]["restrictedContributionsCount"]
    )

    lang_totals = {}
    lang_colors = {}
    for r in repos:
        for edge in r["languages"]["edges"]:
            name = edge["node"]["name"]
            color = edge["node"]["color"] or "#64748b"
            lang_totals[name] = lang_totals.get(name, 0) + edge["size"]
            lang_colors[name] = color

    total_bytes = sum(lang_totals.values()) or 1
    sorted_langs = sorted(lang_totals.items(), key=lambda x: x[1], reverse=True)
    top5 = sorted_langs[:5]
    other_bytes = sum(size for _, size in sorted_langs[5:])

    langs = [(name, lang_colors[name], round(size / total_bytes * 100, 1)) for name, size in top5]
    if other_bytes > 0:
        langs.append(("Other", "#64748b", round(other_bytes / total_bytes * 100, 1)))

    return {
        "stars": stars,
        "repos": user["repositories"]["totalCount"],
        "followers": user["followers"]["totalCount"],
        "commits": commits,
        "languages": langs,
    }


def render_svg(stats, mode, t):
    metrics = [
        ("TOTAL STARS", str(stats["stars"]), "#fbbf24"),
        ("REPOSITORIES", str(stats["repos"]), t["accent"]),
        ("COMMITS (1Y)", str(stats["commits"]), "#10b981"),
        ("FOLLOWERS", str(stats["followers"]), "#a855f7"),
    ]
    metric_cards = []
    for idx, (label, val, dot_color) in enumerate(metrics):
        r, c = idx // 2, idx % 2
        x = 16 + c * 194
        y = 40 + r * 44
        metric_cards.append(
            f'<rect x="{x}" y="{y}" width="184" height="36" rx="8" fill="{t["card_inner"]}" stroke="{t["border"]}"/>'
            f'<circle cx="{x+14}" cy="{y+18}" r="3.5" fill="{dot_color}"/>'
            f'<text x="{x+25}" y="{y+21.5}" font-family=\'{MONO}\' font-size="10" fill="{t["text_subtle"]}">{label}</text>'
            f'<text x="{x+172}" y="{y+22.5}" text-anchor="end" font-family=\'{SANS}\' font-size="14" font-weight="700" fill="{t["text"]}">{val}</text>'
        )

    bar_x, bar_y, bar_w, bar_h = 444, 46, 378, 10
    total_pct = sum(p for _, _, p in stats["languages"]) or 100
    segments = []
    cur_x = bar_x
    for i, (_, color, pct) in enumerate(stats["languages"]):
        w = (bar_x + bar_w - cur_x) if i == len(stats["languages"]) - 1 else max(4, round(bar_w * (pct / total_pct)))
        segments.append(f'<rect x="{cur_x}" y="{bar_y}" width="{w}" height="{bar_h}" fill="{color}"/>')
        cur_x += w

    legend_items = []
    for idx, (name, color, pct) in enumerate(stats["languages"][:6]):
        r, c = idx // 3, idx % 3
        x = 444 + c * 128
        y = 78 + r * 26
        legend_items.append(
            f'<rect x="{x}" y="{y-7}" width="8" height="8" rx="2.5" fill="{color}"/>'
            f'<text x="{x+14}" y="{y+0.5}" font-family=\'{MONO}\' font-size="10.5" font-weight="600" fill="{t["text"]}">{name}</text>'
            f'<text x="{x+14}" y="{y+13}" font-family=\'{MONO}\' font-size="9.5" fill="{t["text_subtle"]}">{pct}%</text>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="840" height="134" viewBox="0 0 840 134" fill="none">
  <defs>
    <clipPath id="lang-bar-{mode}">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5"/>
    </clipPath>
  </defs>

  <!-- Left: Overview Bento -->
  <rect x="0.5" y="0.5" width="413" height="133" rx="12" fill="{t["card_bg"]}" stroke="{t["border"]}"/>
  <text x="16" y="25" font-family='{MONO}' font-size="10.5" font-weight="700" letter-spacing="0.8" fill="{t["text_subtle"]}">GITHUB OVERVIEW</text>
  {"".join(metric_cards)}

  <!-- Right: Top Languages Bento -->
  <rect x="426.5" y="0.5" width="413" height="133" rx="12" fill="{t["card_bg"]}" stroke="{t["border"]}"/>
  <text x="444" y="25" font-family='{MONO}' font-size="10.5" font-weight="700" letter-spacing="0.8" fill="{t["text_subtle"]}">TOP LANGUAGES</text>
  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" fill="{t["bar_bg"]}"/>
  <g clip-path="url(#lang-bar-{mode})">
    {"".join(segments)}
  </g>
  {"".join(legend_items)}
</svg>
'''


def main():
    os.makedirs("img", exist_ok=True)
    stats = fetch_github_stats()
    for mode, theme in THEMES.items():
        with open(f"img/stats-{mode}.svg", "w", encoding="utf-8") as f:
            f.write(render_svg(stats, mode, theme))


if __name__ == "__main__":
    main()
