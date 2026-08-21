# 96孔板 LED Matrix / Analog Discovery 3 调试交接

更新时间：2026-08-17（America/Chicago）

## 1. 当前目标

这是一块自制的 12 行 × 8 列、共 96 颗 UV LED 的矩阵板。最终目标是使用 Analog Discovery 3（AD3）选择一个 row 和一个 column，每次只点亮一颗 LED，并依次扫描全部 96 颗。

当前阶段**还没有进入 LED 点亮测试**。首要问题是：PCB 只连接 AD3 的 +5 V 和 GND 时，AD3 的 V+ 就无法保持 5 V，实际稳定在约 3.45 V。必须先找出这条异常负载/导通路径。

## 2. 原理图与引脚定义

### Row 侧

- U1：TI `MUX506IPWR`，16:1 analog multiplexer。
- AD3 DIO0–DIO3 → U1 A0–A3。
- U1 S1–S12 → row driver 的 12 路控制输入。
- U1 D（pin 28）← AD3 W1，原计划作为 row step 信号。
- U1 VDD = pin 1，VSS = pin 27，GND = pin 12，EN = pin 18。
- U2/U3：`TBD62783AFWG` high-side source driver。
- U2/U3 pin 9 = VCC（+5 V），pin 10 = GND。

### Column 侧

- U4：TI `MUX506IPWR`。
- AD3 DIO4–DIO6 → U4 A0–A2；A3接GND。
- U4 S1–S8 → column driver 的 8 路控制输入。
- U4 D（pin 28）← AD3 W2，原计划作为 column pulse 信号。
- U4 VDD = pin 1，VSS = pin 27，GND = pin 12，EN = pin 18。
- U5/U6：TI `TPL7407LPWR` low-side sink driver。
- U5/U6 pin 9 = COM，pin 8 = GND。

### LED与供电网络

- LED：Broadcom `AUV4-PSD0-0MP0H` UV LED，典型 Vf 约 3.6 V（具体取决于电流）。
- 每个 column 末端有一个 4.7 Ω电阻。
- 原理图中的所有 `5V` 标签是同一个网络，包括：J2 +5 V、U1/U4 VDD、U1/U4 EN、U2/U3 VCC、U5/U6 COM和各去耦电容。
- J2原理图定义：pin 1 = +5 V，pin 2 = −5 V，pin 3 = GND。实物正反面观察可能导致视觉顺序相反，下一轮必须用导通测量确认物理孔位。
- C9原为 +5 V到GND的10 µF有极性电容；C9现已拆除。
- C10为−5 V到GND的10 µF有极性电容。
- C1、C3、C4、C5、C7、C8为+5 V到GND的100 nF去耦电容。即使对应芯片电源腿抬起，这些电容仍留在+5 V网络上。

## 3. 已知硬件历史

- U5/U6两颗 `TPL7407L` 曾经被发现旋转180°焊反。
- U5/U6后来被拆下、转正并重新焊接，但仍然是原来两颗器件，因此不能排除它们曾因反装上电而损坏。
- `TPL7407L` datasheet 对 full drive 推荐 COM 为 8.5–40 V；原理图把 COM接到5 V。这是设计裕量问题，但不是当前静态+5 V掉压的已证实原因。
- C9已经拆除。拆除前后，V+约3.45 V的现象没有变化，因此C9不是该现象的唯一原因。
- 从未执行成功完整96颗LED扫描；保护检查一直在任何LED pulse之前阻止运行。

## 4. 当前拆焊/连接状态

在最后一次测试结束时，程序已经自动关闭AD3电源输出。

已明确报告抬起/隔离：

- U1 pin 1（VDD）和pin 18（EN）。
- U4 pin 1（VDD）和pin 18（EN）。
- U5 pin 9（COM）。
- U6 pin 9（COM）。
- U2/U3的+5 V供电脚被用户报告为已经断开；根据前文应为各自pin 9（VCC）。但用户有一句话同时提到“正负引脚”，因此下一轮必须在显微镜/万用表下再次确认：究竟只抬了pin 9，还是pin 10（GND）也被抬起。不要靠对话推断。
- C9未安装。

最后一次有载测试的物理连接：

- PCB只连接 AD3 V+和GND。
- PCB的−5 V线物理断开。
- W1/W2物理断开。
- DIO0–DIO6物理断开。
- 无外部电源。

用户已经用万用表确认：

