#!/usr/bin/env python3
"""Unit tests for the Lightelligence unified plugin marketplace."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
CLI = REPO_ROOT / "scripts" / "lightelligence_marketplace.py"
VALIDATE = REPO_ROOT / "scripts" / "validate.py"
CHECK_UPSTREAMS = REPO_ROOT / "scripts" / "check_upstreams.py"


class TestMarketplaceCatalog(unittest.TestCase):
    def test_validate_passes_and_manifests_stay_in_sync(self) -> None:
        proc = subprocess.run([sys.executable, str(VALIDATE)], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        self.assertIn("OK: validated 3 plugins", proc.stdout)

    def test_codex_and_claude_manifests_include_both_plugins(self) -> None:
        codex = json.loads((REPO_ROOT / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
        claude = json.loads((REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))

        self.assertEqual(codex["name"], "lightelligence")
        self.assertEqual(claude["name"], "lightelligence")
        self.assertEqual(claude["owner"]["name"], "Lightelligence")

        expected_urls = {
            "dv-methodology-kit": "https://github.com/Lightelligence/dv-methodology-kit.git",
            "xverif": "https://github.com/Lightelligence/xverif-plugin.git",
            "claude-kit": "https://github.com/Lightelligence/claude_kit.git",
        }
        for manifest in (codex, claude):
            by_name = {p["name"]: p for p in manifest["plugins"]}
            self.assertEqual(set(by_name), set(expected_urls))
            for name, url in expected_urls.items():
                self.assertEqual(by_name[name]["source"], {"source": "url", "url": url})

    def test_list_json_output(self) -> None:
        out = subprocess.check_output([sys.executable, str(CLI), "list", "--json"], text=True)
        data = json.loads(out)
        self.assertEqual(data["marketplace"], "lightelligence")
        self.assertEqual([p["name"] for p in data["plugins"]], ["dv-methodology-kit", "xverif", "claude-kit"])

    def test_install_dry_run_for_agy_codex_and_claude(self) -> None:
        agy_out = subprocess.check_output(
            [sys.executable, str(CLI), "install", "--client", "agy", "--all", "--dry-run"],
            text=True,
        )
        self.assertIn("agy plugin install https://github.com/Lightelligence/dv-methodology-kit", agy_out)
        self.assertIn("agy plugin install https://github.com/Lightelligence/xverif-plugin", agy_out)
        self.assertIn("agy plugin install https://github.com/Lightelligence/claude_kit", agy_out)

        codex_out = subprocess.check_output(
            [sys.executable, str(CLI), "install", "--client", "codex", "--all", "--dry-run"],
            text=True,
        )
        self.assertIn("codex plugin marketplace add Lightelligence/dv-plugins", codex_out)
        self.assertIn("codex plugin add dv-methodology-kit@lightelligence", codex_out)
        self.assertIn("codex plugin add xverif@lightelligence", codex_out)
        self.assertIn("codex plugin add claude-kit@lightelligence", codex_out)

        claude_out = subprocess.check_output(
            [sys.executable, str(CLI), "install", "--client", "claude", "--all", "--dry-run"],
            text=True,
        )
        self.assertIn("claude plugin marketplace add Lightelligence/dv-plugins", claude_out)
        self.assertIn("claude plugin install dv-methodology-kit@lightelligence", claude_out)
        self.assertIn("claude plugin install xverif@lightelligence", claude_out)
        self.assertIn("claude plugin install claude-kit@lightelligence", claude_out)


class TestOpenCodeAndAgyGenerators(unittest.TestCase):
    def _make_mock_checkouts(self, base: Path) -> tuple[Path, Path]:
        dv = base / "dv-methodology-kit"
        (dv / "skills" / "dv-review").mkdir(parents=True)
        (dv / "rules").mkdir(parents=True)
        (dv / "rules" / "AGENTS.md").write_text("# DV rules\n", encoding="utf-8")
        (dv / "rules" / "performance.md").write_text("# Perf rules\n", encoding="utf-8")
        (dv / "scripts").mkdir(parents=True)
        (dv / "scripts" / "dv_kit_plugin.py").write_text(
            "import json, sys\n"
            "from pathlib import Path\n"
            "root = Path(__file__).resolve().parent.parent\n"
            "print(json.dumps({\n"
            "  '$schema': 'https://opencode.ai/config.json',\n"
            "  'skills': [str(root / 'skills')],\n"
            "  'instructions': [str(root / 'rules' / 'AGENTS.md'), str(root / 'rules' / 'performance.md')],\n"
            "}))\n",
            encoding="utf-8",
        )

        xv = base / "xverif"
        (xv / "skills" / "xverif").mkdir(parents=True)
        (xv / "scripts").mkdir(parents=True)
        (xv / "scripts" / "xverif_plugin.py").write_text(
            "import json, sys\n"
            "from pathlib import Path\n"
            "root = Path(__file__).resolve().parent.parent\n"
            "print(json.dumps({\n"
            "  '$schema': 'https://opencode.ai/config.json',\n"
            "  'skills': [str(root / 'skills')],\n"
            "  'mcp': {'servers': {'xverif': {'type': 'local', 'command': [sys.executable, str(Path(__file__).resolve()), 'serve']}}},\n"
            "}))\n",
            encoding="utf-8",
        )
        ck = base / "claude-kit"
        (ck / "skills" / "rtl-design").mkdir(parents=True)
        (ck / "rules").mkdir(parents=True)
        (ck / "rules" / "RTL_SOC.md").write_text("# RTL/SoC rules\n", encoding="utf-8")
        (ck / "scripts").mkdir(parents=True)
        (ck / "scripts" / "claude_kit_plugin.py").write_text(
            "import json, sys\n"
            "from pathlib import Path\n"
            "root = Path(__file__).resolve().parent.parent\n"
            "print(json.dumps({\n"
            "  '$schema': 'https://opencode.ai/config.json',\n"
            "  'skills': [str(root / 'skills')],\n"
            "  'instructions': [str(root / 'rules' / 'RTL_SOC.md')],\n"
            "  'mcp': {'servers': {'soc-lsp': {'type': 'local', 'command': [sys.executable, str(Path(__file__).resolve()), 'serve-lsp']}}},\n"
            "}))\n",
            encoding="utf-8",
        )
        return dv, xv, ck

    def test_opencode_combines_all_plugins_and_preserves_merged_user_config(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dv, xv, ck = self._make_mock_checkouts(root)
            existing = root / "user_opencode.json"
            original = {
                "$schema": "https://opencode.ai/config.json",
                "model": "anthropic/claude-sonnet-4-5",
                "skills": ["/custom/team/skills"],
                "instructions": ["/custom/team/AGENTS.md"],
                "mcp": {
                    "servers": {
                        "existing-tool": {
                            "type": "local",
                            "command": ["existing-mcp"],
                        }
                    }
                },
            }
            existing.write_text(json.dumps(original, indent=2), encoding="utf-8")

            out = subprocess.check_output(
                [
                    sys.executable,
                    str(CLI),
                    "opencode",
                    "--all",
                    "--dir",
                    str(root),
                    "--merge",
                    str(existing),
                ],
                text=True,
            )
            merged = json.loads(out)
            self.assertEqual(merged["model"], "anthropic/claude-sonnet-4-5")
            self.assertEqual(
                merged["skills"],
                [
                    "/custom/team/skills",
                    str((dv / "skills").resolve()),
                    str((xv / "skills").resolve()),
                    str((ck / "skills").resolve()),
                ],
            )
            self.assertEqual(
                merged["instructions"],
                [
                    "/custom/team/AGENTS.md",
                    str((dv / "rules" / "AGENTS.md").resolve()),
                    str((dv / "rules" / "performance.md").resolve()),
                    str((ck / "rules" / "RTL_SOC.md").resolve()),
                ],
            )
            servers = merged["mcp"]["servers"]
            self.assertIn("existing-tool", servers)
            self.assertIn("xverif", servers)
            self.assertIn("soc-lsp", servers)
            self.assertEqual(servers["xverif"]["type"], "local")
            self.assertEqual(servers["soc-lsp"]["type"], "local")
            # Confirm --merge never mutates the existing file
            self.assertEqual(json.loads(existing.read_text(encoding="utf-8")), original)

    def test_opencode_fallback_works_without_dv_kit_helper_script(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dv = root / "dv-methodology-kit"
            (dv / "skills").mkdir(parents=True)
            (dv / "rules").mkdir(parents=True)
            (dv / "rules" / "AGENTS.md").write_text("# rules\n", encoding="utf-8")
            out = subprocess.check_output(
                [
                    sys.executable,
                    str(CLI),
                    "opencode",
                    "dv-methodology-kit",
                    "--plugin-path",
                    f"dv-methodology-kit={dv}",
                ],
                text=True,
            )
            cfg = json.loads(out)
            self.assertEqual(cfg["skills"], [str((dv / "skills").resolve())])
            self.assertEqual(cfg["instructions"], [str((dv / "rules" / "AGENTS.md").resolve())])

    def test_agy_plugins_json_groups_shared_parent_directory(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dv, xv, ck = self._make_mock_checkouts(root)
            out = subprocess.check_output(
                [sys.executable, str(CLI), "agy-plugins-json", "--all", "--dir", str(root)],
                text=True,
            )
            cfg = json.loads(out)
            self.assertEqual(
                cfg,
                {
                    "entries": [
                        {
                            "path": str(root.resolve()),
                            "include_only": [dv.name, xv.name, ck.name],
                        }
                    ]
                },
            )


class TestTagPinningAndUpstreamHealth(unittest.TestCase):
    def test_pin_unpin_and_sync_ref_modes(self) -> None:
        import shutil
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        import lightelligence_marketplace as lm

        with tempfile.TemporaryDirectory() as td:
            fake_repo = Path(td) / "dv-plugins"
            shutil.copytree(REPO_ROOT / "catalog", fake_repo / "catalog")
            lm.write_generated_manifests(fake_repo)

            # Pin dv-methodology-kit to v0.8.0
            cat = lm.pin_catalog_refs({"dv-methodology-kit": "v0.8.0"}, repo_root=fake_repo)
            self.assertEqual(lm.validate_repo(fake_repo), [])
            codex = json.loads((fake_repo / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
            claude = json.loads((fake_repo / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
            for m in (codex, claude):
                by_name = {p["name"]: p for p in m["plugins"]}
                self.assertEqual(by_name["dv-methodology-kit"]["source"].get("ref"), "v0.8.0")
                self.assertNotIn("ref", by_name["xverif"]["source"])

            # sync_plugins dry-run respects pinned ref, --latest overrides to default branch, --ref overrides per plugin
            sync_root = Path(td) / "sync"
            pinned_res = lm.sync_plugins(cat["plugins"], sync_root, dry_run=True, latest=False)
            dv_pinned = next(r for r in pinned_res if r["plugin"] == "dv-methodology-kit")
            self.assertEqual(dv_pinned["ref"], "v0.8.0")
            self.assertIn("--branch", dv_pinned["command"])
            self.assertIn("v0.8.0", dv_pinned["command"])

            latest_res = lm.sync_plugins(cat["plugins"], sync_root, dry_run=True, latest=True)
            dv_latest = next(r for r in latest_res if r["plugin"] == "dv-methodology-kit")
            self.assertEqual(dv_latest["ref"], "HEAD")
            self.assertNotIn("--branch", dv_latest["command"])

            override_res = lm.sync_plugins(
                cat["plugins"], sync_root, dry_run=True, ref_overrides={"xverif": "v1.1.0"}
            )
            xv_ov = next(r for r in override_res if r["plugin"] == "xverif")
            self.assertEqual(xv_ov["ref"], "v1.1.0")
            self.assertIn("v1.1.0", xv_ov["command"])

            # Unpin removes ref cleanly
            lm.pin_catalog_refs({}, unpins=["dv-methodology-kit"], repo_root=fake_repo)
            self.assertEqual(lm.validate_repo(fake_repo), [])
            codex2 = json.loads((fake_repo / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
            self.assertNotIn("ref", next(p for p in codex2["plugins"] if p["name"] == "dv-methodology-kit")["source"])

    def test_check_upstreams_offline_with_mock_checkouts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dv = root / "dv-methodology-kit"
            (dv / "skills" / "dv-dev").mkdir(parents=True)
            (dv / "skills" / "dv-dev" / "SKILL.md").write_text("---\nname: dv-dev\n---\n", encoding="utf-8")
            (dv / "rules").mkdir(parents=True)
            (dv / "rules" / "AGENTS.md").write_text("# rules\n", encoding="utf-8")
            (dv / "plugin.json").write_text(json.dumps({"name": "dv-methodology-kit", "version": "0.8.0"}), encoding="utf-8")
            (dv / "scripts").mkdir(parents=True)
            (dv / "scripts" / "dv_kit_plugin.py").write_text(
                "import json, sys\n"
                "cmd = sys.argv[1]\n"
                "if cmd == 'doctor': print(json.dumps({'ok': True}))\n"
                "elif cmd == 'opencode': print(json.dumps({'skills': ['skills'], 'instructions': ['rules/AGENTS.md']}))\n",
                encoding="utf-8",
            )

            xv = root / "xverif"
            (xv / "skills" / "xverif").mkdir(parents=True)
            (xv / "skills" / "xverif" / "SKILL.md").write_text("---\nname: xverif\n---\n", encoding="utf-8")
            (xv / "plugin.json").write_text(json.dumps({"name": "xverif", "version": "1.1.0"}), encoding="utf-8")
            (xv / "scripts").mkdir(parents=True)
            (xv / "scripts" / "xverif_plugin.py").write_text(
                "import json, sys\n"
                "cmd = sys.argv[1]\n"
                "if cmd == 'doctor': print(json.dumps({'ok': True}))\n"
                "elif cmd == 'opencode': print(json.dumps({'skills': ['skills'], 'mcp': {'servers': {'xverif': {'type': 'local', 'command': ['python3', 'serve']}}}}))\n",
                encoding="utf-8",
            )

            ck = root / "claude-kit"
            (ck / "skills" / "rtl-design").mkdir(parents=True)
            (ck / "skills" / "rtl-design" / "SKILL.md").write_text("---\nname: rtl-design\n---\n", encoding="utf-8")
            (ck / "rules").mkdir(parents=True)
            (ck / "rules" / "RTL_SOC.md").write_text("# RTL rules\n", encoding="utf-8")
            (ck / "plugin.json").write_text(json.dumps({"name": "claude-kit", "version": "0.4.0"}), encoding="utf-8")
            (ck / "scripts").mkdir(parents=True)
            (ck / "scripts" / "claude_kit_plugin.py").write_text(
                "import json, sys\n"
                "cmd = sys.argv[1]\n"
                "if cmd == 'doctor': print(json.dumps({'ok': True}))\n"
                "elif cmd == 'opencode': print(json.dumps({'skills': ['skills'], 'instructions': ['rules/RTL_SOC.md'], 'mcp': {'servers': {'soc-lsp': {'type': 'local', 'command': ['python3', 'serve-lsp']}}}}))\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(CHECK_UPSTREAMS),
                    "--plugin-path",
                    f"dv-methodology-kit={dv}",
                    "--plugin-path",
                    f"xverif={xv}",
                    "--plugin-path",
                    f"claude-kit={ck}",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            report = json.loads(proc.stdout)
            self.assertTrue(report["ok"])
            self.assertTrue(report["opencode_combined_ok"])
            self.assertTrue(report["agy_plugins_json_ok"])
            self.assertEqual(
                {p["name"]: p["version"] for p in report["plugins"]},
                {"dv-methodology-kit": "0.8.0", "xverif": "1.1.0", "claude-kit": "0.4.0"},
            )

    def test_probe_upstreams_semver_tag_selection(self) -> None:
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        import probe_upstreams as pu

        self.assertEqual(
            pu.select_latest_release_tag(["v0.6.0", "v0.8.0", "v0.7.5", "draft-tag"]),
            "v0.8.0",
        )
        self.assertEqual(
            pu.select_latest_release_tag(["xverif-1.0.0", "xverif-1.10.0", "xverif-1.2.0"]),
            "xverif-1.10.0",
        )
        self.assertIsNone(pu.select_latest_release_tag(["nightly", "wip"]))


if __name__ == "__main__":
    unittest.main()
