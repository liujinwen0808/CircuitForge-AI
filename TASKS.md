# TASKS.md — CircuitForge AI 任务清单

| 任务编号 | 阶段 | 负责人 | 状态 | 说明与验收依据 |
| --- | --- | --- | --- | --- |
| CF-001 | A. 环境盘点与备份 | Antigravity | DONE | 检测 OS/磁盘/工具链/EDA v4.1.126/OpenCode v2.2.5/Codex 0.173.0 并完成配置哈希备份 |
| CF-002 | B. EDA CLI与会话验证 | Antigravity | DONE | `doctor`/`mode query`/`session list`/`--mcp stdio` JSON-RPC 全部实测通过 |
| CF-003 | C. 双端与Codex MCP配置 | Antigravity | DONE | 合并 Antigravity `mcp_config.json`、项目级 `opencode.json`（v2.2.5 schema）及本地 Codex `lceda` |
| CF-004 | 03. 独立工程与协作核心 | Antigravity | DONE | 建立 `core/`、`adapters/`、`tests/`、`examples/`、`scripts/` 与协作治理文档 |
| CF-005 | 03. 赛事规则核对与合规准备 | Antigravity | DONE | 2026-12-05 实抓官方赛事页原文，生成核对表、报名草稿及官方练习实测记录 |
| CF-006 | 04. T01–T08 真实验收 | Antigravity + OpenCode + Codex | DONE | 独立 EDA 测试工程完成双端只读、受控写入、PNG/BOM/网表/DRC导出、互斥回滚、幂等运行与全套报告 |
| CF-007 | 后续研发 P1：官方API增量改版 | Antigravity | PENDING | 将规则引擎检查闭环接入官方 EDA 原理图/PCB 增量改版与自动回滚 |
| CF-008 | 后续研发 P2：官方练习与3案例实板 | Antigravity + OpenCode | PENDING | 完成 555 呼吸灯、ESP32 传感器板、降本改版在嘉立创 EDA 内的全流程实板验证 |
| CF-009 | 后续研发 P3：Pocket Synesthesia 外部验证 | Antigravity + GPT | PENDING | 仅在核心闭环通过后，作为外部实物验证样本测试规则引擎与增量改版 |
| CF-010 | 赛事发布与开源建仓 | User + Antigravity | IN_PROGRESS | 已完成 OSHWHub 报名立项与 GitHub 公开仓库 `liujinwen0808/CircuitForge-AI` 创建并推送；演示视频待后续录制发布 |
