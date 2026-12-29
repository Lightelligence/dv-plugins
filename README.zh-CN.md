# Lightelligence 统一 Plugin Marketplace (`lightelligence`)

[English README](README.md)

Lightelligence 统一 Agent 插件市场，将 `dv-methodology-kit` 与 `xverif` 纳入同一目录索引，兼容以下四个客户端：

- **Codex**（原生读取 `.agents/plugins/marketplace.json`）
- **Claude Code**（原生读取 `.claude-plugin/marketplace.json`）
- **Antigravity CLI (`agy`)**（原生 `agy plugin install` + 统一安装脚本 / `plugins.json` 生成）
- **OpenCode v2**（统一生成合并 `skills`、`instructions` 与 `mcp.servers` 的 `opencode.json`）

各插件继续在各自独立仓库中演进，本仓库以 `catalog/plugins.json` 作为单一事实来源，自动生成并校验各客户端 marketplace 清单。

## 已收录插件

| 插件 | Marketplace ID | 仓库 | 核心能力 |
| :--- | :--- | :--- | :--- |
| **ASIC DV Flow** | `dv-methodology-kit@lightelligence` | [Lightelligence/dv-methodology-kit](https://github.com/Lightelligence/dv-methodology-kit) | 19 个 DV/性能/EDA 基础设施 Skill、确定性日志/回归/覆盖率/Diff 分析脚本、Checklist、模板、协议卡与 RHEL/LSF 规则 |
| **xverif** | `xverif@lightelligence` | [Lightelligence/xverif](https://github.com/Lightelligence/xverif) | 5 个验证调试 Skill（`xverif`、`x-npi`、`xsimdebug`、`xverif-admin`、`xwiki`）+ 统一 stdio MCP 服务（FSDB 波形、覆盖率、位运算、日志与 SVA） |

## 四端快速安装

### 1. Codex

```bash
codex plugin marketplace add Lightelligence/dv-plugins
codex plugin add dv-methodology-kit@lightelligence
codex plugin add xverif@lightelligence
codex plugin list --marketplace lightelligence
```

### 2. Claude Code

在受信任的 Claude Code 会话中执行：

```text
/plugin marketplace add Lightelligence/dv-plugins
/plugin install dv-methodology-kit@lightelligence
/plugin install xverif@lightelligence
```

或使用 CLI：

```bash
claude plugin marketplace add Lightelligence/dv-plugins
claude plugin install dv-methodology-kit@lightelligence
claude plugin install xverif@lightelligence
```

### 3. Antigravity CLI (`agy`)

直接安装（无需克隆本仓库）：

```bash
agy plugin install https://github.com/Lightelligence/dv-methodology-kit
agy plugin install https://github.com/Lightelligence/xverif
agy plugin list
```

或通过本仓库 CLI 一键批量安装：

```bash
python3 scripts/lightelligence_marketplace.py install --client agy --all
```

在共享 NFS / 内网 RHEL 环境中，可同步到共享目录并生成 `.agents/plugins.json`：

```bash
python3 scripts/lightelligence_marketplace.py sync --all --dir /shared/lightelligence-plugins
python3 scripts/lightelligence_marketplace.py agy-plugins-json --all --dir /shared/lightelligence-plugins
```

### 4. OpenCode v2

将插件仓库同步到本地稳定目录（默认 `${XDG_DATA_HOME:-$HOME/.local/share}/lightelligence-plugins`），并生成同时包含 `dv-methodology-kit`（`skills` + `instructions`）与 `xverif`（`skills` + `mcp.servers.xverif`）的 OpenCode v2 配置：

```bash
python3 scripts/lightelligence_marketplace.py sync --all
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/lightelligence"
export OPENCODE_CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/lightelligence/opencode.json"
python3 scripts/lightelligence_marketplace.py opencode --all > "$OPENCODE_CONFIG"
opencode
```

若已有自定义 `opencode.json`，可用 `--merge` 无损合并（不会直接覆盖原文件）：

```bash
python3 scripts/lightelligence_marketplace.py opencode --all \
  --merge "$HOME/.config/opencode/opencode.json" \
  --output "$HOME/.config/opencode/opencode.merged.json"
```

如果本地或 NFS 已有现成 checkout，可直接通过 `--plugin-path` 指定绝对路径：

```bash
python3 scripts/lightelligence_marketplace.py opencode --all \
  --plugin-path dv-methodology-kit=/path/to/dv-methodology-kit \
  --plugin-path xverif=/path/to/xverif
```

## RHEL / LSF 运行提示

- 使用 `xverif` 进行需要 EDA license 的 FSDB/VDB 查询前，请先 source 项目环境（如 `env/digital_env.sh`）并导出 `XVERIF_MCP_BACKEND=lsf` 与 `XVERIF_LSF_SESSION_QUEUE=syn`。
- 请勿在启用 `xverif` 插件的同时重复手动注册同名的 `xverif` MCP 服务。

## 后续接入新插件

1. 在目标插件仓库补齐多端清单：根目录 `plugin.json`（Agent Plugins 1.0.0）、`.antigravity-plugin/plugin.json`（可选 Antigravity 展示字段）、`.claude-plugin/plugin.json`。
2. 在 `catalog/plugins.json` 中新增插件条目。
3. 重新生成客户端清单并运行校验与单测：
   ```bash
   python3 scripts/lightelligence_marketplace.py generate
   python3 scripts/validate.py
   python3 -m unittest discover -s tests -v
   ```
4. 提交 Pull Request。
