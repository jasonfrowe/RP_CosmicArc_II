# Handoff: 2026-12-23

## State
- `main` is the released 1.0 (`V1.0`, 2026-11-23, plus a few fixes). Branch `v2.0` brings the port up to the 7800's 2.0:
  `docs/PORT_2.0.md` is the plan.
- **Section 0 is done** (SDK 0.46, overlays, save format) and waits for the user's test. **No rule of the game has
  changed yet.** Next is A and B.
- Room: 31,361 bytes free above a 1 KB stack (it was 295 for both). Resident 17.5K, slot 14.8K, set by deep space. XRAM is
  untouched: under 24K of 64K used.
- Tests: `tests/run.py`, 9, all passing in the emulator. Nothing here has run on real hardware yet.

## To check on hardware
- Saving. Each save now makes a file, stores it and renames it, and a port saves at every purchase: is there a hitch in
  the music or controls? Does a V1.0 `.sav` still load? The firmware should be as new as the SDK (0.46).
- The change of mode, which now reads up to 15K from the ROM. In the emulator deep space drops one frame as it starts, and
  planets one, as before.

## Decisions waiting for the user
- NEW VOYAGE writes over a slot that has a voyage without asking (as in 1.0).
- A9 with three crates: PORT_2.0.md says it may be too much.

## Notes
- Once loaded here, a 1.0 voyage is converted, and 1.0 shows it as an EMPTY SLOT. Keep a copy of the `.sav` to go back.
- The web player had no saves database, so by the SDK's docs it kept no voyages. It has one now (`db` in
  CMakeLists.txt); not tried in a browser.
- `../MegaGammaForce` has nothing like `ovlcheck.py`, and could have the same merged-constants bug.
