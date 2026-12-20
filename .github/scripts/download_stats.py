#!/usr/bin/env python3
"""Daily backup of GitHub release download counts for the Release Downloads widget.

Reads the latest release of each repo from the GitHub API, adds up download_count
over its uploaded assets, and records it in downloads.json under the day it stands for
(the date in America/Los_Angeles, 6 hours before the run, so a late run still lands on
the right day). The file has the same shape as the widget's data.json, so it can be
imported straight back into the widget:

  {"at": "...Z", "days": [{"day": "YYYY-MM-DD", "kb": 13, "al": 386, "ko": 37, "lo": 0,
                            "tags": {"kb": "v0.5.0", ...}}, ...]}   newest first

A repo that cannot be read is written as -1 (unknown), never as an old number.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

OWNER = "frozenmartini"
REPOS = {  # widget code -> repo name
    "kb": "kitbash",
    "al": "works-with-alexa",
    "ko": "kohler-anthem-plus",
    "lo": "Lockly-GATTspeed",
}
ZONE = ZoneInfo("America/Los_Angeles")


def get(url):
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "download-stats-backup",
        "Cache-Control": "no-cache",
    })
    token = os.environ.get("GH_TOKEN")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def latest_release(repo):
    base = f"https://api.github.com/repos/{OWNER}/{repo}/releases"
    try:
        return get(base + "/latest")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    for rel in get(base + "?per_page=20"):  # no "latest" (only drafts or prereleases?): first published release
        if not rel.get("draft") and not rel.get("prerelease"):
            return rel
    return None


def main(path):
    now = datetime.now(timezone.utc)
    day = (now.astimezone(ZONE) - timedelta(hours=6)).date().isoformat()
    entry, tags = {"day": day}, {}
    for code, repo in REPOS.items():
        try:
            rel = latest_release(repo)
            if rel is None:
                entry[code] = 0
                continue
            entry[code] = sum(int(a.get("download_count") or 0) for a in rel.get("assets") or [])
            tags[code] = rel.get("tag_name")
        except Exception as e:  # unknown, never a guess
            print(f"{repo}: {e}", file=sys.stderr)
            entry[code] = -1
    entry["tags"] = tags

    try:
        with open(path) as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        data = {}
    days = [d for d in data.get("days", []) if isinstance(d, dict) and d.get("day") != day]
    days.append(entry)
    days.sort(key=lambda d: d["day"], reverse=True)
    out = {"at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "days": days}
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(json.dumps(entry))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "downloads.json")
