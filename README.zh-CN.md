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
| **ASIC DV Flow** | `dv-methodology-kit@lightelligence` | [Lightelligence/dv-methodology-kit](https://github.com/Lightelligence/dv-methodology-kit) | 19 个跨项目通用 DV/性能/EDA 基础设施 Skill、确定性零 license VCS/RAL/GLS/复位/覆盖率/Diff 分析脚本、Checklist、模板与通用 RHEL/LSF 规则 |
| **xverif** | `xverif@lightelligence` | [Lightelligence/xverif-plugin](https://github.com/Lightelligence/xverif-plugin) | 5 个验证调试 Skill（`xverif`、`x-npi`、`xsimdebug`、`xverif-admin`、`xwiki`）+ 统一 stdio MCP 服务（FSDB 波形、覆盖率、位运算、日志与 SVA） |
| **RTL / SoC Design Kit** | `claude-kit@lightelligence` | [Lightelligence/claude_kit](https://github.com/Lightelligence/claude_kit) | 16 个 RTL/CRG/寄存器/地址映射/SoC 集成/PD Skill、14 个协议知识包、Verilog 编码规则与轻量默认 `soc-lsp` MCP（`silicon-crew` 生成器按需启用） |

## 四端快速安装

### 1. Codex

```bash
codex plugin marketplace add Lightelligence/dv-plugins
codex plugin add dv-methodology-kit@lightelligence
codex plugin add xverif@lightelligence
# RTL/SoC 设计集成（或需要 soc-lsp / 协议知识包时）按需安装：
codex plugin add claude-kit@lightelligence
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
# RTL/SoC 设计集成（或需要 soc-lsp / 协议知识包时）按需安装：
claude plugin install claude-kit@lightelligence
```

### 3. Antigravity CLI (`agy`)

> 说明：`agy` 目前原生支持官方/合作市场（`@antigravity-plugins-official`、`@antigravity-plugins-partners`）、GitHub 仓库 URL 与本地目录安装（暂不支持第三方自定义 `marketplace add`）。

**方式 A — 直接通过 GitHub URL 安装（推荐，无需克隆本仓库）：**

```bash
agy plugin install https://github.com/Lightelligence/dv-methodology-kit
agy plugin install https://github.com/Lightelligence/xverif-plugin
agy plugin install https://github.com/Lightelligence/claude_kit
agy plugin list
```

**方式 B — 通过 `Lightelligence/dv-plugins` 一键批量安装：**

```bash
git clone https://github.com/Lightelligence/dv-plugins.git
python3 dv-plugins/scripts/lightelligence_marketplace.py install --client agy --all
```

**方式 C — 从已安装的 Claude Code 插件直接导入：**

```bash
agy plugin import claude
```

**方式 D — 交互式 TUI（`/plugin`）或共享 NFS `.agents/plugins.json`：**

```text
/plugin install /path/to/dv-methodology-kit
/plugin install /path/to/xverif
/plugin list
```

在共享 NFS / 内网 RHEL 环境中，可同步到共享目录并生成 `.agents/plugins.json`：

```bash
python3 dv-plugins/scripts/lightelligence_marketplace.py sync --all --dir /shared/dv-plugins
python3 dv-plugins/scripts/lightelligence_marketplace.py agy-plugins-json --all --dir /shared/dv-plugins > .agents/plugins.json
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

## DV Lead 落地与治理清单（团队使用指南）

本节明确 **DV Lead**（或 Methodology Owner）在芯片验证团队推行与运维 `dv-methodology-kit` + `xverif` 插件时的具体职责与操作步骤。

### 1. 团队共享环境一次性搭建（RHEL / NFS 内网推荐）

1. **将同步目录放在 `dv-plugins` 仓库之外**，避免污染 `dv-plugins` 自身的 Git 工作区：
   ```text
   <SHARED_ROOT>/
   ├── dv-plugins/         # 纯净 marketplace 仓库（仅用于 git pull 和执行管理脚本）
   ├── xverif/             # 可选：团队共享 xverif 核心引擎目录（shared 模式复用）
   ├── plugins-stable/     # 全员默认稳定通道（建议锁定 Release tag）
   └── plugins-canary/     # 可选：Pilot / 工具组验证通道（跟踪 main 最新提交）
   ```
2. **同步插件到共享 `stable` 目录**：
   ```bash
   python3 <SHARED_ROOT>/dv-plugins/scripts/lightelligence_marketplace.py sync --all \
     --dir <SHARED_ROOT>/plugins-stable
   ```
3. **使用全团队可访问的公共 Python 环境完成初始化与体检**（共享 venv、共享 conda 环境或全员共用的公共 symlink，切勿使用仅个人可读的私有目录）：
   ```bash
   # 若未复用外部共享 xverif 引擎，首次需执行 init 初始化 venv
   # python3 <SHARED_ROOT>/plugins-stable/xverif/scripts/xverif_plugin.py init

   python3 <SHARED_ROOT>/plugins-stable/dv-methodology-kit/scripts/dv_kit_plugin.py doctor
   python3 <SHARED_ROOT>/plugins-stable/xverif/scripts/xverif_plugin.py doctor
   ```
   验收标准：`dv_kit_plugin.py doctor` 输出 `"ok": true`；`xverif_plugin.py doctor` 输出 `"mcp_import": "ok"`、`"missing_native": []`，且 `python` 与 `home` 均为全团队有读/执行权限的共享路径。
4. **预生成共享客户端配置并做跨账号验收**：
   ```bash
   python3 <SHARED_ROOT>/dv-plugins/scripts/lightelligence_marketplace.py opencode --all \
     --plugin-path dv-methodology-kit=<SHARED_ROOT>/plugins-stable/dv-methodology-kit \
     --plugin-path xverif=<SHARED_ROOT>/plugins-stable/xverif \
     > <SHARED_ROOT>/plugins-stable/opencode.json

   python3 <SHARED_ROOT>/dv-plugins/scripts/lightelligence_marketplace.py agy-plugins-json --all \
     --dir <SHARED_ROOT>/plugins-stable > <SHARED_ROOT>/plugins-stable/agy-plugins.json
   ```
   确认 `<SHARED_ROOT>/plugins-stable`（及共享 `xverif`）具备全员只读执行权限（`chmod -R a+rX`），并请另一位同事复跑两条 `doctor` 命令确认无个人环境依赖。

### 2. 新芯片项目接入（每个项目执行一次）

1. **在芯片项目根目录创建 `.dv-kit/profile.json`**：从 `dv-methodology-kit/templates/project_profile.example.json` 拷贝并填入本项目的 `env_script`、LSF 队列/资源配额、Bazel target 模板、Jira `project_key`/`components` 以及 `wave_inspector` 路径。严禁将项目路径或机密信息提交回公共插件仓。
2. **在项目环境脚本（如 `env/digital_env.sh`）统一导出运行时变量**：
   ```bash
   export XVERIF_MCP_BACKEND=lsf
   export XVERIF_LSF_SESSION_QUEUE=syn
   # 若采用外部共享 xverif 引擎（shared 模式），显式固定路径：
   export XVERIF_HOME=<SHARED_ROOT>/xverif
   # 若采用共享 NFS OpenCode 配置：
   export OPENCODE_CONFIG=<SHARED_ROOT>/plugins-stable/opencode.json
   ```
   使用 Antigravity CLI 的团队可将指向 `<SHARED_ROOT>/plugins-stable` 的 `.agents/plugins.json` 放入项目仓库或团队共享路径。
3. **精简重复配置并执行零 License 环境体检**：
   - 项目级 `AGENTS.md` / `CLAUDE.md` 只保留芯片架构与项目特有约定，移除已由插件覆盖的通用 UVM/VCS/LSF 规则；
   - 提醒团队移除手工配置的同名裸 `xverif` MCP，避免与 `xverif` 插件重复拉起进程；
   - 运行环境检查：
     ```bash
     python3 <SHARED_ROOT>/plugins-stable/dv-methodology-kit/scripts/check_eda_env.py \
       --profile .dv-kit/profile.json --strict
     ```

### 3. 项目执行期日常治理（持续）

- **冻结基准与权限隔离**：通过 Git PR 审核并冻结 Testplan 与 Performance `plan.json` / 验收标准，禁止工程师或 Agent 私自删减 Mandatory Scenario 或下调性能/覆盖率阈值。
- **强制独立会话 Review**：关键模块的 `dv-review`、`dv-perf-review` 与 `wave-inspector` 波形盲审必须另开干净的 Agent 会话，与开发上下文隔离。
- **坚持确定性门禁**：日志、回归、心跳与性能脚本报出的任何 `SUSPECT_PASS` 一律按阻断项处理，最终 Sign-off 必须由确定性脚本/CI Gate 裁决，不得由 LLM 主观放行。
- **明确静态规范边界**：代码风格与宏规范检查仅作用于 **in-house 代码**，不对 vendor IP/VIP 强行报错。

### 4. 版本升级、Tape-out 冻结与回滚

- **关注每日健康巡检**：`.github/workflows/upstream-health.yml` 每日 04:00 UTC+8 自动拉取两个上游插件并运行 `doctor` 校验。
- **Tape-out 冻结期锁定版本**：执行 `python3 scripts/lightelligence_marketplace.py pin dv-methodology-kit=<TAG>`；上游发新版本后先审阅自动创建的 `sync/plugin-releases` PR，合并后再同步刷新 `<SHARED_ROOT>/plugins-stable` 并重跑 `doctor`。
- **分钟级回滚**：如新版触发异常，切回上一稳定 tag 重新 `sync`（或切换 `plugins-stable` 软链）即可全员恢复。

## RHEL / LSF 运行提示

- 使用 `xverif` 进行需要 EDA license 的 FSDB/VDB 查询前，请先 source 项目环境（如 `env/digital_env.sh`）并导出 `XVERIF_MCP_BACKEND=lsf` 与 `XVERIF_LSF_SESSION_QUEUE=syn`。
- 请勿在启用 `xverif` 插件的同时重复手动注册同名的 `xverif` MCP 服务。

## 版本锁定（Tag Pinning）与跨仓健康巡检

默认情况下各插件跟踪其默认分支（`main`）。在 Tape-out 冻结期或共享 NFS 双通道部署（`stable` / `canary`）时，可在 `catalog/plugins.json` 中为任意插件锁定 Release tag：

```bash
# 锁定到指定 Release tag（自动更新 catalog/plugins.json 并重新生成客户端 marketplace.json）
python3 scripts/lightelligence_marketplace.py pin dv-methodology-kit=v0.8.0

# 默认按锁定 ref 同步（传 --latest 强制拉取最新默认分支，或 --ref NAME=TAG 临时覆盖）
python3 scripts/lightelligence_marketplace.py sync --all
python3 scripts/lightelligence_marketplace.py sync --all --latest

# 解除锁定，恢复跟踪默认分支
python3 scripts/lightelligence_marketplace.py pin --unpin dv-methodology-kit

# 本地执行跨仓健康巡检（拉取所有上游插件、运行各插件 doctor 并校验联合 OpenCode / agy 配置）
python3 scripts/check_upstreams.py --mode latest
```

仓库内置 `.github/workflows/upstream-health.yml`，支持三种联动触发：
- **每日定时拉取**（04:00 UTC+8，紧跟 `xverif-plugin` 03:00 上游同步之后，零额外 Secret）；
- **即时事件推送**（监听 `repository_dispatch: upstream-plugin-updated`；在上游插件仓配置 `DV_PLUGINS_DISPATCH_TOKEN` Secret 即可秒级联动，未配置时静默回退到每日定时）；
- **手动触发**（`workflow_dispatch`，可选 `mode=latest/pinned` 与 `pin_releases=true`）。

若已锁定 `ref` 的插件发布了新 Release tag（或手动勾选 `pin_releases`），CI 会先跑完跨仓校验，再自动创建/更新滚动 PR（`sync/plugin-releases`）交由人工审阅合并，不静默自动合入。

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
