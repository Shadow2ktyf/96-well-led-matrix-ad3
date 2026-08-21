# Continuation instructions for coding agents

This repository controls real 385 nm UV LED hardware. Treat migration,
installation, and software verification as software-only tasks.

Before proposing or running any command that can energize the AD3 or PCB, read
all of the following files completely:

1. `CURRENT_STATE.md`
2. `01-original-task/outputs/96-Well-Plate-LED-Matrix/SESSION_HANDOFF_2026-08-17.md`
3. `02-continuation-task/LED_BRINGUP_TEST_PLAN.md`
4. `02-continuation-task/ad3_led_bringup_gate.py`

Rules:

- Do not infer hardware authorization from a successful clone, dependency
  install, unit test, SDK load, or device enumeration.
- Do not run the original controller's `--single`, `--run`, supply-test, or
  startup-diagnostic modes as part of setup or migration verification.
- Software-only unit tests and `led_matrix_test.py --detect` are allowed when
  requested; `--detect` only enumerates devices.
- Before any powered PCB test, obtain current confirmation of the physical
  wiring and the relevant stage-specific conditions in
  `LED_BRINGUP_TEST_PLAN.md`.
- Before any LED pulse, confirm in the current conversation that U1–U6 are in
  their intended repaired state and that the UV array is covered or observed
  indirectly with appropriate eye protection.
- Use `02-continuation-task/ad3_led_bringup_gate.py` for a single LED pulse;
  do not bypass its confirmation flags or pulse-width bounds.
- Preserve the Altium source files and manufacturing outputs. Do not treat old
  Gerbers as newly released manufacturing files without a fresh design review.

Software-only verification:

```text
run_migrated_project.cmd check
run_migrated_project.cmd detect
```

The most recent facts in `CURRENT_STATE.md` override older handoff conclusions
when the two documents differ.
