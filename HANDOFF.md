# Handoff: 2026-12-23

## State
- `main` is the released 1.0 (`V1.0`, 2026-11-23, plus a few fixes). Branch `v2.0` brings the port up to the 7800's 2.0:
  `docs/PORT_2.0.md` is the plan. It's pushed as it goes.
- **Section 0 is done** (SDK 0.46, overlays, save format), and the user has played it.
- **Sections A and B are done**: the 7800's rules. The user has played them, and likes them.
- **Sound** is on the OPL2 (music), PSG and PCM (effects), as in MegaGammaForce. Changes of screen no longer show scrambled
  tiles. Both wait for the user's ears and eyes.
- Next: C1-C5 (people and jobs), then C6-C9, D, E.
- Room: 29,705 bytes free above a 1 KB stack. Resident 19.0K, slot 15.0K, set by deep space. XRAM: under 26K of 64K used.
- Tests: `tests/run.py`, 20, all passing in the emulator.

## The user has decided
- The rules follow the 7800's, so 2 crates a planet. NEW VOYAGE asks before replacing a voyage.
- Old saves don't matter much to them. They load anyway, and are tested.

## To check on hardware
- Saving. Each save now makes a file, stores it and renames it, and a port saves at every purchase: is there a hitch in
  the music or controls? The firmware should be as new as the SDK (0.46).
- The change of mode, which now reads up to 15K from the ROM. In the emulator deep space drops one frame as it starts, and
  planets one, as before.

## Notes
- **`GX_GEN_2` isn't released yet**: until 2.0 is, it may still change, and then `tests/galaxies_2.json` is made again (run
  the test `galaxies` with `--out DIR`, copy it from there).
- The manual's text (`manual.html`) has the new rules; its PDF and pictures are still 1.0's: `tools/make_manual.py`, once
  the rules have been played.
- Once loaded here, a 1.0 voyage is converted, and 1.0 shows it as an EMPTY SLOT. Keep a copy of the `.sav` to go back.
- The web player had no saves database, so by the SDK's docs it kept no voyages. It has one now (`db` in
  CMakeLists.txt); not tried in a browser.
- `../MegaGammaForce` has nothing like `ovlcheck.py`, and could have the same merged-constants bug.
