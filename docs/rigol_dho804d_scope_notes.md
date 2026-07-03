# RIGOL DHO804D 示波器接入记录

> Scope: RIGOL DHO804D over USB/VISA  
> Date verified: 2026-06-17  
> Purpose: DHO804D 接入验证、AI 示波器控制和后续项目复用

## 1. 当前结论

这台 DHO804D 可以由 Codex 直接通过 USB/VISA 控制和读取数据。Ultra Sigma 图形界面不是必需项。

已验证能力：

- 发现 VISA 设备资源。
- 读取 `*IDN?`。
- 查询通道、触发、时基、采集和波形读取配置。
- 设置通道档位、时基、触发源、触发电平、RUN/STOP。
- 读取 CH1 屏幕波形 1000 点，并计算 min/max/Vpp/mean/frequency 这类摘要。

实测设备：

```text
Model: RIGOL DHO804D
Serial: YOUR_SCOPE_SERIAL
Firmware: 00.01.05
USB/VISA resource: USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR
```

说明：USB 口号以后可能变化，但 vendor/product/serial 通常不变。脚本默认自动搜索 `0x1AB1 / 0x044D`，不依赖固定 USB 口。

## 2. PC 侧依赖

推荐安装 RIGOL Ultra Sigma，因为它会安装 NI-VISA / IVI 运行时和 USB-TMC 驱动。

本机已观察到：

```text
RIGOL Ultra Sigma 1.6.1
NI-VISA Runtime 5.4.1
IVI Foundation VISA components
```

Windows 设备状态应为：

```text
Class: USBTestAndMeasurementDevice
FriendlyName: USB Test and Measurement Device (IVI)
Status: OK
```

注意：

- 使用示波器后面板 `USB DEVICE` 连接 PC。
- 前面板 USB HOST 主要用于 U 盘等外设，不用于 PC 控制。
- Ultra Sigma 1.6.1 可能卡在 `Load file...`。这不代表 VISA 不可用；可以直接用脚本绕过 Ultra Sigma。

## 3. 项目内脚本

兼容命令行入口：

```text
src/scopebench_mcp/drivers/rigol_dho804d_visa.py
```

它直接调用 Windows `visa64.dll`，不依赖 `pyvisa`。

在当前仓库中可以直接运行：

```powershell
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py idn
```

常用动作：

```powershell
# 列出 VISA 仪器资源
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py list

# 读取设备身份
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py idn

# 读取常用状态
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py status --channel 1

# 应用一个适合 1 kHz / 0.2 V 级别 CH1 信号的基础观测配置
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py setup-basic --channel 1

# 读取当前屏幕波形并打印摘要
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py read-screen --channel 1 --points 1000

# 读取当前屏幕波形并保存 CSV
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py read-screen --channel 1 --points 1000 --csv captures\scope_ch1.csv
```

如果自动发现失败，可手动指定资源：

```powershell
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py --resource USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR idn
```

## 4. 读取策略

不要默认全量读取存储深度。按目的选择读取方式：

1. 连通性检查：读 `*IDN?`。
2. 自动验收：优先读示波器内置测量值，例如 Vpp、频率、占空比、上升时间。
3. 快速看波形：读屏幕波形 `NORMal / BYTE / 1000 点`。
4. 深入定位：STOP 后读 RAW 内存波形，并分块保存到文件。
5. 25M 点这类大数据：只落文件和摘要，不打印到终端或聊天窗口。

屏幕波形 1000 点适合做 smoke test 和快速判断。RAW 内存读取适合定位边沿、瞬态、偶发问题。

## 5. 推荐用法

当前最有价值的使用场景：

- 验证 GPIO / PWM / boot strap / reset 时序。
- 验证音频链路是否有输出和异常噪声。
- 验证触摸、按键、LED、外设电源等信号是否符合预期。
- 对 COM 日志和示波器波形做交叉验证。

默认协作方式：

1. 用户负责探头接线、上电、确认接地安全。
2. Codex 负责设置示波器、读波形、分析结果、决定下一步。
3. 对电源、电机、高压、非隔离节点，先确认地线和量程，不能盲接。

## 6. 已验证样例

2026-06-17 测试 CH1：

初始观察发现触发电平在信号最低点以下，触发状态为 AUTO，波形不稳定。

调整为：

```text
CH1 vertical scale: 50 mV/div
Timebase: 1 ms/div
Trigger: CH1 rising edge
Trigger level: 140 mV
Coupling: DC
Offset: 0
```

调整后读数：

```text
Trigger status: RUN
Window: 9.99 ms
Vmin: about -3.4 mV
Vmax: about 216.8 mV
Vpp: about 220.2 mV
Mean: about 108.7 mV
Estimated frequency: 1 kHz
```

## 7. 故障处理

设备找不到：

- 确认使用后面板 USB DEVICE。
- 重新插拔 USB。
- 检查设备管理器是否为 `USB Test and Measurement Device (IVI)`。
- 重新安装 Ultra Sigma / NI-VISA。

Ultra Sigma 卡住：

- 可直接结束 `Ultra Sigma.exe`。
- 不影响 VISA 脚本直接控制示波器。

VISA DLL 找不到：

- 确认存在 `C:\Windows\System32\visa64.dll`。
- 重新安装 NI-VISA Runtime 或 Ultra Sigma。

波形读到但不稳定：

- 先查触发状态。
- 触发电平放到低电平和高电平之间。
- 未知频率时先放宽时基，再收窄看边沿。
- 未知幅值时可以先 Auto，读回设置后再固化为手动配置。