- 断电时PCB +5 V对GND约1 MΩ。
- 被抬起的芯片腿对PCB +5 V不导通。
- 对应的PCB焊盘对+5 V网络导通（符合原理图）。

尚未充分确认：

- 每个仍带+5 V的PCB焊盘是否桥接到了相邻的非电源引脚。
- J2实物母座的三个孔与原理图pin 1/2/3的端到端映射。
- U2/U3和其他IC的实物pin 1方向、封装方向、footprint编号是否全部一致。
- PCB底层是否存在焊锡桥、走线错误或隐藏的+5 V网络连接。

## 5. 软件状态

项目目录：

`C:\Users\Shadow2k\Documents\Codex\2026-08-14\files-mentioned-by-the-user-led\outputs\96-Well-Plate-LED-Matrix`

主要文件：

- `led_matrix_test.py`
- `run_led_matrix_test.cmd`
- `test_led_matrix_test.py`

已经修正过一个真实的软件问题：程序禁用了SDK auto-configure后，最初没有调用 `FDwfAnalogIOConfigure` 提交V+/V−配置，因此早期出现的约0.1 V/0.02 V等读数不能作为当前硬件结论。现在已显式调用 `FDwfAnalogIOConfigure`，并与本机Digilent官方 `AnalogIO_AnalogDiscovery3_Power.py` 示例核对。

当前程序功能包括：

- `--supply-test`：空载±5 V测试。
- `--dio-low-supply-test`：W1/W2关闭、DIO全低的供电测试。
- `--hold-supply-test SECONDS`：持续1–15秒，逐次同时打印设定值和实际读回。
- `--positive-ramp-test`：V−软件关闭，V+从0.5 V以0.5 V步进；首次明显掉压即停止。
- `--single ROW COL`和`--run`：LED功能，但当前禁止使用。

启动脚本曾有Python失败但向PowerShell返回退出码0的问题，现已修复。

当前共有8项单元测试通过。

## 6. 修复软件后的有效测试记录

### 6.1 AD3完全空载对照（PCB三根电源线全部断开）

运行6秒连续测试：

- V+：4.997–5.006 V。
- V−：−5.002至−4.997 V。
- 设定值始终为+5.000/−5.000 V。
- USB约4.972 V / 0.655 A。
- 结果PASS。

结论：当前SDK代码能够正确申请、提交并读取AD3的±5 V；AD3在空载时能稳定输出。

### 6.2 PCB连接时的重复现象

在多种芯片电源脚隔离组合下，V+都稳定在约3.44–3.46 V，V−在约−4.88 V，USB约0.773–0.774 A。例如：

- U5/U6 COM抬起、U2/U3 VCC连接：V+约3.453 V。
- U2/U3 VCC抬起、U5/U6 COM连接的早期组合：V+约3.449 V。
- 再抬起U1 pin 1和pin 18：V+约3.444 V。
- 再抬起U4 pin 1和pin 18：V+约3.452 V。
- 报告U2/U3供电脚也断开后：V+仍约3.45 V。

这些组合结果没有随单独隔离某一对IC而明显变化。不能简单据此断言所有IC都正常；也可能存在多个故障、错误的物理pin识别、焊盘桥接或通过非电源引脚的反向供电。

### 6.3 只连接PCB +5 V和GND，PCB −5 V断开

6秒测试：

- V+约3.448–3.457 V。
- AD3的V−线物理没有接PCB，但V−读回约−4.88 V；这是AD3两路共享功率条件下的伴随变化，不代表PCB仍接着−5 V。
- USB仍约0.773–0.774 A。

结论：异常负载不需要PCB的−5 V连接即可出现，必须集中检查+5 V/GND和由+5 V经其他网络形成的路径。

### 6.4 外部万用表交叉验证

在PCB只连接+5 V和GND、程序保持输出15秒时：

- SDK实际读回约3.445–3.457 V。
- 用户用万用表直接测PCB +5 V焊盘对GND，也测得约3.45–3.46 V。

结论：3.45 V是PCB上真实存在的电压，不是代码显示错误。

### 6.5 V+单路阶梯测试

V−在软件中关闭且物理上不接PCB；V+每0.5秒增加0.5 V：

