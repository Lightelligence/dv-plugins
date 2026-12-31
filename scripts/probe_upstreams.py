#!/usr/bin/env python3
"""Probe latest upstream release tags for all plugins in catalog/plugins.json.

Uses `git ls-remote --tags --refs` (pure Python 3 stdlib, no auth required for
public repos) to detect newer semantic release tags (e.g. `v0.8.0`, `xverif-1.1.0`,
`1.2.3`) compared against each plugin's optional pinned `ref` in catalog/plugins.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

from lightelligence_marketplace import CATALOG_PATH, load_catalog

SEMVER_TAG_RE = re.compile(r"^(?:[A-Za-z][A-Za-z0-9._-]*[-/])?v?(\d+)\.(\d+)\.(\d+)$")


def parse_semver_tag(tag: str) -> tuple[int, int, int] | None:
    m = SEMVER_TAG_RE.match(tag.strip())
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def select_latest_release_tag(tags: list[str]) -> str | None:
    scored: list[tuple[tuple[int, int, int], str]] = []
    for tag in tags:
        ver = parse_semver_tag(tag)
        if ver is not None:
            scored.append((ver, tag))
    if not scored:
        return None
    scored.sort(key=lambda item: (item[0], item[1]))
    return scored[-1][1]


def list_remote_tags(git_url: str) -> list[str]:
    proc = subprocess.run(
        ["git", "ls-remote", "--tags", "--refs", git_url],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    tags: list[str] = []
    for line in proc.stdout.splitlines():
        parts = line.split("\t", 1)
        if len(parts) == 2 and parts[1].startswith("refs/tags/"):
            tags.append(parts[1].removeprefix("refs/tags/").strip())
    return tags


def probe_catalog(catalog_path: Path = CATALOG_PATH) -> dict[str, Any]:
    catalog = load_catalog(catalog_path)
    entries: list[dict[str, Any]] = []
    pinned_updates: dict[str, str] = {}
    all_latest_tags: dict[str, str] = {}

    for plugin in catalog["plugins"]:
        name = plugin["name"]
        current_ref = plugin.get("ref")
        tags = list_remote_tags(plugin["gitUrl"])
        latest_tag = select_latest_release_tag(tags)
        if latest_tag:
            all_latest_tags[name] = latest_tag
        needs_pin_update = bool(current_ref and latest_tag and current_ref != latest_tag)
        if needs_pin_update and latest_tag:
            pinned_updates[name] = latest_tag
        entries.append({
            "name": name,
            "repo": plugin.get("repo"),
            "current_ref": current_ref,
            "latest_tag": latest_tag,
            "needs_pin_update": needs_pin_update,
        })

    return {
        "marketplace": catalog["marketplace"],
        "plugins": entries,
        "pinned_updates": pinned_updates,
        "all_latest_tags": all_latest_tags,
        "has_pinned_updates": bool(pinned_updates),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--catalog", type=Path, default=CATALOG_PATH)
    args = ap.parse_args(argv)
    report = probe_catalog(args.catalog)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
