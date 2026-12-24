# Handoff: 2026-12-23

## State
- **2.0 is on `main`** (merged 2026-12-23), so the web player has it. `docs/PORT_2.0.md` was the plan; all of it is done. The
  GitHub release is a draft, `V2.0`: publishing it is the user's to do, and makes the tag. 1.0 is `V1.0`.
- **Section 0 is done** (SDK 0.46, overlays, save format), and the user has played it.
- **Sections A and B are done**: the 7800's rules. The user has played them, and likes them.
- **Sound** is on the OPL2 (music), PSG and PCM (effects), as in MegaGammaForce.
- **Section C is done** (people, jobs, amends, favours, keepsakes). The user has played the game on real hardware since: no issues.
- **Sections D and E are done**: the opening, the story, two endings, THE ARK, the manual (24 pages) with its pictures and
  PDF.
- The user has played it, and it plays well. They have redrawn the portraits and the
  story's pictures, by `docs/ART.md`: 256 colours, the pictures at 320 x 96. XRAM: 59.9K used, of 63.75K allowed.
- **On branch `fast-text`, not merged:** the user found the text screens slow on hardware, flashing the stars and slowing the music.
  Text is now drawn in RAM first, the port redraws only what changed and saves once the player pauses, and the music keeps time.
  Once merged, the draft release needs the new ROM.
- Next: the user tries that on hardware.
- Room: 23.6K free above a 1 KB stack. Resident 22.7K, slot 17.4K, set by the starport (D), which has the story too.
- Tests: `tests/run.py`, 35, all passing in the emulator.

## The user has decided
- The rules follow the 7800's, so 2 crates a planet. NEW VOYAGE asks before replacing a voyage.
- Old saves don't matter much to them. They load anyway, and are tested.

## To check on hardware
- `fast-text`: is the music steady through the menus and the opening? Is the pause of a save, 45 frames after a trade, noticeable?
- The story's pictures: each reads 31K (it was 15K when the user last played) from the ROM as it comes up, with the screen black meanwhile. Is the wait short, and
  does the music hold?
- The story's pace: how long it takes to be trusted by Oma Brisk, Tender Six and Dr Quill, whom it waits for.

## Notes
- **`GX_GEN_2` and save version 4 are out in 2.0:** neither may change now. `tests/galaxies_2.json` holds the first to it; before
  version 5, make a `voyages_4.sav` with 2.0's own ROM.
- `tools/make_manual.py --shots` makes the manual's pictures and PDF again (Chrome); `tools/playtest.py docs` the README's.
- The 7800's BLINKERS and BURROWERS are SKITTERS and DODGERS here. `story/people.txt` and `story/story.txt` are
  copies of its, with that one change.
- Save versions 2 and 3 were only ever on the branch.
- Once loaded here, a 1.0 voyage is converted, and 1.0 shows it as an EMPTY SLOT. Keep a copy of the `.sav` to go back.
- The web player keeps voyages now (`db` in CMakeLists.txt): tried in Chrome, across a reload. 1.0's didn't.
- `../MegaGammaForce` has nothing like `ovlcheck.py`, and could have the same merged-constants bug.
