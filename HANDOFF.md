# Handoff: 2026-12-23

## State
- Same controls as the other games (2026-12-30, for V2.2; the user approved it on hardware): Start pauses, with RESUME and TITLE SCREEN; B or Esc goes back, and on the title only points at QUIT, the last line; Start goes on whatever is chosen; View and Xbox do nothing. Y no longer copies X. SDK 0.47. The manual has the new names.
- **2.0 is on `main`** (merged 2026-12-23), so the web player has it. `docs/PORT_2.0.md` was the plan; all of it is done. The
  GitHub release `V2.0` has the ROM from before the faster text screens. 1.0 is `V1.0`.
- **2.1** is what's on `main` now: all of the below. Its release, `V2.1`, was published 2026-12-23.
- **Section 0 is done** (SDK 0.46, overlays, save format), and the user has played it.
- **Sections A and B are done**: the 7800's rules. The user has played them, and likes them.
- **Sound** is on the OPL2 (music), PSG and PCM (effects), as in MegaGammaForce.
- **Section C is done** (people, jobs, amends, favours, keepsakes). The user has played the game on real hardware since: no issues.
- **Sections D and E are done**: the opening, the story, two endings, THE ARK, the manual (24 pages) with its pictures and
  PDF.
- The user has played it, and it plays well. They have redrawn the portraits and the
  story's pictures, by `docs/ART.md`: 256 colours, the pictures at 320 x 96. XRAM: 59.9K used, of 63.75K allowed.
- **Faster text screens** (2026-12-23): the user found them slow on hardware, flashing the stars and slowing the music. Text is now
  drawn in RAM first, the port redraws only what changed and saves once the player pauses, and the music keeps time. The user has
  tried it on hardware: much better.
- **The polish** (merged 2026-12-23; the user has played it): battles by the 7800's own numbers (`pirates.asm`), with
  every raider before the first gunship; alien raiders, gunships and seekers, a plated Ark
  like the story pictures', a saucer for the fighter and shuttle, and rocks that tumble, all rendered by `gen_art.py`; painted backdrops for space, each region and
  each world; the title's name drawn, not typed. XRAM is full. The user has
  tried the first of it on hardware (before the new ships): much nicer, and no slowdowns.
- A pause (START) with TITLE SCREEN, instead of B on the map; a bomber of its own shape and colours; a new tractor
  beam, light from the Ark's bay for the ladder, and a bubble for what the shuttle carries.
- New music: nine tunes (Port, Story, Harsh for RUBRA/UMBRA/TOXIS, and Lost are new) from `tools/songs.py`. It was made by
  numbers, never heard by its maker: the user's ear has the last word. The title has one VOYAGES item instead of NEW and CONTINUE.
- Bounties fall by species, not all together (the user's wish; the 7800 still has one count a port). Save version 5.
- Creatures move by the 7800's rules (`update_creatures_and_crates()`): gliders no longer run from the shuttle.
- Room: 21.5K free above a 1 KB stack. Resident 24.4K, slot 17.9K, set by the starport (D), which has the story too.
- Tests: `tests/run.py`, 41, all passing in the emulator.

## The user has decided
- The rules follow the 7800's, so 2 crates a planet. The title has one list of voyages.
- Old saves don't matter much to them. They load anyway, and are tested.

## To check on hardware
- The story's pictures: each reads 31K (it was 15K when the user last played) from the ROM as it comes up, with the screen black meanwhile. Is the wait short, and
  does the music hold?
- The story's pace: how long it takes to be trusted by Oma Brisk, Tender Six and Dr Quill, whom it waits for.

## Notes
- **`GX_GEN_2` and save version 4 are out in 2.0, and version 5 in 2.1:** none may change now. `tests/galaxies_2.json` holds the first
  to it; before version 6, make a `voyages_5.sav` with 2.1's own ROM.
- `tools/make_manual.py --shots` makes the manual's pictures and PDF again (Chrome); `tools/playtest.py docs` the README's.
- The 7800's BLINKERS and BURROWERS are SKITTERS and DODGERS here. `story/people.txt` and `story/story.txt` are
  copies of its, with that one change.
- Save versions 2 and 3 were only ever on the branch.
- Once loaded here, a 1.0 voyage is converted, and 1.0 shows it as an EMPTY SLOT. Keep a copy of the `.sav` to go back.
- The web player keeps voyages now (`db` in CMakeLists.txt): tried in Chrome, across a reload. 1.0's didn't.
- `../MegaGammaForce` has nothing like `ovlcheck.py`, and could have the same merged-constants bug.
