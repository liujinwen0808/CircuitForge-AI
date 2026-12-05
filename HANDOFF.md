# HANDOFF.md — 多 AI 协作交接与 GPT 审查单

> 用途：在 Antigravity（主执行）、OpenCode（复核与测试）、GPT / 本地 Codex（设计审查）之间传递上下文、约束与审查意见。即使未启用付费 API，也可通过本文件与 `evidence/handoffs/` 目录完成零成本人工/半自动交接。

## 1. 当前系统接入状态（实测）
- **Google Antigravity (2.34.0)**：已配置 `~/.gemini/config/mcp_config.json` (`mcpServers.lceda`)。
- **OpenCode (v2.2.5)**：已配置项目级 `opencode.json`，`opencode-cli.exe mcp list` 实测 `✓ lceda connected`。
- **GPT / 本地 Codex (0.173.0-alpha.4.1)**：已通过官方 `codex mcp add lceda` 接入本地 MCP（不产生额外 API 费用）；同时提供 `FileHandoffAdapter` 文件交接包，支持网页/手机 ChatGPT 人工审查。

## 2. 交接记录

### HANDOFF-001：环境与基础架构初建交接（Antigravity -> OpenCode & GPT/Codex）
- **时间**：2026-12-05
- **交付内容**：
  1. 幂等初始化/体检/回滚脚本：`scripts/setup.ps1`、`scripts/doctor.ps1`、`scripts/rollback.ps1`
  2. 确定性硬件检查引擎：`core/rules_engine.py`（GPIO/I²C/电源预算/BOM）
  3. 工程互斥锁与快照回滚：`core/lock_manager.py`
  4. 官方 EDA 适配器与统一模型适配器：`adapters/lceda_cli.py`、`adapters/model_adapter.py`
  5. 3 个独立可运行案例：`examples/01_basic_555_breather`、`examples/02_esp32_sensor_board`、`examples/03_cost_down_revision`
- **请 OpenCode 复核项**：
  - 验证本机 OpenCode 对同一独立测试 EDA 工程的只读工具发现与读取结果（T02 / T03 读回校验）。
  - 运行 `python -m unittest discover -s tests -v` 与 `python examples/run_examples.py`。
- **请 GPT / Codex 审查项**：
  - 审查 `core/rules_engine.py` 的电气规则阈值（如 LDO 热耗散、I²C 上拉范围、ESP32-S3 峰值 Wi-Fi TX 电流 550mA 估算）是否合理。
  - 审查 `DECISIONS.md` 中关于多客户端 MCP 直连绕过锁的边界声明与后续统一网关演进方向。

## 3. 待用户人工介入项（最小步骤）
1. **公开仓库与推送**：确认后在 GitHub 新建公开仓库 `CircuitForge-AI` 并推送连续开发记录（赛事硬性要求）。
2. **正式报名立项**：本人登录 OSHWHub (`https://oshwhub.com/activities/ai-hardware-tool-ecosystem`) 粘贴 `evidence/registration_draft.md` 提交报名，并扫码加入官方交流群。
3. **Antigravity MCP 热重载确认**：如当前对话未显示 `lceda` 工具，可在 Antigravity UI 点击 `... > MCP Servers` 刷新或新开会话加载 `~/.gemini/config/mcp_config.json`。
4. **演示视频录制**：后续功能完备后录制真实操作与异常处理演示视频，附带必填话题 `#嘉立创EDA AI生态热身赛`。
