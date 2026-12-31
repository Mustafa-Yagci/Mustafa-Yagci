"""
Daily Cumulative GitHub Repository Views Tracker for Mustafa-Yagci/Mustafa-Yagci.
Merges GitHub's 14-day rolling Traffic API views into data/traffic_history.json
permanently (never losing older days), renders a crisp vector SVG cumulative
views chart at assets/total_views.svg, and updates README.md between
<!-- TRAFFIC:START --> and <!-- TRAFFIC:END -->.
"""

import json
import os
import sys
import urllib.request
import urllib.error
from datetime import datetime, timedelta, timezone

OWNER = "Mustafa-Yagci"
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY_PATH = os.path.join(REPO_ROOT, "data", "traffic_history.json")
SVG_PATH = os.path.join(REPO_ROOT, "assets", "total_views.svg")
README_PATH = os.path.join(REPO_ROOT, "README.md")

START_MARKER = "<!-- TRAFFIC:START -->"
END_MARKER = "<!-- TRAFFIC:END -->"


def gh_get(path, token):
    url = f"https://api.github.com{path}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Mustafa-Yagci-Traffic-Tracker",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def load_history():
    if os.path.exists(HISTORY_PATH):
        with open(HISTORY_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "tracking_started": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "last_updated": "",
        "repos": {},
    }


def save_history(history):
    os.makedirs(os.path.dirname(HISTORY_PATH), exist_ok=True)
    with open(HISTORY_PATH, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, sort_keys=True)
        f.write("\n")


def nice_ceil(val):
    if val <= 10:
        return 10
    mag = 10 ** (len(str(int(val))) - 1)
    for mult in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        cand = int(round(mag * mult))
        if cand >= val:
            return cand
    return int(val * 1.2)


def fmt_short_date(iso_date):
    dt = datetime.strptime(iso_date, "%Y-%m-%d")
    return dt.strftime("%b %d") if dt.year == datetime.now(timezone.utc).year else dt.strftime("%b %d, %y")


def render_svg(dates, cum_views, repo_count, since_day, updated_day):
    W, H = 860, 310
    pad_l, pad_r, pad_t, pad_b = 64, 38, 84, 50
    plot_w = W - pad_l - pad_r
    plot_h = H - pad_t - pad_b

    total_views = cum_views[-1] if cum_views else 0
    y_max = nice_ceil(max(total_views * 1.12, 10))
    n = len(dates)

    def x_at(i):
        if n <= 1:
            return pad_l + plot_w / 2.0
        return pad_l + (i / (n - 1)) * plot_w

    def y_at(v):
        return pad_t + plot_h - (v / y_max) * plot_h

    pts = [(x_at(i), y_at(v)) for i, v in enumerate(cum_views)]
    line_d = " ".join(
        f"{'M' if i == 0 else 'L'} {x:.2f},{y:.2f}" for i, (x, y) in enumerate(pts)
    )
    area_d = (
        f"M {pts[0][0]:.2f},{pad_t + plot_h:.2f} "
        + " ".join(f"L {x:.2f},{y:.2f}" for x, y in pts)
        + f" L {pts[-1][0]:.2f},{pad_t + plot_h:.2f} Z"
    )

    # Horizontal gridlines (5 levels: 0%, 25%, 50%, 75%, 100%)
    grid_svg = []
    for k in range(5):
        frac = k / 4.0
        val = int(round(y_max * frac))
        gy = y_at(val)
        grid_svg.append(
            f'<line x1="{pad_l}" y1="{gy:.2f}" x2="{W - pad_r}" y2="{gy:.2f}" '
            f'stroke="#21262D" stroke-width="1" stroke-dasharray="{"" if k == 0 else "4 4"}"/>'
        )
        grid_svg.append(
            f'<text x="{pad_l - 10}" y="{gy + 4:.2f}" text-anchor="end" '
            f'font-size="11" fill="#8B949E" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">{val:,}</text>'
        )

    # X-axis ticks (up to 6 evenly spaced dates, always including first and last)
    tick_indices = []
    if n <= 6:
        tick_indices = list(range(n))
    else:
        for k in range(6):
            idx = round(k * (n - 1) / 5)
            if idx not in tick_indices:
                tick_indices.append(idx)

    x_ticks_svg = []
    for idx in tick_indices:
        tx = x_at(idx)
        label = fmt_short_date(dates[idx])
        anchor = "start" if idx == 0 else ("end" if idx == n - 1 else "middle")
        x_ticks_svg.append(
            f'<line x1="{tx:.2f}" y1="{pad_t + plot_h}" x2="{tx:.2f}" y2="{pad_t + plot_h + 5}" '
            f'stroke="#30363D" stroke-width="1"/>'
        )
        x_ticks_svg.append(
            f'<text x="{tx:.2f}" y="{pad_t + plot_h + 20}" text-anchor="{anchor}" '
            f'font-size="11" fill="#8B949E" font-family="-apple-system, BlinkMacSystemFont, Segoe UI, Helvetica, Arial, sans-serif">{label}</text>'
        )

    # Data point dots (only draw all dots if <= 45 days; otherwise just highlight the latest point)
    dots_svg = []
    if n <= 45:
        for i, (x, y) in enumerate(pts[:-1]):
            dots_svg.append(
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.6" fill="#0D1117" stroke="#2DD4BF" stroke-width="1.6"/>'
            )

    last_x, last_y = pts[-1]
    callout_x = min(last_x - 8, W - pad_r - 6)
    callout_y = max(last_y - 14, pad_t + 14)

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Cumulative Total GitHub Repository Views: {total_views:,}">
  <defs>
    <linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#14B8A6" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#14B8A6" stop-opacity="0.02"/>
    </linearGradient>
    <filter id="glow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="3" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>

  <!-- Card Background -->
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="#0D1117" stroke="#30363D" stroke-width="1"/>

  <!-- Header -->
  <text x="28" y="34" font-size="16" font-weight="700" fill="#F0F6FC" font-family="-apple-system, BlinkMacSystemFont, Segoe UI, Helvetica, Arial, sans-serif">
    Total Repository Views (All-Time Cumulative)
  </text>
  <text x="28" y="55" font-size="12" fill="#8B949E" font-family="-apple-system, BlinkMacSystemFont, Segoe UI, Helvetica, Arial, sans-serif">
    Tracking {repo_count} public repositories since {since_day} · Auto-updated daily (last sync: {updated_day})
  </text>

  <!-- Total Pill Badge -->
  <rect x="{W - 188}" y="18" width="160" height="40" rx="8" fill="#112A2A" stroke="#14B8A6" stroke-width="1.2"/>
  <text x="{W - 108}" y="35" text-anchor="middle" font-size="17" font-weight="700" fill="#2DD4BF" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">
    {total_views:,}
  </text>
  <text x="{W - 108}" y="50" text-anchor="middle" font-size="10" font-weight="600" fill="#99F6E4" font-family="-apple-system, BlinkMacSystemFont, Segoe UI, Helvetica, Arial, sans-serif">
    TOTAL VIEWS
  </text>

  <!-- Grid & Axes -->
  {"".join(grid_svg)}
  {"".join(x_ticks_svg)}

  <!-- Area & Cumulative Line -->
  <path d="{area_d}" fill="url(#areaGrad)"/>
  <path d="{line_d}" fill="none" stroke="#14B8A6" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
  {"".join(dots_svg)}

  <!-- Latest Point Highlight -->
  <circle cx="{last_x:.2f}" cy="{last_y:.2f}" r="5.5" fill="#2DD4BF" filter="url(#glow)"/>
  <circle cx="{last_x:.2f}" cy="{last_y:.2f}" r="3.2" fill="#FFFFFF"/>
  <text x="{callout_x:.2f}" y="{callout_y:.2f}" text-anchor="end" font-size="12" font-weight="700" fill="#2DD4BF" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">
    {total_views:,}
  </text>
