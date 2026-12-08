# CircuitForge AI

> **#嘉立创EDA AI生态热身赛**

**CircuitForge AI** 是一款基于 **嘉立创 EDA 专业版官方 CLI (`lceda-pro`) 与 MCP (`--mcp stdio`)** 的约束驱动型多 AI 硬件设计与受控改版工作流，致力于解决 AI 辅助画板中的“电气约束违规、多客户端并发写坏工程、改版难以回滚”三大核心痛点。

> **独立立项声明**：本仓库为「嘉立创EDA AI驱动硬件开发工具生态热身赛」期间全新独立立项作品（2026-12-05 启动），不覆盖或冒充任何既有硬件项目。

---

## 核心能力与架构

```text
CircuitForge-AI/
├── core/
│   ├── rules_engine.py       # 确定性硬件检查引擎（GPIO / I²C / SPI / 电源隔离与热耗散 / BOM / 机械 Z 轴）
│   ├── lock_manager.py       # 统一任务队列、原子工程级互斥锁、SHA-256 基准快照与失败自动回滚
│   ├── eda_builder.py        # 声明式原理图 + PCB 综合引擎（立创真实料号、分批放置、分类布线、铺铜、DRC 与制造导出）
│   ├── eco_engine.py         # 约束锁定 ECO 降本改版与不安全改版自动回滚引擎
│   └── mech_3d_checker.py    # 1:1 3D 包络干涉审计器 + CATIA .obj 导出 + 离线 HTML5 3D 预览器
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

## 3 个可运行测试案例与实测结果（嘉立创免费打板 ≤100×100 mm 两层板）

| 案例目录 | 实用场景与硬件方案 | 实测板框 / 器件 / 成本 | EDA 实测布线与 DRC 证据 |
| --- | --- | --- | --- |
| `examples/01_basic_555_breather` | **Type-C 锂电充电 555 呼吸夜灯板**（TP4056 255mA + 侧边电源拨动开关 + NE555 + S8050 + 蓝色呼吸灯） | `50×35 mm` / 22 颗立创真实器件 / BOM `¥2.56` | 20 mil 电源线 + 底层全铺 GND 铜皮，**`PCB DRC = 0`**（[`schematic.png`](./examples/01_basic_555_breather/eda_output/schematic.png) / [`pcb_preview.png`](./examples/01_basic_555_breather/eda_output/pcb_preview.png) / [`gerber.zip`](./examples/01_basic_555_breather/eda_output/gerber.zip)） |
| `examples/02_esp32_sensor_board` | **ESP32-S3 多传感器采集板基线版 (`r1`)**（BME280 / SHT40 / OLED + Wi-Fi TX 550mA 峰值） | BOM `¥39.01`（≤ ¥55.00），3V3 峰值 `697.2mA / 1500mA` | 规则门禁 `PASS`（0 errors），作为 Case 03 ECO 降本改版基线 |
| `examples/03_cost_down_revision` | **ESP32-C3 桌面温湿度气压监测仪 (`r2` 降本实用成品)**（ESP32-C3-MINI-1 原生 USB 省去 CH340 + AP63203 2A Buck + AHT20 `0x38` + BMP280 `0x76` + OLED `0x3C`） | `55×38 mm` / 29 颗立创真实器件 / BOM `¥19.67`（对比 `r1` **直降 `-49.6%`**） | 20/16 mil 电源总线 + USB 差分对 + 9.0 mm 顶部天线净空 + 底层 GND 铺铜，**`PCB DRC = 0`**（[`schematic.png`](./examples/03_cost_down_revision/eda_output/schematic.png) / [`pcb_preview.png`](./examples/03_cost_down_revision/eda_output/pcb_preview.png) / [`eco_report.md`](./examples/03_cost_down_revision/eco_report.md)） |

### 约束锁定 ECO 降本与自动回滚实测
运行 `python scripts\run_eco_demo.py` 可一键复现：
- **合法降本 (`r1 → r2`)**：`COMMITTED`，BOM 由 `¥39.01` 降至 `¥19.67`（**`-¥19.34 / -49.6%`**），保留高效率 Buck 与 `≥0402` 可制造封装；
- **不安全降本 (`r2 → r3-unsafe-ldo-0201`)**：尝试退化为过热 LDO 并塞入 `0201` 器件，被确定性门禁拦截（`['PWR-001', 'BOM-003']`）并 **`BLOCKED_AND_ROLLED_BACK`**，回滚前后 `SHA-256` 校验 100% 一致。

同时，`tests/test_rules_engine.py`、`tests/test_eco_engine.py`、`tests/test_lock_and_recovery.py`、`tests/test_model_adapter.py` 共 **10 项单元测试全部通过 (`10/10 OK`)**。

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
2. 已上线声明式原理图 + PCB 自动综合引擎（[`core/eda_builder.py`](./core/eda_builder.py) + [`scripts/build_case.py`](./scripts/build_case.py)），支持确定性规则拦截、立创真实料号并行拉取、分批防超时放置、边缘自适应引脚引出、原理图转 PCB、圆角板框绘制、机械分区排布、分类线宽/差分对自动布线、天线净空底层铺铜，以及 PNG / BOM / Protel2 网表 / Gerber ZIP / CPL 坐标 / 原理图与 PCB DRC 全套导出（Case 01 与 Case 03 均已实测达到 **`PCB DRC = 0`**）。
3. **外部实物硬件验证样本（与冲奖案例严格物理隔离）**：[`validation/pocket_synesthesia_v29/`](./validation/pocket_synesthesia_v29/) 与 [`validation/pocket_synesthesia_v27/`](./validation/pocket_synesthesia_v27/) 收录了使用本工具对独立外部项目 *Pocket Synesthesia*（含 V2.9 `70×99.5 mm` 免费打板实测版，34 颗器件、19 实体 3D 零干涉、406 走线 + 15.5 mm 顶部天线/ToF 净空铺铜、`PCB DRC = 0`）执行的工程验证记录（严格声明：该外部项目仅作工具实战验证样本，不冒充赛事新立项作品）。
4. 演示视频录制与多厂商模型兼容性对比矩阵将于后续迭代补齐并持续推送。
