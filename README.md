# CircuitForge AI

> **#嘉立创EDA AI生态热身赛**

**CircuitForge AI** 是一款基于 **嘉立创 EDA 专业版官方 CLI (`lceda-pro`) 与 MCP (`--mcp stdio`)** 的约束驱动型多 AI 硬件设计与受控改版工作流，致力于解决 AI 辅助画板中的“电气约束违规、多客户端并发写坏工程、改版难以回滚”三大核心痛点。

> **独立立项声明**：本仓库为「嘉立创EDA AI驱动硬件开发工具生态热身赛」期间全新独立立项作品（2026-12-05 启动），不覆盖或冒充任何既有硬件项目。

---

## 核心能力与架构

```text
CircuitForge-AI/
├── core/
│   ├── rules_engine.py       # 确定性硬件检查引擎（GPIO / I²C / 电源电流与热耗散 / BOM 约束）
│   └── lock_manager.py       # 统一任务队列、原子工程级互斥锁、SHA-256 基准快照与失败自动回滚
├── adapters/
│   ├── lceda_cli.py          # 嘉立创 EDA 专业版官方 CLI & MCP stdio 协议适配层
│   └── model_adapter.py      # 统一多模型适配器（本地 Codex / 文件交接 / 零成本付费 API 守卫）
├── examples/                 # 3 个独立可运行硬件设计案例 + 一键运行器
│   ├── 01_basic_555_breather/
│   ├── 02_esp32_sensor_board/
│   ├── 03_cost_down_revision/
│   └── run_examples.py
├── scripts/                  # Windows PowerShell 幂等初始化、体检、回滚与 EDA 验收脚本
│   ├── setup.ps1
│   ├── doctor.ps1
│   ├── rollback.ps1
│   ├── configure_mcp.py
│   └── run_eda_acceptance.py
├── tests/                    # 确定性单元测试（规则引擎 / 互斥锁与回滚 / 模型适配）
├── evidence/                 # 真实命令日志、EDA 导出产物、环境与验收报告、赛事核对表与报名草稿
├── opencode.json             # OpenCode v2.2.5 项目级 MCP 配置（原生 mcp.servers 结构）
├── AGENTS.md                 # 多 AI 角色分工、写入锁边界与验收规范
├── PROJECT_STATE.json        # 环境版本、会话、配置与验收实时状态
├── CONSTRAINTS.json          # 硬件约束与零成本策略定义
├── TASKS.md / DECISIONS.md / HANDOFF.md
```

### 写作与并发安全边界（诚实声明）
- `core/lock_manager.py` 通过 `O_CREAT | O_EXCL` 实现工程级原子互斥锁、任务队列、写前快照与异常回滚。
- **重要边界**：外部 AI 客户端若直连 `lceda-pro --mcp stdio` **可绕过**应用层自建锁。在统一 MCP 网关落地之前，策略上**严禁**多客户端并发写入同一工程，仅允许三方并行只读、单一指定执行者写入。

---

## 安装与运行步骤（Windows / 0 元新增预算）

### 1. 前置要求
- **嘉立创 EDA 专业版桌面客户端** ≥ V4.1.70（实测版本：`V4.1.126` / `4.1.126.e878aa07`），并保持客户端运行。
- **Python** ≥ 3.10（实测 `3.13.14`）、**Git**（实测 `2.55.0`）、**Node.js**（实测 `v24.18.0`）。
- 本机 AI 客户端（按需）：Google Antigravity (`2.34.0`)、OpenCode (`v2.2.5`)、OpenAI Codex CLI (`0.173.0-alpha.4.1`)。

