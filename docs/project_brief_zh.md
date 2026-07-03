# scopebench-mcp 项目总纲

## 1. 项目目标

`scopebench-mcp` 的目标是做一个让 AI agent 可以稳定使用示波器的框架。

它不是一个完整的 AI 实验室平台，也不是绑定某个硬件项目的调试脚本。它只聚焦一件事：

```text
让 AI 通过 MCP + skill 连接示波器、控制示波器、读取波形和测量数据，并把结果以结构化证据返回。
```

第一阶段只做 RIGOL，第一台真实设备是 DHO804D，范围收敛在 DHO800 系列。

## 2. 为什么一定要 MCP + Skill

MCP 和 skill 分工不同，都有价值。

MCP 是执行层：

- 连接示波器
- 发送 SCPI 命令
- 读取状态
- 设置通道、时基、触发
- 获取波形
- 保存 CSV / JSON / 屏幕截图或波形预览图
- 把结果用结构化数据返回给 AI

Skill 是使用策略层：

- 告诉 AI 什么时候读屏幕波形，什么时候读内存波形
- 告诉 AI 不要一次把 25M 点直接塞进聊天窗口
- 告诉 AI 先读状态，再改设置
- 告诉 AI 如何选择保守量程和触发
- 告诉 AI 哪些物理安全问题必须交给用户确认

理想调用链：

```text
AI agent
  -> scopebench-mcp skill：知道如何正确使用示波器
  -> scopebench-mcp MCP server：真正控制示波器
  -> RIGOL oscilloscope：USB 或 LAN
```

## 3. 当前已有基础

这些内容已经从 DHO804D 的真实接入验证过程沉淀过来：

- 已验证 RIGOL DHO804D 可以通过 USB/VISA 被脚本控制。
- 已验证可以读取 `*IDN?`。
- 已验证可以读取触发、时基、通道、采样配置。
- 已验证可以设置 CH1、时基、触发电平、RUN/STOP。
- 已验证可以读取 CH1 屏幕波形 1000 点。
- 已经有一个无 pyvisa 依赖的 Windows `visa64.dll` helper。
- 已记录 Ultra Sigma / NI-VISA 安装和 GUI 卡住的问题。
- 已明确 USB 与 LAN 都应该作为 transport，而不是不同项目。

已迁入文件：

- `src/scopebench_mcp/drivers/rigol_dho804d_visa.py`
- `docs/rigol_dho804d_scope_notes.md`
- `docs/ultra_sigma_ni_visa_notes.md`
- `docs/usb_lan_strategy.md`
- `skill/scopebench-mcp/SKILL.md`

## 4. 第一版范围

第一版要小而真。

必做：

- RIGOL DHO800 系列优先，DHO804D 作为验证设备。
- USB VISA / USBTMC transport。
- LAN TCP SCPI transport，手动指定 IP 和端口即可。
- MCP server。
- Codex/AI skill。
- 基础 CLI 或调试入口。
- 屏幕波形读取。
- 基础测量摘要。
- CSV / JSON / 屏幕图像证据保存。
- README、安装说明、示例 capture report。

暂不做：

- 完整 GUI。
- 多品牌大一统。
- 电源、万用表、逻辑分析仪。
- 自动电路诊断平台。
- 自动解决物理接线和安全问题。
- 复杂自动发现，尤其是依赖厂商 GUI 或网络发现组件的自动发现。

## 5. MCP Tool 初步目标

第一版 MCP tools 可以围绕这些能力设计：

- `scope_list`
- `scope_identify`
- `scope_status`
- `scope_configure_channel`
- `scope_configure_timebase`
- `scope_configure_trigger`
- `scope_autoscale`
- `scope_acquire_screen`
- `scope_acquire_memory`
- `scope_measure`
- `scope_save_waveform`

原则：大数据写文件，小结果回 JSON。

错误返回要对 AI 友好，例如：

- 没有发现示波器
- VISA runtime 不存在
- USB 设备未打开或未上电
- LAN 无法连接
- 波形读取超时
- 采样点数过大，建议改用文件输出

## 6. USB 与 LAN 的决策

USB 和 LAN 都要支持，但都只是 transport。

USB 的价值：

- 本地直连简单。
- 当前已验证。
- 适合开发早期快速测试。

USB 的问题：

- 依赖 VISA runtime / USBTMC driver。
- Windows 上可能遇到 Ultra Sigma / NI-VISA 兼容性问题。

LAN 的价值：

- 更少依赖厂商驱动。
- 更适合开源用户。
- 更适合跨平台和远程 MCP server。

LAN 的问题：

- 用户要先配好网络。
- v0 不负责复杂自动发现。

设计结论：

```text
ScopeDriver 不关心 USB/LAN。
Transport 只提供 write/query/read_binary_block。
```

## 7. 安全边界

这个项目必须清楚表达安全边界。

AI 可以：

- 设置示波器参数
- 读取波形
- 分析数据
- 建议下一步测量
- 保存证据

AI 不应该假装可以：

- 确认探头接地安全
- 判断高压节点是否能接
- 自动处理非隔离电源
- 替用户承担物理接线和上电风险

默认原则：

```text
用户负责接线、上电、接地和安全确认；AI 负责仪器控制、数据读取和分析。
```

## 8. 项目定位和名字

仓库名：

```text
scopebench-mcp
```

原因：

- 简短。
- 直接表达 oscilloscope + MCP。
- 不绑定 RIGOL。
- 适合作为开源基础设施。

## 9. 下一步最小执行路线

第一步：整理现有 helper。

- 把 `rigol_dho804d_visa.py` 拆成 transport、driver、CLI 三层。
- 保持当前 USB 功能不倒退。

第二步：实现 LAN transport。

- 手动 host/port。
- 和 USB 返回同样结构。

第三步：实现 MCP server。

- 先支持 identify/status/acquire_screen。
- 工具返回 JSON 和文件路径。

第四步：完善 skill。

- 写成真正可安装/可复用的 Codex skill。
- 加入安全和采集策略。

第五步：做第一个 demo。

- RIGOL DHO804D。
- 读取 CH1 波形。
- 输出包含数据、metadata 和图片的 capture report。
- README 加截图/示例输出。

## 10. 当前状态一句话

`scopebench-mcp` 现在是一个项目种子：已有真实 DHO804D USB/VISA 验证脚本、现场记录和 MCP/skill 规划，但 MCP server 本体还没有实现。