</svg>
"""
    os.makedirs(os.path.dirname(SVG_PATH), exist_ok=True)
    with open(SVG_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)


def main():
    token = os.environ.get("TRAFFIC_TOKEN", "").strip()
    if not token:
        print("ERROR: TRAFFIC_TOKEN environment variable is not set.", file=sys.stderr)
        sys.exit(1)

    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    history = load_history()

    # Fetch all public repos owned by OWNER
    repos = []
    page = 1
    while True:
        batch = gh_get(f"/users/{OWNER}/repos?type=owner&per_page=100&page={page}", token)
        if not batch:
            break
        for r in batch:
            if not r.get("private", False):
                repos.append(r["name"])
        if len(batch) < 100:
            break
        page += 1

    # Merge daily views for each public repo permanently
    for name in sorted(repos):
        try:
            v_data = gh_get(f"/repos/{OWNER}/{name}/traffic/views", token)
        except urllib.error.HTTPError as e:
            print(f"WARN: Could not fetch views for {name}: HTTP {e.code}", file=sys.stderr)
            continue

        repo_hist = history["repos"].setdefault(name, {"views_daily": {}, "clones_daily": {}})
        for item in v_data.get("views", []):
            day = item["timestamp"][:10]
            repo_hist["views_daily"][day] = {
                "count": int(item.get("count", 0)),
                "uniques": int(item.get("uniques", 0)),
            }

    # Aggregate daily total views across ALL tracked repos
    daily_totals = {}
    for rh in history["repos"].values():
        for day, rec in rh.get("views_daily", {}).items():
            daily_totals[day] = daily_totals.get(day, 0) + int(rec.get("count", 0))

    since_day = min(daily_totals.keys()) if daily_totals else today_utc
    end_day = max(max(daily_totals.keys()), today_utc) if daily_totals else today_utc

    history["tracking_started"] = since_day
    history["last_updated"] = today_utc
    save_history(history)

    # Build continuous date range from since_day to end_day and compute cumulative sum
    start_dt = datetime.strptime(since_day, "%Y-%m-%d")
    end_dt = datetime.strptime(end_day, "%Y-%m-%d")
    dates = []
    cum_views = []
    running = 0
    cur = start_dt
    while cur <= end_dt:
        ds = cur.strftime("%Y-%m-%d")
        running += daily_totals.get(ds, 0)
        dates.append(ds)
        cum_views.append(running)
        cur += timedelta(days=1)

    render_svg(dates, cum_views, len(repos), since_day, today_utc)

    # Update README.md with ONLY the cumulative total views graph
    new_block = "\n".join([
        START_MARKER,
        "## 📈 Total Repository Views",
        "",
        '<div align="center">',
        '  <img src="./assets/total_views.svg" alt="Total Repository Views (All-Time Cumulative)" width="100%" />',
        "</div>",
        END_MARKER,
    ])

    with open(README_PATH, "r", encoding="utf-8") as f:
        readme = f.read()

    if START_MARKER not in readme or END_MARKER not in readme:
        print("ERROR: TRAFFIC markers not found in README.md", file=sys.stderr)
        sys.exit(1)

    start_idx = readme.index(START_MARKER)
    end_idx = readme.index(END_MARKER) + len(END_MARKER)
    updated_readme = readme[:start_idx] + new_block + readme[end_idx:]

    with open(README_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(updated_readme)

    print(
        f"Rendered SVG ({len(dates)} days, {len(repos)} repos): "
        f"Total cumulative views since {since_day} = {running}"
    )


if __name__ == "__main__":
    main()
