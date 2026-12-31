"""
Daily GitHub Repository Traffic Tracker for Mustafa-Yagci/Mustafa-Yagci.
Merges GitHub's 14-day rolling Traffic API data into data/traffic_history.json
so historical views/clones are preserved permanently, then updates README.md
between <!-- TRAFFIC:START --> and <!-- TRAFFIC:END -->.
"""

import json
import os
import sys
import urllib.request
import urllib.error
from datetime import datetime, timezone

OWNER = "Mustafa-Yagci"
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY_PATH = os.path.join(REPO_ROOT, "data", "traffic_history.json")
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

    rolling_rows = []
    tot_14_views = 0
    tot_14_uviews = 0
    tot_14_clones = 0
    tot_14_uclones = 0

    for name in sorted(repos):
        try:
            v_data = gh_get(f"/repos/{OWNER}/{name}/traffic/views", token)
            c_data = gh_get(f"/repos/{OWNER}/{name}/traffic/clones", token)
        except urllib.error.HTTPError as e:
            print(f"WARN: Could not fetch traffic for {name}: HTTP {e.code}", file=sys.stderr)
            continue

        repo_hist = history["repos"].setdefault(name, {"views_daily": {}, "clones_daily": {}})

        for item in v_data.get("views", []):
            day = item["timestamp"][:10]
            repo_hist["views_daily"][day] = {
                "count": int(item.get("count", 0)),
                "uniques": int(item.get("uniques", 0)),
            }

        for item in c_data.get("clones", []):
            day = item["timestamp"][:10]
            repo_hist["clones_daily"][day] = {
                "count": int(item.get("count", 0)),
                "uniques": int(item.get("uniques", 0)),
            }

        v14 = int(v_data.get("count", 0))
        vu14 = int(v_data.get("uniques", 0))
        c14 = int(c_data.get("count", 0))
        cu14 = int(c_data.get("uniques", 0))

        all_v = sum(d["count"] for d in repo_hist["views_daily"].values())
        all_c = sum(d["count"] for d in repo_hist["clones_daily"].values())

        tot_14_views += v14
        tot_14_uviews += vu14
        tot_14_clones += c14
        tot_14_uclones += cu14

        rolling_rows.append((name, v14, vu14, c14, cu14, all_v, all_c))

    # Determine earliest recorded day across all repos
    all_days = []
    for rh in history["repos"].values():
        all_days.extend(rh["views_daily"].keys())
        all_days.extend(rh["clones_daily"].keys())
    since_day = min(all_days) if all_days else today_utc
    history["tracking_started"] = since_day
    history["last_updated"] = today_utc
    save_history(history)

    tot_all_views = sum(r[5] for r in rolling_rows)
    tot_all_clones = sum(r[6] for r in rolling_rows)
    rolling_rows.sort(key=lambda x: (x[1], x[5], x[3]), reverse=True)

    # Build Markdown block
    since_badge = since_day.replace("-", "--")
    updated_badge = today_utc.replace("-", "--")

    lines = [
        START_MARKER,
        "## 📊 Repository Traffic (Auto-Updated Daily)",
        "",
        '<div align="center">',
        "",
        f"![Public Repos](https://img.shields.io/badge/Public_Repos-{len(rolling_rows)}-0F172A?style=flat-square&logo=github&logoColor=white)",
        f"![14-Day Views](https://img.shields.io/badge/14--Day_Views-{tot_14_views}_({tot_14_uviews}_Unique)-0D9488?style=flat-square)",
        f"![14-Day Clones](https://img.shields.io/badge/14--Day_Clones-{tot_14_clones}_({tot_14_uclones}_Unique)-1B2A4A?style=flat-square)",
        f"![Cumulative Views](https://img.shields.io/badge/Total_Views_Since_{since_badge}-{tot_all_views}-D97706?style=flat-square)",
        f"![Cumulative Clones](https://img.shields.io/badge/Total_Clones_Since_{since_badge}-{tot_all_clones}-6F42C1?style=flat-square)",
        f"![Last Updated](https://img.shields.io/badge/Updated-{updated_badge}-475569?style=flat-square)",
        "",
        "</div>",
        "",
        "<details>",
        f"<summary><b>View per-repository breakdown ({len(rolling_rows)} public repos | rolling 14d &amp; cumulative since {since_day})</b></summary>",
        "",
        "| Repository | Views (14d) | Unique Visitors (14d) | Clones (14d) | Total Views | Total Clones |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]

    for name, v14, vu14, c14, cu14, all_v, all_c in rolling_rows:
        lines.append(
            f"| [{name}](https://github.com/{OWNER}/{name}) | {v14} | {vu14} | {c14} | {all_v} | {all_c} |"
        )

    lines.extend([
        f"| **Total ({len(rolling_rows)} Public Repos)** | **{tot_14_views}** | **{tot_14_uviews}** | **{tot_14_clones}** | **{tot_all_views}** | **{tot_all_clones}** |",
        "",
        "</details>",
        END_MARKER,
    ])

    new_block = "\n".join(lines)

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
        f"Updated traffic ({len(rolling_rows)} repos): "
        f"14d={tot_14_views} views / {tot_14_clones} clones | "
        f"Total since {since_day}={tot_all_views} views / {tot_all_clones} clones"
    )


if __name__ == "__main__":
    main()
