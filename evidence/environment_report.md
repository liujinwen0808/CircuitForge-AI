# 环境盘点与配置报告（T01 证据）

- **检测时间**：2026-12-05T11:45–12:01+08:00
- **操作系统**：Microsoft Windows NT 10.0.26200.0 (Win32NT / Windows 11)
- **用户目录**：`C:\Users\ASUS`
- **工作区路径**：`E:\GMN\CircuitForge-AI`（E 盘剩余空间 112.37 GB；C 盘 36.46 GB；D 盘 33.48 GB；F 盘 650.08 GB）
- **权限与预算**：当前普通用户权限；新增软件与付费 API 预算为 **0 元**；未安装任何第三方未知来源软件；未读取或输出任何密钥。

## 1. 本机软件与工具链版本

| 组件 | 状态 | 检测版本 | 实际路径 |
| --- | --- | --- | --- |
| 嘉立创EDA(专业版) | PASS | `4.1.126` (`4.1.126.e878aa07`) | `E:\lceda-pro\lceda-pro.exe` |
| Google Antigravity | PASS | `2.34.0` | `C:\Users\ASUS\AppData\Local\Programs\antigravity\Antigravity.exe` |
| OpenCode Desktop / CLI | PASS | `2.2.5` | `D:\OpenCodeV2\OpenCode.exe` / `C:\Users\ASUS\AppData\Roaming\ai.opencode.desktop\cli\2.2.5-x64\opencode-cli.exe` |
| OpenAI Codex (本地 CLI) | PASS | `codex-cli 0.173.0-alpha.4.1` | `C:\Users\ASUS\AppData\Local\OpenAI\Codex\bin\4e09a9cebd63f38b\codex.exe` |
| Git | PASS | `2.55.0.windows.3` | `C:\Program Files\Git\cmd\git.exe` |
| Python | PASS | `3.13.14` | `C:\Users\ASUS\AppData\Local\Programs\Python\Python313\python.exe` |
| Node.js / npm | PASS | `v24.18.0` / `11.16.0` | `C:\Program Files\nodejs\node.exe` |

## 2. 嘉立创 EDA CLI 与桥接状态
- **本地官方文档**：`E:\lceda-pro\docs\cli-for-ai.md`、`easyeda-cli.md`、`easyeda-format.md`
- **`lceda-pro doctor`**：`ok: true`, `endpoint: JLCEDAProac042e01`, `connected: true`, `bridgeVersion: 4.1.126.e878aa07`, `versionMatch: true`, `resultChannel: true`
- **`lceda-pro mode query`**：`ok: true`, `mode: HALF_OFFLINE`
- **`lceda-pro session list`**：检测到用户已有窗口 `43269918-3845-49b0-b67b-71f9a3b54654`（严禁关闭或干扰），测试使用独立新建会话 `11f6ad0a-b1c4-4bc8-a45f-cbdab3b8404c`
- **`lceda-pro --mcp stdio`**：支持 MCP 协议 `2025-06-18`，暴露 3 个官方工具：`lceda-pro.help`、`lceda-pro.discover`、`lceda-pro.call`

## 3. MCP 配置与时间戳备份（见 `evidence/backups/backup_manifest.json`）

| 客户端 | 配置文件路径 | 原始状态与初始 SHA-256 | 合并后配置 |
| --- | --- | --- | --- |
| Antigravity | `C:\Users\ASUS\.gemini\config\mcp_config.json` | 0 字节 (`e3b0c442...`)，已备份 | `mcpServers.lceda` (`E:/lceda-pro/lceda-pro.exe --mcp stdio`) |
| OpenCode（项目级） | `E:\GMN\CircuitForge-AI\opencode.json` | 新建项目级（未改动全局配置，保留 `playwright`） | OpenCode v2.2.5 原生 `mcp.servers.lceda`，`opencode mcp list` 返回 `✓ lceda connected` |
| Codex（本地 GPT） | `C:\Users\ASUS\.codex\config.toml` | 3073 字节 (`f80459e0...`)，已备份 | `codex mcp add lceda` 成功，`codex mcp get lceda` 显示 `enabled: true` |

## 4. 网络与官方入口核查
- `https://oshwhub.com/activities/ai-hardware-tool-ecosystem`：HTTP 200（已抓取 2026-12-05 最新赛事规则原文）
- `https://github.com/easyeda/easyeda-client-cli`：HTTP 200（已核对 `README.md` 与本地 `docs/` 一致）
- `https://opencode.ai/docs/mcp-servers/`：HTTP 200
- `https://antigravity.google/docs`：HTTP 200
- `https://prodocs.lceda.cn/cn/api/guide/cli.html`：Python/PS TLS 握手偶发 EOF，已改用官方本地安装文档 `E:\lceda-pro\docs\easyeda-cli.md` 与 GitHub 官方仓 `easyeda/easyeda-client-cli` 核实。
- `https://developers.openai.com/codex/mcp`：HTTP 308 重定向，已以本地 `codex.exe mcp --help` 实测帮助为准。
