# Handoff: 2026-12-23

## State
- `main` is the released 1.0 (`V1.0`, 2026-11-23, plus a few fixes). Branch `v2.0` brings the port up to the 7800's 2.0:
  `docs/PORT_2.0.md` is the plan. It's pushed as it goes.
- **Section 0 is done** (SDK 0.46, overlays, save format), and the user has played it.
- **Sections A and B are done**: the 7800's rules. The user has played them, and likes them.
- **Sound** is on the OPL2 (music), PSG and PCM (effects), as in MegaGammaForce. Changes of screen no longer show scrambled
  tiles. Both wait for the user's ears and eyes.
- **Section C is done** (people, jobs, amends, favours, keepsakes), in the emulator. It waits for a play-test: the pay, the
  time given, and how fast standing moves.
- Next: D (the story), then E.
- Room: 28,691 bytes free above a 1 KB stack. Resident 19.9K, slot 15.1K, set by deep space (S). The starport (D) is 13.8K, so
  the story wants an overlay of its own. XRAM: under 28K of 64K used.
- Tests: `tests/run.py`, 25, all passing in the emulator.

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
- The manual has only a line on the people: they want a page of their own, best written with the story's.
- The 7800's BLINKERS and BURROWERS are SKITTERS and DODGERS here. `story/people.txt` is a copy of its, with that one change.
- Save version 3 is this branch's: if D adds fields before 2.0 is out, raise it again all the same.
- Once loaded here, a 1.0 voyage is converted, and 1.0 shows it as an EMPTY SLOT. Keep a copy of the `.sav` to go back.
- The web player had no saves database, so by the SDK's docs it kept no voyages. It has one now (`db` in
  CMakeLists.txt); not tried in a browser.
- `../MegaGammaForce` has nothing like `ovlcheck.py`, and could have the same merged-constants bug.
