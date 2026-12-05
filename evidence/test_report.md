# CircuitForge AI — T01–T08 真实验收测试报告

- **执行日期**：2026-12-05 (`11:45` – `12:06 +08:00`)
- **测试对象**：独立新建嘉立创 EDA 专业版测试工程 `CircuitForge Test circuitforge-test-20261205-120001`
  - **工程 UUID**：`2885de87d23f08a99aaf7aa5212318d654bd7bb1e41ccb18e12ae492aec78c20`
  - **独立测试会话 ID**：`11f6ad0a-b1c4-4bc8-a45f-cbdab3b8404c`（已于验证结束后通过 `session.close --destroy` 清理；用户原有窗口 `43269918-3845-49b0-b67b-71f9a3b54654` 全程未触碰、未关闭）
- **实测客户端与版本**：
  - 嘉立创 EDA 专业版 `4.1.126` (`4.1.126.e878aa07`)，`HALF_OFFLINE` 模式
  - Google Antigravity `2.34.0`（原生 `lceda` MCP 工具实测调用）
  - OpenCode `v2.2.5`（项目级 `opencode.json`，`opencode/mimo-v2.6-flash-free` 零成本免费模型实测调用 `tools.lceda["lceda-pro_call"]`）
  - OpenAI Codex CLI `0.173.0-alpha.4.1`（本地 MCP `lceda` 实测注册 + 零成本文件交接包）

## 验收总览表

| 编号 | 验收项 | 状态 | 关键实测结果 | 证据路径 |
| --- | --- | --- | --- | --- |
| **T01** | 环境与依赖检测 | **PASS** | OS/Git 2.55.0/Python 3.13.14/Node v24.18.0/LCEDA 4.1.126 桥接与会话、3 个 AI 客户端配置、8/8 单元测试全部通过 | `evidence/environment_report.md`, `evidence/logs/t01_doctor.log` |
| **T02** | 双端只读（Antigravity + OpenCode） | **PASS** | Antigravity 原生 `lceda-pro.help` & `lceda-pro.call` 发现 10 组命令并读取工程；OpenCode 日志 `mcp connected server=lceda tools=3` 且实测调用 `tools.lceda["lceda-pro_call"]` 读取同一测试工程 | `evidence/logs/eda_acceptance_run.json`, `evidence/logs/t02_t03_opencode_readback.log` |
| **T03** | 受控写入与跨端读回校验 | **PASS** | 单一执行者 Antigravity 经互斥锁放置真实立创库器件（`NE555P C46749`、`10kΩ C25804`、`100nF C14663` + `VCC`/`GND`）、按精确引脚坐标连线（`RC_NODE`、`TIMING_TRIG`）并保存；OpenCode 独立读回确认 `componentCount: 6, wireCount: 4` | `evidence/logs/eda_acceptance_run.json`, `evidence/logs/t02_t03_opencode_readback.log`, `evidence/eda_exports/schematic_preview.png` |
| **T04** | 工程导出（按实际 API 能力） | **PASS**（原理图全项） / PCB 导出标注待后续 | 成功导出真实原理图 PNG (`277,320 B`)、CSV BOM (`612 B`，含 3 行真实 LCSC 料号)、Protel2 网表 (`3,538 B`) 及原理图 DRC (`3` 条真实 warning)；PCB 布局布线与 Gerber/PCB 截图本阶段未生成，如实标注待 CF-007/CF-008 | `evidence/eda_exports/schematic_preview.png`, `evidence/eda_exports/bom.csv`, `evidence/eda_exports/netlist.net`, `evidence/eda_exports/sch_drc_result.json` |
| **T05** | 互斥锁拒绝与故障快照恢复 | **PASS** | 第二并发写入请求（`owner=opencode`）被原子锁 `LockAcquisitionError` 拒绝；模拟写中断后快照自动回滚并通过基准 SHA-256 校验，EDA 端重读确认 `componentCount=6, wireCount=4` 完好；单元测试 3/3 通过 | `evidence/logs/eda_acceptance_run.json`, `tests/test_lock_and_recovery.py` |
| **T06** | 初始化脚本重复运行（幂等性） | **PASS** | 再次执行 `scripts/setup.ps1`，Antigravity / OpenCode / Codex 三项均输出 `UNCHANGED`，不重复写入配置、不破坏现有文件；`rollback.ps1` Dry-Run 校验基准备份与哈希正常 | `evidence/logs/t06_setup_run2.log`, `evidence/logs/rollback_dryrun.log` |
| **T07** | GPT 分支验证 | **PASS** | 检测到本机已安装 `codex-cli 0.173.0-alpha.4.1`，已通过官方 `codex mcp add lceda` 接入并验证 `enabled: true`；同时实测 `FileHandoffAdapter` 生成 `handoff_REV-001.md` 文件交接包；`ReservedPaidAPIAdapter` 默认 `DISABLED`（0 元成本守卫） | `evidence/logs/t07_gpt_branch.json`, `evidence/handoffs/handoff_REV-001.md` |
| **T08** | 赛事合规准备 | **PASS**（本地就绪；公开仓库/报名待用户确认） | 2026-12-05 实抓官方赛事规则核对表、555 呼吸灯官方练习案例与真实 EDA 测试产物、报名立项草稿、3 个独立可运行案例全部通过、本地 Git 初始提交就绪；公开仓库推送与 OSHWHub 提交按授权边界交由用户确认 | `evidence/competition_rules_checklist.md`, `evidence/registration_draft.md`, `README.md` |

