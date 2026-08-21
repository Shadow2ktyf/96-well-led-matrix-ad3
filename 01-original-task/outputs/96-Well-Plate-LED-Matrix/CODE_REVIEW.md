# 原始 `led_matrix_test.py` 对照原理图审查

## 已修正的问题

1. 原程序把 AD3 的 V+/V- 当成 LED 驱动路径。原理图表明 V+/V- 只为
   MUX506 的 VDD/VSS 供电；W1/W2 经 MUX506 选通 TBD62783A 和 TPL7407L
   的逻辑输入，LED 电流由后级高边/低边驱动器承担。
2. 原程序错误地把 +5/-5 写入 AnalogIO 的 enable node。正确接口为：
   node 0 控制通道 enable，node 1 设置电压。
3. 原程序试图设置 AD3 的可调 VIO。AD3 DIO 是固定 3.3 V LVCMOS，
   AnalogIO channel 2 不是可调 DIO 电源。
4. 原 `blank()` 写入地址 0，实际选中 U1/S1 和 U4/S1，即第 1 个 LED。
   新程序使用原理图中未连接的 U1/S16（行地址 15）作为 blank。
5. 原程序未正确控制 W1/W2。新程序实现 active-high 先行后列时序：W1
   先上升形成 row step，W2 随后产生 column pulse；W2 先下降，再关闭 W1。
   换址前后两路均归零。
6. 新程序先建立 W1/W2=0 V、保持全部 DIO 为低，再开启 MUX ±5 V；
   供电读回正常后才切换到 S16 blank 地址。
7. 所有关键 SDK 调用均检查返回值；异常和 Ctrl+C 都进入统一安全关断。
8. MUX506 未供电时 DIO0-DIO6 全部保持低电平；±5 V 建立后才允许
   row blank 地址 15 的 A0-A3 高电平，避免通过数字输入反向供电。
9. AD3 还把 V+/V- 暴露为 AnalogOut channel 2/3，因此 Wavegen 配置绝不
   使用 channel `-1`；所有启动、更新和停止调用只针对 W1=0、W2=1。

## 地址映射

- 软件行 0-11 -> DIO0-DIO3 -> U1 地址 0-11 -> S1-S12。
- 软件列 0-7 -> DIO4-DIO6 -> U4 地址 0-7 -> S1-S8。
- U4/A3 固定接地，所以程序不驱动第四个列地址位。
- 用户命令使用更直观的 1-based 编号：行 1-12、列 1-8。

## 仍需由实物确认

- TBD62783A、TPL7407L 的输出级、LED 电源和串联限流元件需要通过完整驱动级
  原理图确认。两张 MUX 截图中的 10 kΩ 电阻只是驱动输入下拉。
- 软件按 row-major 编号 LED 1-96，实际板上物理方向可能需要调整。

## 当前非通电检测结果

本机 WaveForms SDK 3.23.4 可以加载，但上次检测到 0 台设备；当时 WaveForms
桌面程序正在运行。尚未对矩阵执行通电测试。
