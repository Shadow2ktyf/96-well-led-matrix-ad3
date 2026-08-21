# 96-Well LED Matrix migration package

Created: 2026-08-21

This package preserves the complete working directories behind the two pinned Codex tasks. The source directories were copied; they were not moved or edited.

## Contents

- `01-original-task/`: complete copy of the task directory for `96孔板 LED 矩阵｜AD3 + MUX506 调试`.
- `02-continuation-task/`: complete copy of the task directory for `96孔板 LED 矩阵｜AD3 + MUX506 调试-2`.
- `CURRENT_STATE.md`: latest verified hardware/software state and the safe continuation point.
- `SHA256SUMS.txt`: per-file checksums for integrity verification.

The copies include source code, tests, handoff notes, Python bytecode caches, the earlier ZIP, Altium source files, Gerbers, NC drill output, BOM, and reports. No suspicious credential or private-key filenames were detected during packaging.

## Portability adjustments

Only the migration copies contain these two portability fixes:

1. `02-continuation-task/ad3_led_bringup_gate.py` now finds the controller under `01-original-task` by relative path instead of using the old `C:\Users\Shadow2k\...` path.
2. `01-original-task/outputs/96-Well-Plate-LED-Matrix/run_led_matrix_test.cmd` no longer refers to a machine-specific Codex Python runtime. It uses the Windows `py -3` launcher or `python` from `PATH`.

The original task directories remain unchanged.

## Restore on another Windows computer

1. Extract the whole package to one directory. Do not separate `01-original-task` and `02-continuation-task`.
2. Install Python 3 and Digilent WaveForms with its SDK (`dwf.dll`).
3. With the PCB and AD3 outputs disconnected, run the software-only tests:

   ```powershell
   cd .\01-original-task\outputs\96-Well-Plate-LED-Matrix
   py -3 -m unittest -v
   cd ..\..\..\02-continuation-task
   py -3 -m unittest -v
   ```

4. Add or open `02-continuation-task` as the active Codex project directory.
5. In the new Codex task, ask it to read this file, `CURRENT_STATE.md`, and `01-original-task/outputs/96-Well-Plate-LED-Matrix/SESSION_HANDOFF_2026-08-17.md` before doing anything with hardware.
6. Do not run a powered test merely to verify the migration. Hardware actions must resume from the safety gate recorded in `CURRENT_STATE.md`.

## Codex task records

The sidebar tasks are app records and are not stored inside these folders. Copying this package preserves the work products but does not recreate or pin the tasks in another Codex installation.

- `96孔板 LED 矩阵｜AD3 + MUX506 调试`: task ID `01a001eb-7ab7-77f2-9d53-a0fa99728773`
- `96孔板 LED 矩阵｜AD3 + MUX506 调试-2`: task ID `01a01207-ee7a-77f0-ac0a-3de04e8ac169`

Keep access to the same Codex account if you want the existing task history as well. For a self-contained transfer, the handoff documents in this package are the authoritative continuity record.

## Integrity check

From the extracted package root:

```powershell
Get-Content .\SHA256SUMS.txt | ForEach-Object {
    $hash, $relative = $_ -split '  ', 2
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $relative).Hash -ne $hash) {
        Write-Error "Checksum mismatch: $relative"
    }
}
```
