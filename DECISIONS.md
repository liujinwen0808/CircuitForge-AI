# DECISIONS.md — 架构与环境配置决策记录

## ADR-001：独立参赛工作区选址 `E:\GMN\CircuitForge-AI`
- **背景**：当前用户活跃工作区为 `E:\GMN`（E 盘剩余空间 112.37 GB），且根目录已有系统维护脚本，为避免冲突同时保持在用户工作区内创建独立 Git 仓库。
- **决策**：在 `E:\GMN\CircuitForge-AI` 初始化独立 Git 仓库，绝不触碰或覆盖现有文件或外部 `Pocket Synesthesia` 项目。

## ADR-002：OpenCode v2.2.5 采用项目级 `opencode.json` 与原生 `mcp.servers` 结构
- **背景**：实测本机已安装 OpenCode `v2.2.5`（桌面端 `D:\OpenCodeV2\OpenCode.exe`，CLI `C:\Users\ASUS\AppData\Roaming\ai.opencode.desktop\cli\2.2.5-x64\opencode-cli.exe`）。任务书候选格式 `mcp.lceda` 在 OpenCode v2.2.5 中会触发 legacy normalization 警告；通过 `opencode-cli.exe mcp add` 与 `opencode-cli.exe debug config` 校验确认，v2.2.5 原生格式为 `mcp.servers.lceda`（字段 `disabled: false`）。
- **决策**：在项目根目录写入原生 v2.2.5 `opencode.json`，不修改用户全局 `~/.config/opencode/opencode.json`（保留现有 `playwright` 与本地模型配置）。重载后 `opencode-cli.exe mcp list` 实测返回 `✓ lceda connected`。

## ADR-003：Antigravity MCP 配置路径采用 `~/.gemini/config/mcp_config.json`
- **背景**：核查 Antigravity 2.34.0 内置官方文档（`agy-customizations/docs/mcp_servers.md`）及本地目录结构，确认 `~/.gemini/config/.migrated` 与 `~/.gemini/config/mcp_config.json` 为全局 MCP 配置入口。
- **决策**：先备份原 0 字节文件（记录 SHA-256 `e3b0c442...`），再合并 `mcpServers.lceda`，指向 `E:/lceda-pro/lceda-pro.exe` 与 `["--mcp", "stdio"]`。

## ADR-004：GPT 接入分支采取“本地 Codex MCP 实测接入 + 文件交接双轨并行”
- **背景**：环境检测发现本机已安装本地 OpenAI Codex CLI（`codex-cli 0.173.0-alpha.4.1`，配置位于 `~/.codex/config.toml`），支持官方 `codex mcp add`。
- **决策**：
  1. 备份 `~/.codex/config.toml` 后通过官方 `codex mcp add lceda -- E:\lceda-pro\lceda-pro.exe --mcp stdio` 完成本地接入（0 额外费用）。
  2. 同时保留 `HANDOFF.md` 与 `FileHandoffAdapter` 文件交接流程，供网页/手机 ChatGPT 审查使用。
  3. `ReservedPaidAPIAdapter` 默认禁用，未获用户明确批准绝不配置付费 API。

## ADR-005：Windows PowerShell 调用 `lceda-pro.exe` 的输出捕获方案
- **背景**：`lceda-pro.exe` 为 Electron GUI 子系统程序，在 PowerShell 中直接 `$x = & lceda-pro ...` 或重定向会得到空输出（官方 `--help` 的 `Invocation notes` 亦明确说明）。
- **决策**：在所有 PowerShell 脚本中统一使用 `(& $lceda ... | Out-String)`，在 Python 适配器中使用 `subprocess.run(..., capture_output=True)`。同时注意 `lceda-pro --mcp stdio` 输出前会带有一个前导换行 `\n`，解析器需忽略空行。

## ADR-006：工程级互斥锁与诚实安全边界
- **背景**：多 AI 客户端并行只读安全，但并发写入易导致 `.eprj3` 状态损坏。
- **决策**：在 `core/lock_manager.py` 实现原子文件锁（`O_CREAT | O_EXCL`）、任务队列、写前 SHA-256 快照与失败自动回滚。**明确声明**：外部客户端直连 `lceda-pro --mcp stdio` 可绕过应用层锁，因此在统一 MCP 网关落地前，仅允许单一指定执行者写入 EDA。
