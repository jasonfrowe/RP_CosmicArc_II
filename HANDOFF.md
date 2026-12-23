# Handoff: 2026-12-23

## State
- `main` is the released 1.0 (`V1.0`, 2026-11-23, plus a few fixes). Branch `v2.0` brings the port up to the 7800's 2.0:
  `docs/PORT_2.0.md` is the plan. It's pushed as it goes.
- **Section 0 is done** (SDK 0.46, overlays, save format), and the user has played it.
- **Sections A and B are done**: the 7800's rules. The user has played them, and likes them.
- **Sound** is on the OPL2 (music), PSG and PCM (effects), as in MegaGammaForce.
- **Section C is done** (people, jobs, amends, favours, keepsakes). The user has played the game on real hardware since: no issues.
- **Sections D and E are done**: the opening, the story, two endings, THE ARK, the manual (24 pages) with its pictures and
  PDF.
- The user has played it, and it plays well. They're redrawing the portraits and the story's pictures, by `docs/ART.md`: the
  game now shows both in 256 colours, the pictures at 320 x 96. XRAM: 59.9K used, of 63.75K allowed.
- Next: their art, then 2.0 can be released (merge to `main`, which publishes it, only when they say so).
- Room: 25.9K free above a 1 KB stack. Resident 20.1K, slot 17.7K, set by the starport (D), which has the story too.
- Tests: `tests/run.py`, 31, all passing in the emulator.

## The user has decided
- The rules follow the 7800's, so 2 crates a planet. NEW VOYAGE asks before replacing a voyage.
- Old saves don't matter much to them. They load anyway, and are tested.

## To check on hardware
- The story's pictures: each reads 31K (it was 15K when the user last played) from the ROM as it comes up, with the screen black meanwhile. Is the wait short, and
  does the music hold?
- The story's pace: how long it takes to be trusted by Oma Brisk, Tender Six and Dr Quill, whom it waits for.

## Notes
- **`GX_GEN_2` isn't released yet**: until 2.0 is, it may still change, and then `tests/galaxies_2.json` is made again (run
  the test `galaxies` with `--out DIR`, copy it from there).
- `tools/make_manual.py --shots` makes the manual's pictures and PDF again (Chrome); `tools/playtest.py docs` the README's.
- The 7800's BLINKERS and BURROWERS are SKITTERS and DODGERS here. `story/people.txt` and `story/story.txt` are
  copies of its, with that one change.
- Save versions 2 to 4 are this branch's: if fields are added before 2.0 is out, raise it again all the same.
- Once loaded here, a 1.0 voyage is converted, and 1.0 shows it as an EMPTY SLOT. Keep a copy of the `.sav` to go back.
- The web player had no saves database, so by the SDK's docs it kept no voyages. It has one now (`db` in
  CMakeLists.txt); not tried in a browser.
- `../MegaGammaForce` has nothing like `ovlcheck.py`, and could have the same merged-constants bug.
