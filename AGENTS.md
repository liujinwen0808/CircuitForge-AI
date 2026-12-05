# AGENTS.md — CircuitForge AI 多 AI 协作与写入安全规范

本文件定义 **CircuitForge AI** 独立参赛工程中各 AI 客户端的角色、权限边界、互斥锁规则与验收标准。

## 1. 项目边界（硬性约束）
- **独立立项**：`CircuitForge AI` 是为「嘉立创EDA AI驱动硬件开发工具生态热身赛」新建的独立开源项目，**严禁**覆盖或冒充已有硬件项目 `Pocket Synesthesia`（后者仅可在核心闭环全部通过后作为外部实物验证样本）。
- **成本原则**：默认新增软件与 API 预算为 **0 元**；优先使用已安装的本地客户端（Antigravity、OpenCode、Codex）及免费工具。未经用户明确批准，禁止付费、启用付费 API、修改系统安全设置、上传工程或提交比赛报名。
- **密钥隔离**：严禁读取、打印、记录或提交任何 API Key、Token、Cookie、`auth.json` 或 `.env` 实值。

## 2. 协作角色与权限矩阵

| 角色 | 客户端 | 职责 | 权限 |
| --- | --- | --- | --- |
| 主执行者 | **Google Antigravity** | 环境配置、核心架构开发、确定性规则引擎、受控 EDA 写入与脚本维护 | 读/写代码库；首阶段**唯一指定 EDA 写入者** |
| 复核与测试 | **OpenCode (v2.2.5)** | 独立复核、只读 EDA 校验、测试运行与受控串行验证 | 读代码库与 EDA 只读查询；写入需显式切换单写授权 |
| 设计审查 | **GPT / 本地 Codex (0.173.0-alpha.4.1)** | 硬件架构与电气风险审查、降本/约束评审 | 默认只读审查；支持本地 Codex MCP 只读接入及 `HANDOFF.md` 文件交接 |

## 3. 写入安全与互斥锁规则
1. **三方并行只读，单写串行**：首阶段仅允许单一指定执行者向嘉立创 EDA 写入；任何受控写入须经 `core/lock_manager.py` 的 `ControlledWriteTransaction` 获取工程级互斥锁。
2. **锁字段与生命周期**：锁文件记录 `task_id`、`owner`、`project_id`、`acquired_at`、`expires_at`、`pid`；采用 `O_CREAT | O_EXCL` 原子获取、显式释放、TTL 过期自动恢复与异常回滚。
3. **写前快照与写后校验**：写入前自动保存工程快照并计算 SHA-256 基准哈希；写入后重新打开/读取校验；失败时自动恢复快照并释放锁。
4. **诚实边界声明**：外部 AI 客户端若直接通过 stdio 连接 `lceda-pro --mcp stdio`，**可绕过**本仓库的应用层自建锁。在统一 MCP 网关真正接管所有客户端通道之前，**严禁**多客户端并发写入同一 EDA 工程，且不得宣称自建锁已覆盖所有通道。
5. **`.eprj3` 工程编辑禁令**：严禁直接并发修改正在由嘉立创 EDA 双向同步的 `.eprj3` 工程目录；优先使用官方 `lceda-pro` CLI / 扩展 API，不使用猜测的内部文件结构。
6. **网络服务安全**：如需启动 `--mcp http`，仅允许绑定本机回环地址 `127.0.0.1` 并强制开启 `--token` 鉴权，严禁暴露公网。

## 4. 嘉立创 EDA CLI 执行规范（源自本地 `E:/lceda-pro/docs/cli-for-ai.md`）
- 始终从当前已安装版本的 `--help` 与 `doc api` 发现命令与 API 签名，不凭记忆假设参数。
- 每次调用后必须校验顶层 `ok` 字段；`invoke` 的 `ok: true` 仅代表 JS 已执行，业务成功需在脚本内断言。
- 在 Windows PowerShell 中调用 `lceda-pro.exe` 必须通过管道（`| Out-String`）或 `Start-Process -Wait -RedirectStandardOutput` / Python `subprocess.run` 捕获输出，不可直接 `$x = & lceda-pro ...`。
- 禁止关闭用户未保存的 GUI 窗口；仅关闭由 CLI 创建的独立测试会话。

## 5. 验收与诚实报告原则
- 所有验收项（T01–T08）必须基于真实命令、真实工程与真实产物，记录时间、工具名、工程/会话 ID、返回值与证据路径。
- 未能执行或受环境限制的功能如实标记 `BLOCKED` / `FAIL` / `SKIPPED`，严禁用模拟结果代替真实执行。
