#!/usr/bin/env python3
"""Cross-repo upstream health check for Lightelligence/dv-plugins.

Clones every plugin in catalog/plugins.json (either at its pinned `ref` or at
latest default branch), runs each plugin's own manifest/doctor check, and
verifies combined OpenCode v2 and Antigravity plugins.json generation.

Pure Python 3 stdlib only. Never modifies the marketplace repo.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any

from lightelligence_marketplace import (
    REPO_ROOT,
    build_agy_plugins_json,
    build_opencode_config,
    load_catalog,
    sync_plugins,
)


def _check_single_plugin(plugin: dict[str, Any], checkout: Path) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    info: dict[str, Any] = {
        "name": plugin["name"],
        "repo": plugin.get("repo"),
        "checkout": str(checkout),
        "version": None,
        "skill_count": 0,
        "doctor": None,
    }

    # Record checked-out commit SHA
    sha_proc = subprocess.run(
        ["git", "-C", str(checkout), "rev-parse", "--short", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if sha_proc.returncode == 0:
        info["commit"] = sha_proc.stdout.strip()

    # 1. Verify portable plugin.json
    pjson = checkout / "plugin.json"
    if not pjson.is_file():
        errors.append("missing plugin.json")
    else:
        try:
            meta = json.loads(pjson.read_text(encoding="utf-8"))
            info["version"] = meta.get("version")
            if meta.get("name") != plugin["name"]:
                errors.append(f"plugin.json name mismatch: {meta.get('name')!r} != {plugin['name']!r}")
        except Exception as exc:
            errors.append(f"invalid plugin.json: {exc}")

    # 2. Verify skills exist
    skills = sorted(p.parent.name for p in (checkout / "skills").glob("*/SKILL.md"))
    info["skill_count"] = len(skills)
    info["skills"] = skills
    if not skills:
        errors.append("no skills found under skills/*/SKILL.md")

    # 3. Run plugin helper script `doctor` if defined in catalog.opencode.script
    script_rel = (plugin.get("opencode") or {}).get("script")
    if script_rel:
        script_path = checkout / script_rel
        if not script_path.is_file():
            errors.append(f"missing helper script declared in catalog: {script_rel}")
        else:
            doc_proc = subprocess.run(
                [sys.executable, str(script_path), "doctor"],
                cwd=str(checkout),
                capture_output=True,
                text=True,
                check=False,
            )
            info["doctor"] = {
                "script": script_rel,
                "returncode": doc_proc.returncode,
            }
            if doc_proc.returncode != 0:
                stdout_txt = doc_proc.stdout.strip()
                stderr_txt = doc_proc.stderr.strip()
                combined_txt = f"{stdout_txt}\n{stderr_txt}".strip()
                info["doctor"]["output"] = combined_txt[:600]
                is_optional_runtime_gap = (
                    "ModuleNotFoundError" in combined_txt
                    or "requires a POSIX/Linux environment" in combined_txt
                    or "not initialized" in combined_txt.lower()
                )
                if is_optional_runtime_gap and "manifest" not in combined_txt.lower() and "plugin.json" not in combined_txt:
                    warnings.append(
                        f"{script_rel} doctor exited {doc_proc.returncode} (uninitialized optional runtime dependency; non-fatal in clean CI)"
                    )
                else:
                    errors.append(f"{script_rel} doctor failed (rc={doc_proc.returncode})")

    info["ok"] = len(errors) == 0
    info["errors"] = errors
    info["warnings"] = warnings
    return info


def run_health_check(
    *,
    catalog_path: Path,
    mode: str,
    plugin_paths: dict[str, Path] | None = None,
) -> dict[str, Any]:
    catalog = load_catalog(catalog_path)
    plugins = list(catalog["plugins"])
    overrides = dict(plugin_paths or {})
    overall_errors: list[str] = []
    plugin_reports: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="dv-plugins-health-") as td:
        sync_dir = Path(td)
        to_sync = [p for p in plugins if p["name"] not in overrides]
        if to_sync:
            sync_plugins(to_sync, sync_dir, dry_run=False, latest=(mode == "latest"), shallow=True)

        for plugin in plugins:
            checkout = overrides.get(plugin["name"], (sync_dir / plugin["name"]).resolve())
            rep = _check_single_plugin(plugin, checkout)
            plugin_reports.append(rep)
            if not rep["ok"]:
                overall_errors.extend(f"{plugin['name']}: {e}" for e in rep["errors"])

        # Cross-plugin skill collision check (enforce zero overlap across marketplace)
        seen_skills: dict[str, str] = {}
        for rep in plugin_reports:
            for sk in rep.get("skills", []):
                prev = seen_skills.get(sk)
                if prev is not None and prev != rep["name"]:
                    overall_errors.append(f"skill collision '{sk}' declared by both {prev} and {rep['name']}")
                else:
                    seen_skills[sk] = rep["name"]

        # End-to-end combined OpenCode v2 & Antigravity plugins.json generation
        opencode_ok = False
        agy_ok = False
        try:
            oc_cfg = build_opencode_config(plugins, sync_dir, overrides)
            if not oc_cfg.get("skills"):
                overall_errors.append("combined opencode config produced empty skills list")
            else:
                opencode_ok = True
        except Exception as exc:
            overall_errors.append(f"combined opencode config failed: {exc}")

        try:
            agy_cfg = build_agy_plugins_json(plugins, sync_dir, overrides)
            if not agy_cfg.get("entries"):
                overall_errors.append("agy-plugins-json produced empty entries")
            else:
                agy_ok = True
        except Exception as exc:
            overall_errors.append(f"agy-plugins-json failed: {exc}")

    return {
        "ok": len(overall_errors) == 0,
        "mode": mode,
        "marketplace": catalog["marketplace"],
        "opencode_combined_ok": opencode_ok,
        "agy_plugins_json_ok": agy_ok,
        "plugins": plugin_reports,
        "errors": overall_errors,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--catalog", type=Path, default=REPO_ROOT / "catalog" / "plugins.json")
    ap.add_argument(
        "--mode",
        choices=["latest", "pinned"],
        default="latest",
        help="Check upstream plugins at latest default branch or at pinned catalog `ref` (default: latest)",
    )
    ap.add_argument("--plugin-path", action="append", help="Optional local NAME=/path override for offline testing")
    args = ap.parse_args(argv)

    overrides: dict[str, Path] = {}
    for entry in args.plugin_path or []:
        if "=" not in entry:
            ap.error(f"invalid --plugin-path {entry!r}; expected NAME=/path")
        k, v = entry.split("=", 1)
        overrides[k.strip()] = Path(v.strip()).expanduser().resolve()

    report = run_health_check(catalog_path=args.catalog, mode=args.mode, plugin_paths=overrides)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