---

## 逐项真实执行详情

### T01 环境检测
- **命令**：`powershell -ExecutionPolicy Bypass -File scripts\doctor.ps1`
- **时间**：`2026-12-05T12:01:20+08:00`
- **返回值**：退出码 `0`；`lceda-pro doctor` 返回 `{"ok":true,"value":{"endpoint":"JLCEDAProac042e01","connected":true,"bridgeVersion":"4.1.126.e878aa07","versionMatch":true,"resultChannel":true}}`；`lceda-pro mode query` 返回 `HALF_OFFLINE`；`opencode-cli mcp list` 返回 `✓ lceda connected`、`✓ playwright connected`；`unittest` 8/8 OK。

### T02 双端只读
- **Antigravity 端**：
  - 工具：`call_mcp_tool(ServerName="lceda", ToolName="lceda-pro.help")` 与 `call_mcp_tool(ServerName="lceda", ToolName="lceda-pro.call")`
  - 时间：`2026-12-05T12:05:15+08:00`
  - 返回：`{"ok":true,"path":"invoke","data":{"projectUuid":"2885de87d23f08a99aaf7aa5212318d654bd7bb1e41ccb18e12ae492aec78c20","friendlyName":"CircuitForge Test circuitforge-test-20261205-120001","componentCount":6,"wireCount":4}}`
- **OpenCode 端**：
  - 命令：`python scripts/verify_opencode_readback.py 11f6ad0a-b1c4-4bc8-a45f-cbdab3b8404c`（内部执行 `opencode-cli.exe run -m opencode/mimo-v2.6-flash-free --auto ...`）
  - 服务器日志：`message="mcp connected" server=lceda tools=3 directory="E:\GMN\CircuitForge-AI"`
  - 工具调用：`tools.lceda["lceda-pro_call"]` (`path="invoke"`)
  - 时间：`2026-12-05T12:05:50+08:00`
  - 返回：`projectUuid: "2885de87d23f08a99aaf7aa5212318d654bd7bb1e41ccb18e12ae492aec78c20"`, `componentCount: 6`, `wireCount: 4`，与 Antigravity 读值完全一致。

