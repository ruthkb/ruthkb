"""Render README.md from templates/README.md.j2 and data/projects.toml.

    python scripts/generate_readme.py            # offline, uses only the data file
    python scripts/generate_readme.py --github   # also checks every repo exists and
                                                 # adds its language and last push month
    python scripts/generate_readme.py --check    # exit 1 if README.md is out of date

With --github, set GITHUB_TOKEN to avoid the API's low anonymous rate limit.
It also checks that every asset the data file names is in the repo.
Needs Python 3.11+ and jinja2.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tomllib
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

ROOT = Path(__file__).resolve().parents[1]
OWNER = "ruthkb"


def github_repo(name: str) -> dict:
    req = urllib.request.Request(
        f"https://api.github.com/repos/{OWNER}/{name}",
        headers={"Accept": "application/vnd.github+json",
                 "User-Agent": "profile-readme-generator"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"GitHub API: {OWNER}/{name} -> HTTP {e.code}") from e


def enrich(projects: list[dict]) -> None:
    """Add `meta`, e.g. 'Python · updated Dec 2026', from the GitHub API."""
    for p in projects:
        info = github_repo(p["repo"])
        if info.get("private"):
            raise SystemExit(f"{p['repo']} is private: it would be a dead link")
        parts = []
        if info.get("language"):
            parts.append(info["language"])
        if info.get("pushed_at"):
            pushed = datetime.fromisoformat(info["pushed_at"].replace("Z", "+00:00"))
            parts.append(f"updated {pushed:%b %Y}")
        p["meta"] = " · ".join(parts)


def render(data: dict) -> str:
    env = Environment(loader=FileSystemLoader(ROOT / "templates"),
                      undefined=StrictUndefined, keep_trailing_newline=True,
                      autoescape=False)
    out = env.get_template("README.md.j2").render(owner=OWNER, **data)
    return out.lstrip("\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--github", action="store_true",
                    help="fetch repo metadata from the GitHub API")
    ap.add_argument("--check", action="store_true",
                    help="do not write; exit 1 if README.md would change")
    a = ap.parse_args()

    data = tomllib.loads((ROOT / "data" / "projects.toml").read_text(encoding="utf-8"))
    for p in data["research"]:
        p.setdefault("demo", "")
        p.setdefault("meta", "")
        p.setdefault("demo_label", "Demo")
    data.setdefault("feature", {})
    for p in [*data["research"], data["feature"]]:
        for key in ("gallery", "gallery_dark"):
            if p.get(key) and not (ROOT / p[key]).is_file():
                raise SystemExit(f"missing asset: {p[key]}")
    if a.github:
        enrich(data["research"])

    readme = ROOT / "README.md"
    new = render(data)
    old = readme.read_text(encoding="utf-8") if readme.exists() else ""
    if a.check:
        if new != old:
            print("README.md is out of date: run scripts/generate_readme.py")
            sys.exit(1)
        print("README.md is up to date")
        return
    if new == old:
        print("README.md unchanged")
        return
    readme.write_text(new, encoding="utf-8", newline="\n")
    print("README.md written")


if __name__ == "__main__":
    main()
