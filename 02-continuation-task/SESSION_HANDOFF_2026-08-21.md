# 96 孔 UV LED 矩阵调试交接：首次点灯前

更新时间：2026-08-21（America/Chicago）

## 本轮完成情况

- 软件检查通过：原控制器 8/8、继续任务 9/9，共 17 项测试通过。
- WaveForms SDK 枚举到 1 台 Analog Discovery 3。
- 当天重复执行的 T4 控制线全低 preflight 已通过：0.600 W 功率限制下，V+=5.002 V、V-=-5.003 V；程序随后安全关闭所有输出。
- 本轮没有运行 T5A/T5B，也没有发出任何 LED pulse。

## R21 实物规格与设计意图

用户提供的物料截图确认 R21 为 `CRGCQ0402J4R7`：

- 4.7 Ω，±5%
- 0402（1005 Metric）
- 1/16 W，即约 0.063 W

如果暂时忽略行、列驱动器压降，并使用 LED 在 350 mA 时的典型正向压降 3.6 V，则：

`I = (5.0 - 3.6) / 4.7 = 0.298 A`

因此 4.7 Ω 的设计意图确实是约 300 mA 的脉冲电流；LED 的 Vf 较低时，理想化计算可能接近 400 mA。实际电流必须使用完整回路计算：

`I = (5.0 - Vf_LED(I) - Vdrop_row(I) - Vdrop_column(I)) / 4.7`

TBD62783A 和 TPL7407L 的导通压降会降低实际电流。尤其 TPL7407L 的 COM 当前接 5 V，低于数据表保证 full drive 的 8.5 V 下限，因此不能仅凭 4.7 Ω 准确预测电流。

## R21 功率核对

R21 的瞬时耗散为 `P = I²R`：

| 电流 | R21 瞬时功率 |
|---:|---:|
| 300 mA | 0.423 W |
| 350 mA | 0.576 W |
| 400 mA | 0.752 W |

这些瞬时值都高于 0.063 W 连续额定值，必须依靠短脉冲和低占空比，并核对该具体电阻的脉冲过载能力。96 地址连续轮询且每次只选一颗时，每个 column 电阻会服务 12 个 row，其理想占空比是 1/8，而不是 1/96。在不计 off time 的情况下，对应平均功率约为：

- 300 mA：0.053 W
- 350 mA：0.072 W
- 400 mA：0.094 W

因此 300 mA 已接近 0402 电阻的连续平均功率上限；350–400 mA 会超过它，实际设计还需要温度降额和脉冲规格审查。

## AD3 功率匹配

单颗 LED 导通时，+5 V 供电端的瞬时功率需求约为：

- 300 mA：1.5 W
- 350 mA：1.75 W
- 400 mA：2.0 W

当前 gate 使用 0.600 W power limit，理论上在 5 V 端最多对应约 120 mA 的总负载预算，且还要扣除 PCB 静态负载和转换损耗。这个设置不能验证 300–400 mA 设计电流。AD3 power limit 是总功率保护，不是 LED 恒流源。

此前建议的 100 Ω 只是首次点灯时的临时保护方案，用于低电流确认 LED 极性、寻址和驱动链路；它不是最终设计修改，也不能验证 300–400 mA 性能。用户当前没有 100 Ω 电阻，并希望保留原 4.7 Ω 设计。

## 精确继续位置

不要在无电流波形测量、无可控限流的情况下直接用 4.7 Ω 发 LED pulse。下次按以下顺序继续：

1. 当前对话中重新确认 U1–U6 已完成返修，所有电源脚均按设计焊回。
2. 确认 385 nm 阵列已遮盖或只用 UV 卡/隔离相机观察，并使用合适护目镜。
3. 完成 T5A row-only 和 T5B column-only，确认单边节点行为符合测试计划。
4. Scope CH1 差分跨接 R21，使用 `I_LED = |V_R21| / 4.7 Ω`；CH2 监测 PCB +5 V。
5. 在以下方案中选择一种后再决定 T6 参数：
   - 临时串联限流电阻；或
   - 使用具有可调电流限制的 5 V 电源，从低电流逐级增加。
6. 不要把提高 AD3 power limit 当作电流控制。T6 仍只能通过 `ad3_led_bringup_gate.py` 请求一次受限脉冲。

官方参考：

- Broadcom AUV4 UV LED：<https://docs.broadcom.com/doc/AUV4-PxD0-0xx0H-DS>
- Toshiba TBD62783AFWG：<https://toshiba.semicon-storage.com/info/docget.jsp?did=30523&prodName=TBD62783AFWG>
- TI TPL7407L：<https://www.ti.com/lit/ds/symlink/tpl7407l.pdf>
- Digilent Analog Discovery 3：<https://files.digilent.com/datasheets/Analog-Discovery-3-Datasheet.pdf>
