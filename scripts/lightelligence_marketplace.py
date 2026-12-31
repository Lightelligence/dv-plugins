#!/usr/bin/env python3
"""Unified Lightelligence Plugin Marketplace CLI.

Supports Codex, Claude Code, Antigravity CLI (`agy`), and OpenCode v2 using
Python 3.9+ stdlib only. Never silently overwrites existing user config files.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = REPO_ROOT / "catalog" / "plugins.json"
CODEX_MARKETPLACE_PATH = REPO_ROOT / ".agents" / "plugins" / "marketplace.json"
CLAUDE_MARKETPLACE_PATH = REPO_ROOT / ".claude-plugin" / "marketplace.json"
PLUGIN_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_INSTALL_POLICIES = {"AVAILABLE", "INSTALLED_BY_DEFAULT", "NOT_AVAILABLE"}
ALLOWED_AUTH_POLICIES = {"ON_INSTALL", "ON_USE", "NONE"}


def default_sync_dir() -> Path:
    xdg_data = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg_data).expanduser() if xdg_data else Path.home() / ".local" / "share"
    return base / "lightelligence-plugins"


def load_catalog(path: Path = CATALOG_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_codex_marketplace(catalog: dict[str, Any]) -> dict[str, Any]:
    owner_name = catalog["owner"]["name"]
    plugins = []
    for item in catalog["plugins"]:
        entry: dict[str, Any] = {
            "name": item["name"],
            "displayName": item.get("displayName", item["name"]),
            "description": item["description"],
            "author": {"name": owner_name},
            "homepage": item["homepage"],
            "source": {
                "source": "url",
                "url": item["gitUrl"],
            },
            "policy": item.get(
                "policy",
                {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
            ),
            "category": item.get("codexCategory", "Developer Tools"),
        }
        if item.get("ref"):
            entry["source"]["ref"] = item["ref"]
        if item.get("sha"):
            entry["source"]["sha"] = item["sha"]
        plugins.append(entry)
    return {
        "name": catalog["marketplace"],
        "interface": {
            "displayName": catalog.get("displayName", catalog["marketplace"]),
        },
        "plugins": plugins,
    }


def build_claude_marketplace(catalog: dict[str, Any]) -> dict[str, Any]:
    owner = dict(catalog["owner"])
    plugins = []
    for item in catalog["plugins"]:
        source: dict[str, Any] = {
            "source": "url",
            "url": item["gitUrl"],
        }
        if item.get("ref"):
            source["ref"] = item["ref"]
        if item.get("sha"):
            source["sha"] = item["sha"]
        plugins.append(
            {
                "name": item["name"],
                "source": source,
                "description": item["description"],
                "author": {"name": owner["name"]},
                "category": item.get("claudeCategory", "development"),
                "homepage": item["homepage"],
            }
        )
    return {
        "name": catalog["marketplace"],
        "owner": owner,
        "metadata": {
            "description": catalog["description"],
        },
        "plugins": plugins,
    }


def write_generated_manifests(repo_root: Path = REPO_ROOT) -> None:
    catalog = load_catalog(repo_root / "catalog" / "plugins.json")
    codex_path = repo_root / ".agents" / "plugins" / "marketplace.json"
    claude_path = repo_root / ".claude-plugin" / "marketplace.json"
    codex_path.parent.mkdir(parents=True, exist_ok=True)
    claude_path.parent.mkdir(parents=True, exist_ok=True)
    codex_path.write_text(json.dumps(build_codex_marketplace(catalog), indent=2) + "\n", encoding="utf-8")
    claude_path.write_text(json.dumps(build_claude_marketplace(catalog), indent=2) + "\n", encoding="utf-8")


def validate_repo(repo_root: Path = REPO_ROOT) -> list[str]:
    errors: list[str] = []
    catalog_file = repo_root / "catalog" / "plugins.json"
    codex_file = repo_root / ".agents" / "plugins" / "marketplace.json"
    claude_file = repo_root / ".claude-plugin" / "marketplace.json"

    for required in (catalog_file, codex_file, claude_file):
        if not required.is_file():
            errors.append(f"missing required file: {required.relative_to(repo_root)}")
    if errors:
        return errors

    try:
        catalog = load_catalog(catalog_file)
    except Exception as exc:
        return [f"invalid catalog JSON: {exc}"]

    marketplace_name = catalog.get("marketplace", "")
    if not isinstance(marketplace_name, str) or not PLUGIN_NAME_RE.match(marketplace_name):
        errors.append(f"invalid marketplace name: {marketplace_name!r}")

    plugins = catalog.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        errors.append("catalog.plugins must be a non-empty list")
        return errors

    seen: set[str] = set()
    for idx, item in enumerate(plugins):
        name = item.get("name", "")
        if not isinstance(name, str) or not PLUGIN_NAME_RE.match(name):
            errors.append(f"plugins[{idx}].name invalid: {name!r}")
        elif name in seen:
            errors.append(f"duplicate plugin name: {name!r}")
        seen.add(name)

        git_url = item.get("gitUrl", "")
        if not isinstance(git_url, str) or not git_url.startswith(("https://", "ssh://", "git@")):
            errors.append(f"plugins[{idx}].gitUrl must be a git URL: {git_url!r}")

        homepage = item.get("homepage", "")
        if not isinstance(homepage, str) or not homepage.startswith("https://"):
            errors.append(f"plugins[{idx}].homepage must start with https://: {homepage!r}")

        policy = item.get("policy", {})
        if policy.get("installation") not in ALLOWED_INSTALL_POLICIES:
            errors.append(f"plugins[{idx}].policy.installation invalid: {policy.get('installation')!r}")
        if policy.get("authentication") not in ALLOWED_AUTH_POLICIES:
            errors.append(f"plugins[{idx}].policy.authentication invalid: {policy.get('authentication')!r}")

        ref = item.get("ref")
        if ref is not None and (not isinstance(ref, str) or not ref.strip() or any(c.isspace() for c in ref)):
            errors.append(f"plugins[{idx}].ref must be a non-empty git ref without whitespace: {ref!r}")

    try:
        actual_codex = json.loads(codex_file.read_text(encoding="utf-8"))
        expected_codex = build_codex_marketplace(catalog)
        if actual_codex != expected_codex:
            errors.append(
                ".agents/plugins/marketplace.json is out of sync with catalog/plugins.json "
                "(run `python3 scripts/lightelligence_marketplace.py generate`)"
            )
    except Exception as exc:
        errors.append(f"invalid Codex marketplace JSON: {exc}")

    try:
        actual_claude = json.loads(claude_file.read_text(encoding="utf-8"))
        expected_claude = build_claude_marketplace(catalog)
        if actual_claude != expected_claude:
            errors.append(
                ".claude-plugin/marketplace.json is out of sync with catalog/plugins.json "
                "(run `python3 scripts/lightelligence_marketplace.py generate`)"
            )
    except Exception as exc:
        errors.append(f"invalid Claude Code marketplace JSON: {exc}")

    return errors


def select_plugins(catalog: dict[str, Any], names: list[str], select_all: bool) -> list[dict[str, Any]]:
    by_name = {item["name"]: item for item in catalog["plugins"]}
    if select_all or not names:
        return list(catalog["plugins"])
    selected: list[dict[str, Any]] = []
    for name in names:
        if name not in by_name:
            known = ", ".join(sorted(by_name))
            raise ValueError(f"unknown plugin {name!r}; available: {known}")
        selected.append(by_name[name])
    return selected


def parse_plugin_paths(entries: list[str] | None) -> dict[str, Path]:
    overrides: dict[str, Path] = {}
    for entry in entries or []:
        if "=" not in entry:
            raise ValueError(f"invalid --plugin-path {entry!r}; expected NAME=/path/to/checkout")
        name, raw_path = entry.split("=", 1)
        name = name.strip()
        if not name or not raw_path.strip():
            raise ValueError(f"invalid --plugin-path {entry!r}; expected NAME=/path/to/checkout")
        overrides[name] = Path(raw_path).expanduser().resolve()
    return overrides


def parse_ref_overrides(entries: list[str] | None) -> dict[str, str]:
    overrides: dict[str, str] = {}
    for entry in entries or []:
        if "=" not in entry:
            raise ValueError(f"invalid --ref {entry!r}; expected NAME=GIT_REF")
        name, ref = entry.split("=", 1)
        name, ref = name.strip(), ref.strip()
        if not name or not ref or any(c.isspace() for c in ref):
            raise ValueError(f"invalid --ref {entry!r}; expected NAME=GIT_REF without whitespace")
        overrides[name] = ref
    return overrides


def pin_catalog_refs(
    pins: dict[str, str],
    unpins: list[str] | None = None,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    catalog_file = repo_root / "catalog" / "plugins.json"
    catalog = load_catalog(catalog_file)
    by_name = {item["name"]: item for item in catalog["plugins"]}
    for name in list(pins) + list(unpins or []):
        if name not in by_name:
            raise ValueError(f"unknown plugin {name!r}; available: {', '.join(sorted(by_name))}")
    for name, ref in pins.items():
        by_name[name]["ref"] = ref
    for name in unpins or []:
        by_name[name].pop("ref", None)
        by_name[name].pop("sha", None)
    catalog_file.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
    write_generated_manifests(repo_root)
    return catalog


def resolve_plugin_checkout(
    plugin: dict[str, Any],
    sync_dir: Path,
    overrides: dict[str, Path],
) -> Path:
    if plugin["name"] in overrides:
        return overrides[plugin["name"]]
    return (sync_dir / plugin["name"]).resolve()


def sync_plugins(
    plugins: list[dict[str, Any]],
    sync_dir: Path,
    dry_run: bool = False,
    *,
    latest: bool = False,
    ref_overrides: dict[str, str] | None = None,
    shallow: bool = False,
) -> list[dict[str, Any]]:
    resolved_dir = sync_dir.expanduser().resolve()
    overrides = ref_overrides or {}
    results: list[dict[str, Any]] = []
    if not dry_run:
        resolved_dir.mkdir(parents=True, exist_ok=True)
    for plugin in plugins:
        dest = resolved_dir / plugin["name"]
        target_ref = overrides.get(plugin["name"]) or (None if latest else plugin.get("ref"))
        cmds: list[list[str]] = []
        if (dest / ".git").exists():
            if target_ref:
                cmds.append(["git", "-C", str(dest), "fetch", "--tags", "--force", "origin"])
                cmds.append(["git", "-C", str(dest), "checkout", "--detach", target_ref])
                action = f"checkout({target_ref})"
            else:
                cmds.append(["git", "-C", str(dest), "pull", "--ff-only"])
                action = "update"
        else:
            if target_ref:
                cmds.append(["git", "clone", "--branch", target_ref, "--depth", "1", plugin["gitUrl"], str(dest)])
                action = f"clone({target_ref})"
            elif shallow:
                cmds.append(["git", "clone", "--depth", "1", plugin["gitUrl"], str(dest)])
                action = "clone(shallow)"
            else:
                cmds.append(["git", "clone", plugin["gitUrl"], str(dest)])
                action = "clone"
        results.append(
            {
                "plugin": plugin["name"],
                "action": action,
                "ref": target_ref or "HEAD",
                "path": str(dest),
                "command": cmds[-1],
                "commands": cmds,
            }
        )
        if not dry_run:
            for cmd in cmds:
                subprocess.run(cmd, check=True)
    return results


def _dedup_extend(target: list[str], items: list[str]) -> None:
    seen = set(target)
    for item in items:
        if item not in seen:
            target.append(item)
            seen.add(item)


def _resolve_opencode_fragment(plugin: dict[str, Any], checkout: Path) -> dict[str, Any]:
    if not checkout.is_dir():
        raise ValueError(
            f"plugin checkout for {plugin['name']!r} not found at {checkout}; "
            "run `sync` first or pass `--plugin-path`"
        )
    spec = plugin.get("opencode", {})
    script_rel = spec.get("script")
    if script_rel:
        script_path = checkout / script_rel
        if script_path.is_file():
            args = [sys.executable, str(script_path), *spec.get("args", ["opencode"])]
            proc = subprocess.run(args, capture_output=True, text=True, check=False)
            if proc.returncode == 0 and proc.stdout.strip():
                return json.loads(proc.stdout)
            if not spec.get("fallback"):
                raise subprocess.CalledProcessError(proc.returncode, args, output=proc.stdout, stderr=proc.stderr)

    fallback = spec.get("fallback", {})
    fragment: dict[str, Any] = {"$schema": "https://opencode.ai/config.json"}
    if fallback.get("skills"):
        fragment["skills"] = [str((checkout / rel).resolve()) for rel in fallback["skills"]]
    if fallback.get("instructions"):
        instructions = [
            str((checkout / rel).resolve())
            for rel in fallback["instructions"]
            if (checkout / rel).is_file()
        ]
        if instructions:
            fragment["instructions"] = instructions
    if fallback.get("mcp"):
        mcp_copy = copy.deepcopy(fallback["mcp"])
        for server in mcp_copy.get("servers", {}).values():
            if isinstance(server.get("command"), list):
                resolved_cmd = []
                for idx, token in enumerate(server["command"]):
                    if token == "${PYTHON}":
                        resolved_cmd.append(sys.executable)
                    elif idx > 0 and (checkout / token).exists():
                        resolved_cmd.append(str((checkout / token).resolve()))
                    else:
                        resolved_cmd.append(token)
                server["command"] = resolved_cmd
        fragment["mcp"] = mcp_copy
    return fragment


def build_opencode_config(
    plugins: list[dict[str, Any]],
    sync_dir: Path,
    overrides: dict[str, Path],
    base_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    merged: dict[str, Any] = copy.deepcopy(base_config) if base_config is not None else {}
    merged.setdefault("$schema", "https://opencode.ai/config.json")

    skills_list: list[str] = []
    if isinstance(merged.get("skills"), list):
        _dedup_extend(skills_list, [str(s) for s in merged["skills"]])
    elif isinstance(merged.get("skills"), dict) and isinstance(merged["skills"].get("paths"), list):
        _dedup_extend(skills_list, [str(s) for s in merged["skills"]["paths"]])

    instructions_list: list[str] = []
    if isinstance(merged.get("instructions"), list):
        _dedup_extend(instructions_list, [str(i) for i in merged["instructions"]])

    mcp_section = merged.get("mcp")
    if mcp_section is not None and not isinstance(mcp_section, dict):
        raise ValueError("existing OpenCode config has non-object `mcp` section")
    mcp_servers: dict[str, Any] = {}
    if isinstance(mcp_section, dict) and isinstance(mcp_section.get("servers"), dict):
        mcp_servers = copy.deepcopy(mcp_section["servers"])

    for plugin in plugins:
        checkout = resolve_plugin_checkout(plugin, sync_dir, overrides)
        frag = _resolve_opencode_fragment(plugin, checkout)
        if isinstance(frag.get("skills"), list):
            _dedup_extend(skills_list, [str(s) for s in frag["skills"]])
        if isinstance(frag.get("instructions"), list):
            _dedup_extend(instructions_list, [str(i) for i in frag["instructions"]])
        frag_servers = frag.get("mcp", {}).get("servers", {})
        if isinstance(frag_servers, dict):
            for srv_name, srv_cfg in frag_servers.items():
                mcp_servers[srv_name] = srv_cfg

    if skills_list:
        merged["skills"] = skills_list
    if instructions_list:
        merged["instructions"] = instructions_list
    if mcp_servers:
        merged.setdefault("mcp", {})
        merged["mcp"]["servers"] = mcp_servers
    return merged


def build_agy_plugins_json(
    plugins: list[dict[str, Any]],
    sync_dir: Path,
    overrides: dict[str, Path],
) -> dict[str, Any]:
    entries = []
    seen_parents: set[str] = set()
    # Group plugins that share the same parent directory using include_only
    by_parent: dict[Path, list[str]] = {}
    for plugin in plugins:
        checkout = resolve_plugin_checkout(plugin, sync_dir, overrides)
        parent = checkout.parent
        by_parent.setdefault(parent, []).append(checkout.name)
    for parent, names in by_parent.items():
        key = str(parent)
        if key in seen_parents:
            continue
        seen_parents.add(key)
        entries.append(
            {
                "path": key,
                "include_only": names,
            }
        )
    return {"entries": entries}


def install_commands_for_client(
    client: str,
    catalog: dict[str, Any],
    plugins: list[dict[str, Any]],
    from_dir: Path | None = None,
) -> list[list[str]]:
    mkt = catalog["marketplace"]
    mkt_repo = catalog["repository"].removeprefix("https://github.com/").removesuffix(".git")
    cmds: list[list[str]] = []
    if client == "agy":
        for plugin in plugins:
            target = (
                str((from_dir.expanduser().resolve() / plugin["name"]))
                if from_dir is not None
                else plugin["homepage"]
            )
            cmds.append(["agy", "plugin", "install", target])
    elif client == "codex":
        cmds.append(["codex", "plugin", "marketplace", "add", mkt_repo])
        for plugin in plugins:
            cmds.append(["codex", "plugin", "add", f"{plugin['name']}@{mkt}"])
    elif client == "claude":
        cmds.append(["claude", "plugin", "marketplace", "add", mkt_repo])
        for plugin in plugins:
            cmds.append(["claude", "plugin", "install", f"{plugin['name']}@{mkt}"])
    else:
        raise ValueError(f"unsupported command client: {client!r}")
    return cmds


def _format_cmd(cmd: list[str]) -> str:
    return " ".join(shlex.quote(part) for part in cmd)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="list plugins in the Lightelligence marketplace")
    p_list.add_argument("--json", action="store_true", help="output catalog as JSON")

    p_sync = sub.add_parser("sync", help="clone or update plugin checkouts locally (respects catalog `ref` unless --latest)")
    p_sync.add_argument("plugins", nargs="*", help="plugin names (defaults to all)")
    p_sync.add_argument("--all", action="store_true", help="sync all cataloged plugins")
    p_sync.add_argument("--dir", type=Path, default=default_sync_dir(), help="local directory for plugin checkouts")
    p_sync.add_argument("--latest", action="store_true", help="ignore pinned catalog `ref` and track latest default branch")
    p_sync.add_argument("--ref", action="append", help="override git ref per plugin (NAME=TAG_OR_BRANCH)")
    p_sync.add_argument("--dry-run", action="store_true", help="print git commands without executing")

    p_pin = sub.add_parser("pin", help="pin or unpin plugin `ref` tags in catalog/plugins.json and regenerate manifests")
    p_pin.add_argument("specs", nargs="*", help="NAME=GIT_REF pairs to pin (e.g. dv-methodology-kit=v0.8.0)")
    p_pin.add_argument("--unpin", action="append", default=[], help="plugin name(s) to unpin back to default branch")

    p_install = sub.add_parser("install", help="install plugins for a specific agent client")
    p_install.add_argument("--client", required=True, choices=["agy", "codex", "claude", "opencode"])
    p_install.add_argument("plugins", nargs="*", help="plugin names (defaults to all)")
    p_install.add_argument("--all", action="store_true", help="install all cataloged plugins")
    p_install.add_argument("--dir", type=Path, default=default_sync_dir(), help="local checkout directory (for opencode or local agy)")
    p_install.add_argument("--from-dir", type=Path, default=None, help="install agy plugins from local synced directory")
    p_install.add_argument("--plugin-path", action="append", help="explicit NAME=/path/to/checkout override")
    p_install.add_argument("--latest", action="store_true", help="ignore pinned catalog `ref` when syncing for OpenCode")
    p_install.add_argument("--ref", action="append", help="override git ref per plugin (NAME=TAG_OR_BRANCH)")
    p_install.add_argument("--merge", type=Path, default=None, help="merge into an existing OpenCode JSON file (read-only unless --output is set)")
    p_install.add_argument("--output", type=Path, default=None, help="write generated OpenCode JSON to this file")
    p_install.add_argument("--no-sync", action="store_true", help="skip git sync before generating OpenCode config")
    p_install.add_argument("--dry-run", action="store_true", help="print commands without executing")
    p_install.add_argument("--print-commands", action="store_true", help="alias for --dry-run")

    p_oc = sub.add_parser("opencode", help="emit unified OpenCode v2 JSON config for selected plugins")
    p_oc.add_argument("plugins", nargs="*", help="plugin names (defaults to all)")
    p_oc.add_argument("--all", action="store_true", help="include all cataloged plugins")
    p_oc.add_argument("--dir", type=Path, default=default_sync_dir(), help="local checkout directory")
    p_oc.add_argument("--plugin-path", action="append", help="explicit NAME=/path/to/checkout override")
    p_oc.add_argument("--merge", type=Path, default=None, help="existing OpenCode JSON file to merge with (read-only)")
    p_oc.add_argument("--output", type=Path, default=None, help="write output JSON to file instead of stdout")

    p_agy = sub.add_parser("agy-plugins-json", help="emit Antigravity plugins.json for local/shared checkouts")
    p_agy.add_argument("plugins", nargs="*", help="plugin names (defaults to all)")
    p_agy.add_argument("--all", action="store_true", help="include all cataloged plugins")
    p_agy.add_argument("--dir", type=Path, default=default_sync_dir(), help="local checkout directory")
    p_agy.add_argument("--plugin-path", action="append", help="explicit NAME=/path/to/checkout override")

    sub.add_parser("generate", help="regenerate client marketplace.json files from catalog/plugins.json")
    sub.add_parser("validate", help="validate catalog and client marketplace manifests")

    args = parser.parse_args(argv)
    catalog = load_catalog()

    if args.command == "list":
        if args.json:
            print(json.dumps(catalog, indent=2))
        else:
            print(f"Marketplace: {catalog['marketplace']} ({catalog['displayName']})")
            print(f"Repository:  {catalog['repository']}\n")
            for p in catalog["plugins"]:
                clients = ", ".join(p.get("clients", []))
                ref_label = p.get("ref") or "latest (default branch)"
                print(f"- {p['name']}@{catalog['marketplace']}")
                print(f"    Repo:        {p['homepage']}")
                print(f"    Ref:         {ref_label}")
                print(f"    Clients:     {clients}")
                print(f"    Description: {p['description']}")
        return 0

    if args.command == "pin":
        if not args.specs and not args.unpin:
            parser.error("provide at least one NAME=GIT_REF or --unpin NAME")
        pins = parse_ref_overrides(args.specs)
        pin_catalog_refs(pins, unpins=args.unpin)
        print("Updated catalog/plugins.json and regenerated client marketplace.json files")
        return 0

    if args.command == "generate":
        write_generated_manifests()
        print("Regenerated .agents/plugins/marketplace.json and .claude-plugin/marketplace.json")
        return 0

    if args.command == "validate":
        errors = validate_repo()
        if errors:
            for err in errors:
                print(f"ERROR: {err}", file=sys.stderr)
            return 1
        print(
            f"OK: validated {len(catalog['plugins'])} plugins in marketplace "
            f"'{catalog['marketplace']}' (.agents/plugins/marketplace.json + .claude-plugin/marketplace.json)"
        )
        return 0

    if args.command == "sync":
        plugins = select_plugins(catalog, args.plugins, args.all)
        ref_overrides = parse_ref_overrides(args.ref)
        results = sync_plugins(
            plugins,
            args.dir,
            dry_run=args.dry_run,
            latest=args.latest,
            ref_overrides=ref_overrides,
        )
        for item in results:
            prefix = "[dry-run] " if args.dry_run else "[ok] "
            cmd_str = " && ".join(_format_cmd(c) for c in item["commands"])
            print(f"{prefix}{item['action']} {item['plugin']}: {cmd_str}")
        return 0

    if args.command == "agy-plugins-json":
        plugins = select_plugins(catalog, args.plugins, args.all)
        overrides = parse_plugin_paths(args.plugin_path)
        print(json.dumps(build_agy_plugins_json(plugins, args.dir, overrides), indent=2))
        return 0

    if args.command == "opencode":
        plugins = select_plugins(catalog, args.plugins, args.all)
        overrides = parse_plugin_paths(args.plugin_path)
        base_cfg = json.loads(args.merge.read_text(encoding="utf-8")) if args.merge else None
        config = build_opencode_config(plugins, args.dir, overrides, base_config=base_cfg)
        rendered = json.dumps(config, indent=2) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
            print(f"[ok] wrote OpenCode v2 config to {args.output}")
        else:
            sys.stdout.write(rendered)
        return 0

    if args.command == "install":
        plugins = select_plugins(catalog, args.plugins, args.all)
        dry_run = args.dry_run or args.print_commands
        if args.client == "opencode":
            overrides = parse_plugin_paths(args.plugin_path)
            if not args.no_sync:
                to_sync = [p for p in plugins if p["name"] not in overrides]
                if to_sync:
                    ref_overrides = parse_ref_overrides(args.ref)
                    results = sync_plugins(
                        to_sync,
                        args.dir,
                        dry_run=dry_run,
                        latest=args.latest,
                        ref_overrides=ref_overrides,
                    )
                    if dry_run:
                        for item in results:
                            print(f"[dry-run] {' && '.join(_format_cmd(c) for c in item['commands'])}")
                        return 0
            elif dry_run:
                print("# Would generate OpenCode v2 config for:", ", ".join(p["name"] for p in plugins))
                return 0
            base_cfg = json.loads(args.merge.read_text(encoding="utf-8")) if args.merge else None
            config = build_opencode_config(plugins, args.dir, overrides, base_config=base_cfg)
            rendered = json.dumps(config, indent=2) + "\n"
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(rendered, encoding="utf-8")
                print(f"[ok] wrote OpenCode v2 config to {args.output}")
            else:
                sys.stdout.write(rendered)
            return 0

        cmds = install_commands_for_client(args.client, catalog, plugins, from_dir=args.from_dir)
        for cmd in cmds:
            if dry_run:
                print(_format_cmd(cmd))
            else:
                print(f"+ {_format_cmd(cmd)}")
                subprocess.run(cmd, check=True)
        return 0

    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"lightelligence-marketplace: {exc}")