### 2. 一键幂等初始化（自动备份已有配置并合并 `lceda` MCP）
```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

### 3. 全链路环境体检与单元测试
```powershell
powershell -ExecutionPolicy Bypass -File scripts\doctor.ps1
```

### 4. 配置回滚（默认 Dry-Run 预览，加 `-Apply` 执行真实恢复并校验 SHA-256）
```powershell
powershell -ExecutionPolicy Bypass -File scripts\rollback.ps1
# 如需真正恢复修改前的 MCP 配置：
# powershell -ExecutionPolicy Bypass -File scripts\rollback.ps1 -Apply
```

### 5. 运行全部单元测试与 3 个独立硬件案例
```powershell
python -m unittest discover -s tests -p "test_*.py" -v
python examples\run_examples.py
```

### 6. 在嘉立创 EDA 独立测试工程执行真实读写、导出与回滚闭环
```powershell
python scripts\run_eda_acceptance.py
```

---

## 3 个可运行测试案例与预期结果

| 案例目录 | 场景说明 | 运行命令 | 预期与实测结果 |
| --- | --- | --- | --- |
| `examples/01_basic_555_breather` | 基础电路（呼应官方报名前练习）：锂电池供电 Type-C 充电 555 呼吸灯板 | `python examples\run_examples.py` | `status: PASS`，`error_count: 0`，BOM 合计 `¥2.56`（≤ ¥12.00），VBUS 400mA/500mA、VBAT 30mA/300mA |
| `examples/02_esp32_sensor_board` | ESP32-S3 多传感器采集板（BME280/SHT40/OLED + Wi-Fi TX 550mA 峰值） | `python examples\run_examples.py` | `status: PASS`，`error_count: 0`，I²C 3 器件无地址碰撞且带 4.7k 上拉，3V3_MAIN 峰值 697.2mA/1500mA，BOM `¥39.01`（≤ ¥55.00） |
| `examples/03_cost_down_revision` | 降本改版案例：保留锁定电气/封装约束，对比 r1(¥48.90) 降本至 ≤ ¥28.00 | `python examples\run_examples.py` | `status: PASS`，`error_count: 0`，BOM 降至 `¥19.67`，3V3_MAIN 保留 1.5A Buck（峰值 382.6mA），零 0201 封装违规 |

同时，`tests/test_rules_engine.py` 包含负向故障注入用例，可确定性拦截 `GPIO-001/002/003`、`I2C-001/002`、`PWR-001/003`、`BOM-001/002/003` 等 10 类电气与 BOM 违规。

---

## 目标验收表（T01–T08）

详细逐项证据、命令、返回值与产物路径见 [`evidence/test_report.md`](./evidence/test_report.md)。

| 验收项 | 目标条件 | 证据路径 |
| --- | --- | --- |
| T01 环境 | OS/依赖/EDA CLI 会话/双端配置体检通过 | `evidence/environment_report.md`, `evidence/logs/t01_doctor.log` |
| T02 双端只读 | Antigravity 与 OpenCode 分别发现工具并只读查询同一测试工程 | `evidence/logs/eda_acceptance_run.json`, `evidence/logs/t02_t03_opencode_readback.log` |
| T03 受控写入 | 单一执行者放置真实器件、连线、保存，另一端读回校验 | `evidence/logs/eda_acceptance_run.json`, `evidence/eda_exports/schematic_preview.png` |
| T04 工程导出 | 导出原理图 PNG、CSV BOM、Protel2 网表与原理图 ERC/DRC 结果 | `evidence/eda_exports/` |
| T05 互斥与恢复 | 第二并发写入被拒绝；故障后自动恢复快照并重开验证 | `evidence/logs/eda_acceptance_run.json`, `tests/test_lock_and_recovery.py` |
| T06 重复运行 | 再次执行 `setup.ps1` 不重复修改配置、不破坏现有文件 | `evidence/logs/t06_setup_run2.log` |
| T07 GPT 分支 | 本地 Codex MCP 实测接入 + 零成本文件交接包可用 + 付费 API 默认禁用 | `evidence/logs/t07_gpt_branch.json`, `evidence/handoffs/handoff_REV-001.md` |
| T08 赛事合规 | 官方规则核对表、555 练习与实测产物、报名草稿、真实 Git 连续记录 | `evidence/competition_rules_checklist.md`, `evidence/registration_draft.md` |

---

## 现有限制与后续计划
1. 当前应用层互斥锁尚未封装为强制统一的 MCP 代理网关，多客户端直连 stdio 时依赖操作规范避免并发写。
2. 已上线声明式原理图 + PCB 自动综合引擎（[`core/eda_builder.py`](./core/eda_builder.py) + [`scripts/build_case.py`](./scripts/build_case.py)），支持确定性规则拦截、立创真实料号放置、引脚自动引出、原理图转 PCB、圆角板框绘制、机械分区排布，以及 PNG / BOM / Protel2 网表 / Gerber ZIP / CPL 坐标 / 原理图与 PCB DRC 全套导出；自动布线与铜皮优化将在下一阶段深化。
3. **外部实物硬件验证样本**：[`validation/pocket_synesthesia_v27/`](./validation/pocket_synesthesia_v27/) 收录了使用本工具对独立外部项目 *Pocket Synesthesia V2.7*（38 颗器件、88×58 mm 载板）执行的规则审计与首版原理图/PCB 综合实测（严格声明：该外部项目仅作真实工程验证样本，不冒充赛事新立项作品）。
4. 演示视频录制与多厂商模型兼容性对比矩阵将于后续迭代补齐并持续推送。
