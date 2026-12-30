# Cosmic Arc II: Picocomputer 6502 (RP6502) port (llvm-mos, C)

A port of the Atari 7800 game, whose repo is `~/Software/Atari7800/Cosmic_Arc_II_7800`: its CLAUDE.md, `docs/QUESTS.md`
and `docs/STORY.md` say how 2.0 plays. `docs/PORT_2.0.md` is the checklist for bringing this port up to 2.0: tick it as
things land. HANDOFF.md has the current state. The sister game `../MegaGammaForce` is the model for overlays, saves and tests.

## Build / run
- `cmake --preset llvm-mos/Release`, then `cmake --build --preset llvm-mos/Release -j8` →
  `build/llvm-mos/release/RP_CosmicArc_II/` (`.rp6502`, `.elf`, `.sym`, `rp6502-emu`). llvm-mos is in
  `~/.rp6502/llvm-mos/bin`. New source files go in `target_sources` in CMakeLists.txt.
- **The `.sav` beside the ROM is the player's own voyages.** Give every emulator run its own `--save-file`
  (`run.py` and `playtest.py` do).
- Every push to `main` builds and publishes https://jasonfrowe.github.io/RP_CosmicArc_II/RP_CosmicArc_II/. Bigger
  work goes on a branch; merge only when the user says so.
- Hardware and OS docs: https://picocomputer.github.io/ (`vga`, `ria`, `api`, `port` for saves, `emu`, `sdk`).

## Test
- `python3 tests/run.py` (a few seconds): before every commit to the game. All must pass. A new feature or a fixed bug
  gets a test: `tests/<name>.txt`, whose commands are explained at the top of run.py; saves are tested in
  `tests/saves.py`, rules that need many tries in `tests/rules.py`, people and
  jobs in `tests/jobs.py`, the story in `tests/chapters.py`, the text screens' speed and drawing in `tests/menus.py`. Look at the pictures too (`--out DIR`).
- `python3 tools/playtest.py SCRIPT.txt [--out DIR]` for one look.
- The title remembers its cursor, and the map builds its menu on entry: after poking `voy.sector`, leave the map
  (to the achievements, say) and come back.
- Chance follows the frame count, so runs that differ only a little may draw the same numbers: poke `rng_x` to try many.
- `tests/voyages_1x.sav` was made by 1.0 itself. Never regenerate it with a newer build.

## Memory: overlays
- The build prints what's left, from `tools/ovlcheck.py`. Under 1 KB for the stack fails the link.
- One slot (`src/overlay.ld`) holds the running mode's code and constants: **T** title, slot picker, `saveload.c` and the
  galaxy generator; **M** map and achievements; **D** starport, TALK and the story (the biggest); **S** deep space and the escape pod; **P** planet.
  Only `set_mode()` in main.c loads one.
- **An overlay may use itself and the resident code, never another overlay.** What two modes need is resident: `galaxy.c`,
  `people.c`, `save.c`, `video.c`, `main.c`'s `voy_*` and `ach_*`. Entry points are `__attribute__((noinline))` and listed in
  `ovlcheck.py`, which stops the build on any other use.
- **Equal constant tables get merged, even across overlays**, and the one copy left may be in the wrong one.
  `ovlcheck.py` catches it; the fix is one resident table that both use (`gdx`, `gdy`).