| V+设定 | V+实际 | USB电流 |
|---:|---:|---:|
| 0.5 V | 0.500 V | 0.649 A |
| 1.0 V | 1.001 V | 0.650 A |
| 1.5 V | 1.502 V | 0.651 A |
| 2.0 V | 2.001 V | 0.659 A |
| 2.5 V | 2.500 V | 0.676 A |
| 3.0 V | 3.002 V | 0.703 A |
| 3.5 V | 3.502 V | 0.741 A |
| 4.0 V | 3.448 V | 0.773 A |

程序在4.0 V步骤检测到超过0.25 V的掉压后立即停止并断电。

这说明负载随电压升高显著增加；断电时1 MΩ的低电压电阻测量并不能描述上电后的行为。但是，仅凭这条曲线不能判定是哪类器件导通。

## 7. 当前可以确认的结论

1. 空载AD3能够连续稳定输出约±5 V。
2. 程序持续把setpoint保持在+5.000/−5.000 V；3.45 V是AD3和外部万用表共同确认的实际电压。
3. PCB只连接+5 V和GND时，异常仍出现；PCB不需要接−5 V、W1/W2或DIO即可触发。
4. 负载具有明显的电压依赖性；在0.5–3.5 V范围内实际电压能跟随设定，但USB输入电流从约2.0 V开始增加，申请4.0 V时V+掉到约3.45 V。
5. 断电测得+5 V对GND约1 MΩ，所以不是一个在万用表低测试电压下表现为硬短路的普通电阻故障。
6. 还不能确认故障器件或准确电流路径。

## 8. 明确撤回的推断

上一轮助手曾根据约3.45 V的数值，推测异常路径可能经过UV LED，并建议观察LED/白纸荧光。该推断没有足够证据，且不符合当前“先建立可靠电源、再讨论LED”的调试优先级。

**这个建议已经撤回。下一轮不得把LED正在导通、某颗LED已点亮、或者3.45 V必然是LED Vf当作事实。不要做LED发光测试。**

## 9. 下一轮建议的安全起点

在重新上电前，先完成物理与网络核查：

1. 保持所有电源关闭；不要运行`--run`、`--single`或新的5 V长时间保持测试。
2. 记录并拍摄PCB正反面、J2母座方向、每颗IC的pin 1标记，以及所有抬起引脚的近距离照片。
3. 以PCB实物而非原理图图形位置为准，用万用表建立J2母座三个孔到已知+5 V、−5 V、GND焊盘的端到端映射。
4. 再次确认U2/U3究竟抬起了哪些脚，特别是pin 9和pin 10，不要假设。
5. 对每个仍连接+5 V的PCB焊盘检查相邻引脚，而不仅是检查抬起的芯片腿：
   - U1/U4 pin 18焊盘邻近pin 17和pin 19。
   - U2/U3 pin 9焊盘邻近pin 8。
   - U5/U6 pin 9焊盘邻近pin 10，并检查封装底部是否存在跨pin 8的焊锡/污染。
6. 如果有PCB设计文件、Gerber、BOM或更高分辨率布局图，先核对+5 V铜皮和footprint pin numbering，再决定拆除电容或芯片。
7. 只有在物理映射和潜在桥接排查完成后，才考虑再次执行带早停保护的低电压阶梯测试。

## 10. 安全限制

- 当前禁止LED sweep。
- 不要绕过0.5 V供电guard。
- 不要直接让AD3长时间保持有载5 V；AD3在USB供电条件下报告的user-supply limit为0.600 W。
- 不要直视UV LED；但当前也不应通过观察LED来定位问题。
- 每次焊接或电阻/导通测量前，断开AD3 USB、PCB所有电源线和任何外部电源。
- 不要把AD3 AUX供电当作当前问题的解决方案；提高可用功率可能只会向未知故障路径输入更多能量。

## 11. 官方datasheet链接

- TI MUX506：<https://www.ti.com/lit/ds/symlink/mux506.pdf>
- TI TPL7407L：<https://www.ti.com/lit/ds/symlink/tpl7407l.pdf>
- Toshiba TBD62783AFWG：<https://toshiba.semicon-storage.com/info/docget.jsp?did=30523&prodName=TBD62783AFWG>
- Broadcom AUV4 UV LED：<https://docs.broadcom.com/doc/AUV4-PxD0-0xx0H-DS>

## 12. 下一轮第一句话建议

“请先阅读 `SESSION_HANDOFF_2026-08-17.md`。不要上电，也不要做LED测试。请从PCB实物pin 1方向、J2三孔映射、U2/U3实际抬脚状态，以及所有+5 V焊盘对相邻引脚的检查开始。”