### T03 受控写入
- **命令**：`python scripts/run_eda_acceptance.py --keep-session`
- **执行者**：Antigravity（唯一写者），经 `ControlledWriteTransaction` 持有锁 `TASK-1710C85472`
- **调用 API**：`eda.dmt_Project.createProject`、`eda.dmt_Board.createBoard`、`eda.lib_Device.getByLcscIds`（`C25804`/`C14663`/`C46749`）、`eda.sch_PrimitiveComponent.create`、`eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId`、`eda.sch_PrimitiveWire.create`、`eda.sch_PrimitiveComponent.createNetFlag`、`eda.sch_Document.save`
- **返回值**：`u1Id=2306b90c20fd422e`, `r1Id=f3be43fe339422bb`, `c1Id=a38144d517f16503`, `wire1Id=3af1b58b6a4980cf`, `wire2Id=6afd545985d4837d`, `componentCount=6`, `wireCount=4`；随后由 OpenCode 读回一致。

### T04 工程导出
- **调用 API**：`eda.sch_Drc.check(true, false, true)`、`eda.sch_ManufactureData.getBomFile(..., 'csv')`、`eda.sch_ManufactureData.getNetlistFile(..., 'Protel2')`、`eda.sch_ManufactureData.getPngFile(..., {width: 1600})`
- **真实产物**：
  - `evidence/eda_exports/schematic_preview.png`（277,320 字节，已人工/视觉核验清晰展示 `NE555P`、`R1 10kΩ`、`C1 100nF`、`RC_NODE`、`TIMING_TRIG`、`VCC`、`GND` 与完整图框）
  - `evidence/eda_exports/bom.csv`（612 字节，3 行立创 BOM：`C14663`/`C25804`/`C46749`）
  - `evidence/eda_exports/netlist.net`（3,538 字节，`PROTEL NETLIST 2.0`）
  - `evidence/eda_exports/sch_drc_result.json`（3 条真实告警：2 条 `SHOWDANDLING` + 1 条 `CHECKFLOATPIN`）
- **边界说明**：当前测试仅放置原理图器件，尚未执行原理图转 PCB 与 PCB 布线，因此 PCB 截图与 PCB DRC 未在此轮生成，计划于 CF-007/CF-008 阶段补齐。

### T05 互斥与恢复
- **并发锁拒绝**：写事务持有锁期间，`tx.mutex.acquire(task_id="T05-CONCURRENT-WRITER", owner="opencode", project_id="2885de87...")` 抛出 `LockAcquisitionError`，错误记录完整落盘。
- **故障回滚与重开校验**：注入 `RuntimeError("Simulated EDA mid-write failure for T05 rollback test")` 后，`SnapshotManager.restore_snapshot` 自动恢复基准状态并校验 SHA-256 一致；随后通过 EDA CLI 重读工程确认 `componentCount=6, wireCount=4` 未受损。
- **诚实边界提醒**：客户端直连 `lceda-pro --mcp stdio` 可绕过应用层自建锁，统一网关生效前须遵守单写策略。

### T06 重复运行
- **命令**：连续执行两次 `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1`
- **第二次运行结果**：`antigravity: UNCHANGED`、`opencode_project: UNCHANGED`、`codex: UNCHANGED`，配置无重复、不破坏现有文件。

### T07 GPT 分支
- **本地 Codex**：`codex-cli 0.173.0-alpha.4.1` 已配置 `lceda` stdio MCP（`enabled: true`）。
- **文件交接**：`FileHandoffAdapter` 生成 `evidence/handoffs/handoff_REV-001.md`（状态 `HANDOFF_READY`），可直接用于网页/手机 ChatGPT 设计审查。
- **零成本守卫**：`ReservedPaidAPIAdapter` 返回 `DISABLED`。

### T08 赛事合规
- **官方规则抓取**：`2026-12-05` 实测 HTTP 200 抓取 `https://oshwhub.com/activities/ai-hardware-tool-ecosystem`，核对表见 `evidence/competition_rules_checklist.md`。
- **3 个独立案例实测**：`python examples/run_examples.py` 全部 3 项 `PASS`（`01_basic_555_breather` ¥2.56、`02_esp32_sensor_board` ¥39.01、`03_cost_down_revision` ¥19.67）。
- **用户介入项**：公开 GitHub 仓库创建与推送、演示视频录制及 OSHWHub 本人登录报名立项，均严格等待用户确认。
