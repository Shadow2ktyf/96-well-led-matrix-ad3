# 96-Well UV LED Matrix — AD3 / MUX506

这是 12 × 8、共 96 颗 385 nm UV LED 矩阵项目的可迁移工作仓库。仓库包含
Analog Discovery 3 控制程序、软件测试、硬件调试交接记录、Altium
原理图/PCB 源文件、BOM、Gerber 和 NC Drill 输出。

This repository is the portable continuation workspace for a 12 × 8 UV LED
matrix controlled by a Digilent Analog Discovery 3 and MUX506 devices.

## 当前状态 / Current status

- WaveForms SDK 控制代码和相对路径迁移已经验证。
- 原控制器单元测试：8/8 通过。
- 继续任务单元测试：9/9 通过。
- SDK 枚举已识别 Analog Discovery 3。
- 迁移验证没有启用 V+/V−、W1/W2、DIO 或 LED pulse。
- 最新一次硬件记录是控制线全低 preflight 通过；没有发出 LED pulse。
- R21 实物规格已确认为 4.7 Ω、0402、1/16 W；300–400 mA 设计电流与 AD3 功率匹配分析已记录，但尚未进行首次点灯。

在进行任何硬件操作前，必须先阅读：

1. [`CURRENT_STATE.md`](CURRENT_STATE.md)
2. [`02-continuation-task/SESSION_HANDOFF_2026-08-21.md`](02-continuation-task/SESSION_HANDOFF_2026-08-21.md)
3. [`01-original-task/outputs/96-Well-Plate-LED-Matrix/SESSION_HANDOFF_2026-08-17.md`](01-original-task/outputs/96-Well-Plate-LED-Matrix/SESSION_HANDOFF_2026-08-17.md)
4. [`02-continuation-task/LED_BRINGUP_TEST_PLAN.md`](02-continuation-task/LED_BRINGUP_TEST_PLAN.md)
5. [`AGENTS.md`](AGENTS.md)

## 在另一台电脑继续 / Continue on another computer

```bash
git clone https://github.com/Shadow2ktyf/96-well-led-matrix-ad3.git
cd 96-well-led-matrix-ad3
```

安装 Python 3 和 Digilent WaveForms（含 SDK）。软件测试不需要连接或打开
AD3 输出。

Windows：

```cmd
run_migrated_project.cmd check
run_migrated_project.cmd detect
```

macOS/Linux 或直接使用 Python：

```bash
cd 01-original-task/outputs/96-Well-Plate-LED-Matrix
python3 -m unittest -v
cd ../../../02-continuation-task
python3 -m unittest -v
```

`detect` 只枚举 Digilent 设备，不给任何输出通道上电。

## 安全的硬件入口 / Guarded hardware entry points

```cmd
run_migrated_project.cmd diagnostic --help
run_migrated_project.cmd gate --help
```

不要用原始控制器的 `--single` 或 `--run` 绕过安全门控。单颗 LED pulse
只能通过 `ad3_led_bringup_gate.py` 请求，而且必须在当前实物状态下确认 PCB
返修完成和 UV 防护到位。

## 目录 / Layout

- `01-original-task/` — 原始控制器、测试和历史交接记录。
- `02-continuation-task/` — 当前诊断/门控程序、测试计划和 Altium 工程。
- `CURRENT_STATE.md` — 当前可信硬件/软件状态和精确继续门槛。
- `MIGRATION_README.md` — 迁移包来源与完整性说明。
- `run_migrated_project.cmd` — Windows 本机统一入口。

GitHub 仓库保存的是工作产物和交接上下文，不包含 Codex 侧边栏任务的聊天
记录。恢复任务时，以仓库中的交接文档为准。
