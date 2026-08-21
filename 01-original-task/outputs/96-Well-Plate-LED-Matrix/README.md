# 96 孔板 LED 矩阵 - AD3 / MUX506 测试程序

本程序依据提供的两张原理图控制 12 行 × 8 列 LED 矩阵。

## 已确认的硬件映射

| 功能 | MUX506 | AD3 连接 |
|---|---|---|
| 行地址 A0-A3 | U1 | DIO0-DIO3 |
| 列地址 A0-A2 | U4 | DIO4-DIO6 |
| 列地址 A3 | U4 | 固定接 GND |
| 行公共端 D | U1 | W1，向 TBD62783A 行驱动输入发送逻辑电平 |
| 列公共端 D | U4 | W2，向 TPL7407L 列驱动输入发送逻辑电平 |
| 两个 MUX 的 VDD/VSS | U1、U4 | AD3 V+ = +5 V，V- = -5 V |
| 两个 MUX 的 EN | U1、U4 | 固定接 +5 V |

U1 的 S1-S12 对应行 1-12；S16 未连接，因此程序用行地址 15
（MUX506 的 S16）作为 blank 状态。U4 的 S1-S8 对应列 1-8。

## 程序的安全工作顺序

1. W1、W2 先设置为 0 V。
2. MUX506 尚未供电时，DIO0-DIO6 全部保持 0，避免通过地址输入反向供电。
3. 开启 +5 V/-5 V，为两个 MUX506 供电并确认电压正常。
4. 供电建立后才把行地址切到 U1/S16 未连接通道。
5. 选择目标行列后，W1 先跳到 3.3 V，开启 TBD62783A 高边行驱动；
   W2 仍为 0 V，所以此时 LED 不导通。
6. 等待 row lead time 后，W2 跳到 3.3 V 形成 pulse；只有 W1/W2
   同时为高电平的窗口内，目标 LED 才导通。
7. pulse 结束时 W2 先回到 0 V，随后 W1 回到 0 V，再切回 S16。
8. 关断时先归零 W1/W2、释放 DIO，再关闭 MUX ±5 V。
9. 正常结束、异常或 Ctrl+C 时都会执行关断流程。

TBD62783A 是 active-high 高边 source driver，TPL7407L 是 active-high
低边 sink driver。W1 是保持一定时间的 row step，W2 是发生在 row step
内部的 column pulse。MUX506 和 W1/W2 只控制驱动器输入，不直接提供 LED
负载电流。

> 原理图中的 10 kΩ 电阻是 TBD62783A/TPL7407L 输入的下拉电阻，用于保证
> 未选中的驱动通道关闭。LED 电流限制必须位于驱动器输出/LED 电源路径中，
> 需要结合驱动级完整原理图确认。

## 运行前准备

1. 保存并关闭 WaveForms 桌面程序，避免它独占 AD3。
2. 确认 AD3 的 V+、V-、W1、W2、GND 和 DIO0-DIO6 均按原理图连接。
3. 确认 TBD62783A、TPL7407L、LED 电源和串联限流设计与完整原理图一致。
4. 先运行检测，再运行单灯测试；单灯正确后才运行 96 灯扫描。

## Windows 运行方法

在本文件夹打开 PowerShell 或命令提示符。推荐使用随附启动器，它会自动
查找可用的 Python 3：

### 1. 只检测 AD3，不输出任何电压

```powershell
.\run_led_matrix_test.cmd --detect
```

预期输出包含：

```text
WaveForms SDK detected 1 device(s).
  [0] Analog Discovery 3
```

若仍为 `0 device(s)`，请关闭 WaveForms、重新插拔 AD3 USB，并再次检测。

### 2. 单灯测试：第 1 行、第 1 列

```powershell
.\run_led_matrix_test.cmd --single 1 1
```

若需要在 V+/V- 与 PCB 断开的情况下测试 AD3 电源本体：

```powershell
.\run_led_matrix_test.cmd --supply-test
```

该模式不会启用 W1/W2 或 DIO，并在读取 ±5 V 后立即关闭电源。

若 `--supply-test` 与完整启动结果不一致，可隔离检查电源、Wavegen 和 DIO：

```powershell
.\run_led_matrix_test.cmd --diagnose-startup
```

它依次测试：仅 V+/V-、W1/W2=0 V 加 V+/V-、DIO0-DIO6=0 加 V+/V-；
任何阶段失败都会阻止 LED sweep。

行列编号均从 1 开始：行 1-12，列 1-8。

### 3. 完整扫描 96 个 LED

只有在单灯测试正确后运行：

```powershell
.\run_led_matrix_test.cmd --run
```

程序会要求输入 `RUN96` 后才开始。测试期间按 Ctrl+C 可提前停止并执行
安全关断。

### 可选参数

```text
--row-lead-time 0.010 W1 上升后、W2 pulse 前的等待时间
--pulse-width 0.150   W2 pulse 宽度，即 LED 点亮窗口
--row-hold-time 0.005 W2 下降后、W1 下降前的保持时间
--off-time 0.05      换址 blank 时间，单位秒
--logic-high 3.3     W1/W2 选中时的驱动输入高电平，允许 2.0-3.3 V
--yes                完整扫描时跳过 RUN96 输入确认
```

## 软件验证

运行无需硬件的单元测试：

```powershell
python -m unittest -v
```

程序只能确认 AD3 已执行相应的选址和电压命令，不能光学检测 LED 是否真正
点亮。请人工记录暗灯、串灯、常亮、行列错位或亮度异常。
