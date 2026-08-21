# Local continuation status (2026-08-21)

This migration package has been verified on the current Windows computer.

## Verified local environment

- The 52 files listed in `SHA256SUMS.txt` passed SHA-256 verification before
  local testing.
- WaveForms is installed under `C:\Digilent`.
- The SDK library exists at `C:\Digilent\WaveForms3\dwf.dll` and is also
  available through the Windows DLL search path.
- SDK enumeration detects one `Analog Discovery 3`.
- The original controller tests pass: 8/8.
- The continuation-task tests pass: 9/9.
- No V+/V-, W1/W2, DIO, or LED pulse was enabled during migration verification.

The first local test run refreshed four checked-in `__pycache__/*.pyc` files,
because Python bytecode caches contain source-location and timestamp metadata.
The launcher now sets `PYTHONDONTWRITEBYTECODE=1` to prevent further cache
rewrites. `SHA256SUMS.txt` records the verified repository-upload state; no
source, document, or hardware-design file changed during that refresh.

## Python on this computer

`py`, `python`, and `python3` are not currently available through the normal
command search path. Codex's bundled Python 3.12.13 is available and passed all
tests. `run_migrated_project.cmd` automatically uses it as a fallback.

For use outside Codex, installing a normal 64-bit Python 3 release is still
recommended. Alternatively, set `AD3_PYTHON` to the full path of a Python 3
executable before invoking the launcher.

## Commands

Run from this directory:

```cmd
run_migrated_project.cmd check
run_migrated_project.cmd detect
```

The first command is software-only. The second only enumerates Digilent
devices and does not energize any output.

The guarded continuation tools are exposed as:

```cmd
run_migrated_project.cmd diagnostic --help
run_migrated_project.cmd gate --help
```

Before any powered PCB test, read `CURRENT_STATE.md` and
`02-continuation-task\LED_BRINGUP_TEST_PLAN.md`. Do not request a single LED
pulse until the board-repair and UV-protection conditions in `CURRENT_STATE.md`
have both been physically confirmed.

These two local files are additions made after migration. No original source,
document, or hardware-design file covered by `SHA256SUMS.txt` was edited.