- Variables stay resident. So do string literals: write `T("...")` (overlay.h) to put one in the overlay, or a
  `static const char x[N][M]` for a table (count the NUL: the compiler doesn't warn). In the biggest it gains nothing.
- **Never give `music_play()` a string from an overlay**: it keeps the pointer.

## Screen and sound
- **`video_set_mode()` shows nothing until the next `video_commit()`.** Call it first, then fill the maps and the text in the
  same frame's work: shown earlier, the last screen's map appears in the new one's tiles.
- **`txt_*` draw into RAM (`txt_buf`)**, and `video_commit()` sends what they touched: a screen may be cleared and drawn again without
  a flash. It still costs time, so redraw only what changed (port.c: `draw_message()`, `draw_numbers()`, `talk_draw_page()`).
- **Backdrops** (`tools/backdrops.py`, `docs/ART.md`): one 39K record of `ROM:backdrops.bin` in XRAM at a time, loaded by `video_set_mode()`
  only when it's another. A story picture takes its place. The star chart's map is in it too, where a planet has its ground's.
- The Ark is one frame of 64 colours, drawn by `ark_place()` (video.c), which runs her lights by the palette.
- `music_update()` catches up after a slow frame, by 8 frames at most.
- Music has all nine channels of the OPL2. The songs are `tools/songs.py`, arranged by `gen_music.py`. An FM patch's volume register says
  little of how loud it sounds, so instruments are measured (`music_levels.json`) and `MIX` is in dB as heard: after changing one, run
  `hear_music.py --measure` (numpy, and Furnace's Nuked OPL2), then `hear_music.py` for each part's level.
- `sfx_play(id, priority)`: effects are on the PSG, in four
  lanes (`gen/sfx_ids.h`), and the big moments are samples on the PCM device, one at a time. As in MegaGammaForce.
- `music/pcm/*.wav` may be edited or replaced by the user: `gen_sfx.py` keeps those there unless given `--pcm`.

## People and jobs (section C; the 7800's `docs/QUESTS.md`)
- `people.c` (resident) has standing, favours (`trusts(WHO_...)`) and what ends a job; `talk.c` (overlay D) the TALK tab and
  offers. **A port's person is `person_at(sector)`**, by order of sector, not `galaxy_port_index()`.
- `story/people.txt` and `images/faces/` make `ROM:people.bin` and `people_gen.h` as the game is built (`tools/people.py`).
- An offer comes from the seed, the person and the stardate, never from `rng_u8()`: a reload mustn't give another.

## The story (section D; the 7800's `docs/STORY.md`)
- `story.c`: `voy.story` is the step it's at, the table `steps[]` what each waits for; it comes before a keepsake and any talk of
  work. `scene.c`: the pictures. `port.c` moves between them and the port (`after_scene()`, `after_story()`).
- `story/story.txt` and `images/story/` make `ROM:story.bin`, `ROM:scenes.bin` and `story_gen.h` (`tools/story.py`). The
  text is the 7800's, but for its BLINKERS. Pictures and portraits have 256 colours: `docs/ART.md` has their rules.
- `relic_state` 2 is sold (`relic_buyer` says to whom; Lady Zill sells it back) or, at step `ST_END`, lit.
- Tests of other things at a port set `voy.story` to 12, over, or the story is told first.

## Saves (`src/save.h`)
- Three slots, `SAVE:ca2_s<N>.dat`: a header (mark, version, size, checksum), then `voyage_t`. Written as `.new`, then
  renamed over the old.
- **A save stops everything while the drive writes**, which the emulator doesn't show. At a port call `port_save_soon()`, and only when
  something changed: it saves once no button's been pressed for 45 frames. Undocking saves at once.
- **Add fields to `voyage_t` only at its end**, raise `SAVE_VERSION`, set them for older voyages in `upgrade()`
  (saveload.c), and add a save of the version before to the tests.
- **Only the galaxy's seed is saved.** Never change what an existing `GX_GEN_*` makes from a seed: add a new generator,
  and point `GX_GEN_NEW` at it. `tests/galaxies_1x.json` holds 1.0's to that,
  `galaxies_2.json` 2.0's.

## Conventions
- START pauses (`pause.c`, resident, called by main.c's loop, so a mode never sees it but in the title, a story picture and the escape pod's end).
  Quitting to the title is only there: B never leaves the game. QUIT on the title ends the program.
- Gamepad first: A, B, X, L1, R1, START. Text screens are 40 x 30 characters.
- `src/gen/`, `images/` and `music/` come from `tools/gen_*.py`; look for hand edits before running one again
  (`gen_backdrops.py` needs numpy and Pillow; the build needs neither).
- Comments say why, briefly. Keep README.md, the manual, HANDOFF.md and `docs/PORT_2.0.md` in step with behaviour.
