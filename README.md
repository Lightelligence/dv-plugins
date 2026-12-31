# Lightelligence Plugin Marketplace (`lightelligence`)

[中文说明](README.zh-CN.md)

Unified agent plugin marketplace for **Lightelligence** engineering workflows, compatible with:

- **Codex** (`.agents/plugins/marketplace.json`)
- **Claude Code** (`.claude-plugin/marketplace.json`)
- **Antigravity CLI (`agy`)** (`agy plugin install` + `plugins.json` helper)
- **OpenCode v2** (unified `opencode.json` generator combining skills, rules, and MCP servers)

Each plugin stays in its own independent Git repository and is referenced cleanly from a single source of truth (`catalog/plugins.json`).

## Included Plugins

| Plugin | Marketplace ID | Repository | Capabilities |
| :--- | :--- | :--- | :--- |
| **ASIC DV Flow** | `dv-methodology-kit@lightelligence` | [Lightelligence/dv-methodology-kit](https://github.com/Lightelligence/dv-methodology-kit) | 19 project-agnostic DV/perf/infra skills, deterministic zero-license VCS/RAL/GLS/reset/coverage/diff analyzers, checklists, templates & generic RHEL/LSF guardrails |
| **xverif** | `xverif@lightelligence` | [Lightelligence/xverif-plugin](https://github.com/Lightelligence/xverif-plugin) | 5 verification skills (`xverif`, `x-npi`, `xsimdebug`, `xverif-admin`, `xwiki`) + unified stdio MCP server for FSDB waveform debug, coverage, bit calculations, logs, and SVA |
| **RTL / SoC Design Kit** | `claude-kit@lightelligence` | [Lightelligence/claude_kit](https://github.com/Lightelligence/claude_kit) | 16 RTL/CRG/register/memmap/integration/PD skills, 14 protocol/VIP packs, Verilog coding rules & lightweight default `soc-lsp` MCP (opt-in `silicon-crew` generators) |

## Quick Install by Client

### Codex

```bash
codex plugin marketplace add Lightelligence/dv-plugins
codex plugin add dv-methodology-kit@lightelligence
codex plugin add xverif@lightelligence
# Optional for RTL/SoC design & integration (or soc-lsp + protocol packs):
codex plugin add claude-kit@lightelligence
codex plugin list --marketplace lightelligence
```

### Claude Code

Run in a trusted Claude Code session:

```text
/plugin marketplace add Lightelligence/dv-plugins
/plugin install dv-methodology-kit@lightelligence
/plugin install xverif@lightelligence
```

Or via CLI:

```bash
claude plugin marketplace add Lightelligence/dv-plugins
claude plugin install dv-methodology-kit@lightelligence
claude plugin install xverif@lightelligence
# Optional for RTL/SoC design & integration (or soc-lsp + protocol packs):
claude plugin install claude-kit@lightelligence
```

### Antigravity CLI (`agy`)

> Note: Antigravity CLI currently supports official/partner marketplaces (`@antigravity-plugins-official`, `@antigravity-plugins-partners`), direct GitHub repository URLs, and local directories (no third-party `marketplace add` subcommand yet).

**Option A — Direct install from GitHub (recommended, no clone required):**

```bash
agy plugin install https://github.com/Lightelligence/dv-methodology-kit
agy plugin install https://github.com/Lightelligence/xverif-plugin
agy plugin install https://github.com/Lightelligence/claude_kit
agy plugin list
```

**Option B — Batch install via `Lightelligence/dv-plugins`:**

```bash
git clone https://github.com/Lightelligence/dv-plugins.git
python3 dv-plugins/scripts/lightelligence_marketplace.py install --client agy --all
```

**Option C — Import from Claude Code (if already installed via `/plugin install ...@lightelligence`):**

```bash
agy plugin import claude
```

**Option D — Interactive TUI (`/plugin`) or shared NFS `.agents/plugins.json`:**

```text
/plugin install /path/to/dv-methodology-kit
/plugin install /path/to/xverif
/plugin list
```

For shared NFS / air-gapped RHEL workspaces, sync plugins to a shared directory and emit `.agents/plugins.json`:

```bash
python3 dv-plugins/scripts/lightelligence_marketplace.py sync --all --dir /shared/dv-plugins
python3 dv-plugins/scripts/lightelligence_marketplace.py agy-plugins-json --all --dir /shared/dv-plugins > .agents/plugins.json
```

### OpenCode v2

Clone/update the cataloged plugins into a stable directory (default: `${XDG_DATA_HOME:-$HOME/.local/share}/lightelligence-plugins`) and emit a combined OpenCode v2 config containing both `dv-methodology-kit` (`skills` + `instructions`) and `xverif` (`skills` + `mcp.servers.xverif`):

```bash
python3 scripts/lightelligence_marketplace.py sync --all
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/lightelligence"
export OPENCODE_CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/lightelligence/opencode.json"
python3 scripts/lightelligence_marketplace.py opencode --all > "$OPENCODE_CONFIG"
opencode
```

To merge into an existing `opencode.json` non-destructively (never overwrites in place unless `--output` is specified):

```bash
python3 scripts/lightelligence_marketplace.py opencode --all \
  --merge "$HOME/.config/opencode/opencode.json" \
  --output "$HOME/.config/opencode/opencode.merged.json"
```

If you already maintain local checkouts (e.g. on `/nfs/tools/`), pass explicit overrides:

```bash
python3 scripts/lightelligence_marketplace.py opencode --all \
  --plugin-path dv-methodology-kit=/path/to/dv-methodology-kit \
  --plugin-path xverif=/path/to/xverif
```

## DV Lead Runbook (Team Deployment & Governance)

This section summarizes the concrete responsibilities of the **DV Lead** (or Methodology Owner) to roll out and operate `dv-methodology-kit` + `xverif` across a chip verification team.

### 1. One-Time Shared Environment Setup (RHEL / NFS Teams)

1. **Keep synced plugin channels outside the `dv-plugins` Git checkout** so `dv-plugins` stays clean for `git pull`:
   ```text
   <SHARED_ROOT>/
   ├── dv-plugins/         # Clean marketplace repo (for pull & CLI maintenance only)
   ├── xverif/             # Optional shared xverif backend repo (used in `shared` mode)
   ├── plugins-stable/     # Team default channel (recommended: pinned release tags)
   └── plugins-canary/     # Optional preview channel (tracks upstream `main`)
   ```
2. **Sync plugins into the shared `stable` directory**:
   ```bash
   python3 <SHARED_ROOT>/dv-plugins/scripts/lightelligence_marketplace.py sync --all \
     --dir <SHARED_ROOT>/plugins-stable
   ```
3. **Initialize & verify using a team-accessible shared Python environment** (a shared venv, shared conda env, or shared symlink readable/executable by all team members — never a private personal home directory):
   ```bash
   # Run once if xverif uses its own plugin-managed venv instead of an existing shared backend
   # python3 <SHARED_ROOT>/plugins-stable/xverif/scripts/xverif_plugin.py init

   python3 <SHARED_ROOT>/plugins-stable/dv-methodology-kit/scripts/dv_kit_plugin.py doctor
   python3 <SHARED_ROOT>/plugins-stable/xverif/scripts/xverif_plugin.py doctor
   ```
   Confirm `dv_kit_plugin.py doctor` reports `"ok": true` and `xverif_plugin.py doctor` reports `"mcp_import": "ok"`, `"missing_native": []`, and team-accessible `python` / `home` paths.
4. **Pre-generate shared client configs and validate permissions**:
   ```bash
   python3 <SHARED_ROOT>/dv-plugins/scripts/lightelligence_marketplace.py opencode --all \
     --plugin-path dv-methodology-kit=<SHARED_ROOT>/plugins-stable/dv-methodology-kit \
     --plugin-path xverif=<SHARED_ROOT>/plugins-stable/xverif \
     > <SHARED_ROOT>/plugins-stable/opencode.json

   python3 <SHARED_ROOT>/dv-plugins/scripts/lightelligence_marketplace.py agy-plugins-json --all \
     --dir <SHARED_ROOT>/plugins-stable > <SHARED_ROOT>/plugins-stable/agy-plugins.json
   ```
   Ensure read/execute permissions (`chmod -R a+rX`) across `<SHARED_ROOT>/plugins-stable` (and shared `xverif` if used), then have a second engineer run both `doctor` commands to confirm zero personal-environment dependencies.

### 2. Per-Chip Project Onboarding (Once per Project)

1. **Create `.dv-kit/profile.json` in the chip repo root** from `dv-methodology-kit/templates/project_profile.example.json`, filling in project-specific `env_script`, LSF queue/resources, Bazel targets, Jira project key/components, and `wave_inspector` paths. Never commit chip-specific paths or secrets back into the public plugin repos.
2. **Export shared runtime variables in the project environment script** (e.g., `env/digital_env.sh`):
   ```bash
   export XVERIF_MCP_BACKEND=lsf
   export XVERIF_LSF_SESSION_QUEUE=syn
   # If using a shared xverif backend checkout:
   export XVERIF_HOME=<SHARED_ROOT>/xverif
   # If using shared NFS OpenCode config:
   export OPENCODE_CONFIG=<SHARED_ROOT>/plugins-stable/opencode.json
   ```
   For Antigravity CLI teams using shared NFS, commit or distribute `.agents/plugins.json` pointing to `<SHARED_ROOT>/plugins-stable`.
3. **Clean up duplicated rules/MCP entries & run pre-flight check**:
   - Keep project `AGENTS.md` / `CLAUDE.md` focused on project-specific architecture and rules; let the plugins supply generic DV/UVM/VCS/LSF guidance.
   - Remove any manually registered duplicate `xverif` MCP server entries alongside the `xverif` plugin.
   - Verify with:
     ```bash
     python3 <SHARED_ROOT>/plugins-stable/dv-methodology-kit/scripts/check_eda_env.py \
       --profile .dv-kit/profile.json --strict
     ```

### 3. Ongoing Execution Governance

- **Freeze & protect baselines**: Review and freeze Testplans and Performance `plan.json` / Acceptance Criteria via Git PR; prevent engineers or agents from silently dropping mandatory scenarios or relaxing thresholds.
- **Enforce independent review sessions**: Run `dv-review`, `dv-perf-review`, and blind `wave-inspector` audits in a fresh agent session separated from implementation context.
- **Keep sign-off deterministic**: Treat any `SUSPECT_PASS` from log/regression/heartbeat/perf scripts as a blocker; rely on deterministic Python/CI gates rather than LLM self-attestation.
- **Scope style checks properly**: Apply static DV coding-style rules strictly to in-house code, never vendor IP/VIP.

### 4. Version Upgrades, Tape-Out Freezes & Rollbacks

- **Monitor daily CI health**: `.github/workflows/upstream-health.yml` validates both upstream plugins daily at 04:00 UTC+8.
- **Pin during tape-out freezes**: Run `python3 scripts/lightelligence_marketplace.py pin dv-methodology-kit=<TAG>`, review the automated `sync/plugin-releases` PR before merging, then re-sync `<SHARED_ROOT>/plugins-stable` and re-run both `doctor` checks.
- **Fast rollback**: Re-pin to the previous verified release tag (or switch the `plugins-stable` checkout/symlink back) and re-sync.

## Runtime Notes for RHEL / LSF (`xverif` + `dv-methodology-kit`)

- For licensed VCS/Verdi/FSDB/VDB queries via `xverif`, source your project EDA environment and export `XVERIF_MCP_BACKEND=lsf` and `XVERIF_LSF_SESSION_QUEUE=syn` before launching your agent host. See [xverif-plugin README](https://github.com/Lightelligence/xverif-plugin).
- Avoid registering duplicate manual `xverif` MCP entries alongside the `xverif` plugin.

## Tag Pinning & Upstream Health Checks

By default, plugins track their default branch (`main`). For tape-out freezes or team-wide shared NFS deployments (`stable` vs `canary`), you can pin any plugin to a release tag in `catalog/plugins.json`:

```bash
# Pin to a verified release tag (updates catalog/plugins.json + regenerates client manifests)
python3 scripts/lightelligence_marketplace.py pin dv-methodology-kit=v0.8.0

# Sync respecting pinned refs (pass --latest to pull default branch, or --ref NAME=TAG to override)
python3 scripts/lightelligence_marketplace.py sync --all
python3 scripts/lightelligence_marketplace.py sync --all --latest

# Unpin back to default branch
python3 scripts/lightelligence_marketplace.py pin --unpin dv-methodology-kit

# Run cross-repo health check (clones all upstreams, runs plugin doctors & verifies combined OpenCode/agy configs)
python3 scripts/check_upstreams.py --mode latest
```

A scheduled GitHub Actions workflow (`.github/workflows/upstream-health.yml`) runs daily at **04:00 UTC+8** (1 hour after `xverif-plugin`'s 03:00 upstream sync), on demand (`workflow_dispatch`), and immediately on `repository_dispatch` (`type: upstream-plugin-updated`). When any pinned plugin publishes a newer release tag (or when manually run with `pin_releases=true`), it verifies the new tag and opens/updates a rolling PR (`sync/plugin-releases`) for human review.

To enable immediate push-triggered checks from an upstream plugin repo, configure a fine-grained PAT secret `DV_PLUGINS_DISPATCH_TOKEN` (with `contents: write` on `Lightelligence/dv-plugins`) in the upstream repo; without the secret, the daily schedule still verifies automatically with zero extra setup.

## Adding a New Plugin to the Marketplace

1. Ensure the plugin repository ships valid client manifests:
   - Root `plugin.json` following [Agent Plugins 1.0.0](https://agent-plugins.org/schemas/1.0.0/plugin.schema.json) (Codex / portable)
   - `.antigravity-plugin/plugin.json` (optional Antigravity v1 overrides such as `displayName`, `logo`, `suggestedPrompts`)
   - `.claude-plugin/plugin.json` (Claude Code)
   - Optional OpenCode v2 config helper script (or declarative `fallback` in `catalog/plugins.json`)
2. Add the plugin entry to `catalog/plugins.json`.
3. Regenerate client manifests and run validation + tests:
   ```bash
   python3 scripts/lightelligence_marketplace.py generate
   python3 scripts/validate.py
   python3 -m unittest discover -s tests -v
   ```
4. Open a Pull Request.

## Repository Layout

```text
dv-plugins/
├── catalog/
│   └── plugins.json                     # Single source of truth for all plugins
├── .agents/plugins/marketplace.json     # Generated Codex native marketplace
├── .claude-plugin/marketplace.json      # Generated Claude Code native marketplace
├── scripts/
│   ├── lightelligence_marketplace.py    # Unified CLI (list, sync, pin, install, opencode, agy-plugins-json, generate, validate)
│   ├── check_upstreams.py               # Cross-repo upstream plugin doctor & combined config health check
│   └── validate.py                      # CI validator checking schema & manifest parity
├── tests/
│   └── test_marketplace.py              # Unit test suite
└── .github/workflows/
    ├── ci.yml                           # Cross-platform (Linux + Windows) manifest & unit-test CI
    └── upstream-health.yml              # Scheduled & manual cross-repo upstream health check CI
```
