# Bringing the port up to Cosmic Arc II 2.0

Compared 2026-12-23: this port at `4f6c41d` (2026-11-23) with the 7800 game at `v2.0`
(`Cosmic_Arc_II_7800`). The port was made five days before the 7800's 1.0 was tagged,
so the last changes of 1.0 are missing too: groups A and B are those, C and D are 2.0's.

"7800:" says where to look there. Numbers are from the 7800's code.

## 0. First: room, and old saves

> Done 2026-12-23. As built: five overlays (T title, M map and achievements, D port, S space, P planet), 31K free;
> CLAUDE.md has the rules. Saves are version 2, with `galaxy_gen` saying which generator made the galaxy.
> The notes below are from before.

- [x] **The SDK first: 0.40 to 0.46**, as `../MegaGammaForce` did on 2026-12-22 (its commit
  `cf1e671`; copy its `tools/rp6502.py`, `rp6502.cmake` and emulator zips, then rebuild).
  `tools/playtest.py` uses `--save-dir`; 0.46 has `--save-file`. Check that a voyage saved
  by the current release still loads after the move.
- [x] **Program memory is full.** Built as it is, code and data run from `$0200` to
  `$FDD8`, and the stack starts at `$FF00`: 295 bytes left, for the stack too. XRAM is
  fine: under 24K of 64K used.
  - **Overlays, as MegaGammaForce has them** (`src/overlay.ld`, `overlay_load()` in
    `stage.c`, the `code<N>.bin` part of `CMakeLists.txt`; its CLAUDE.md has the rules).
    They suit this game better still: its modes are never in use together. Sizes, each
    file compiled by itself: space 15.0K, planet 12.1K, map 8.7K, port 6.6K, achievements
    2.5K. Sharing one 15K slot would free up to about 30K, less whatever has to stay
    resident (the galaxy's helpers, which other modes call). An estimate: measure it.
  - TALK, jobs and the story then get overlays of their own.
  - Words, portraits and pictures are files in the ROM, read when needed.
  - Not `ria_execv` and two ROMs: each ROM has its own `SAVE:`, so they couldn't share
    the voyages.
  - `main` is 28K because nearly everything is inlined into it: an overlay's entry points
    must be `noinline`.
- [x] **Saves: a version, and a conversion.** `save_read` only takes a file of exactly
  `sizeof(voyage_t)` (219 bytes now). Add one field and every old voyage shows as an
  EMPTY SLOT, ready to be written over. Read the old size, convert, write the new.
  Write to a new file and rename it over the old (the docs' Save Files example), so a
  save cut short doesn't lose the voyage.
- [x] **Keep the old galaxy generator for old voyages.** Only the seed is saved, and the
  galaxy is made again from it on loading. Changing the generator (A1, A2) would move
  every sector of a saved voyage. Save which generator made it.

## A. Rules changed in 1.0 (all small)

> A and B done 2026-12-23, by the 7800's rules, with tests (`tests/rules.py`, `planet_clear.txt`). As built: new voyages
> get the 7800's ports, planets, nebulae and relic from a new generator (`GX_GEN_2`), 1.0's voyages keep theirs; 2 crates
> a planet, and the beam lifts one even with full holds, or a planet couldn't be cleared; every galaxy, old ones too, has a
> SKITTER planet (`g_gx.blink`). VOYAGES has one list of slots: a saved one goes on, an empty one starts anew, X erases (it asks).
> Selling a creature lowers only its own kind's bounty at that port (`bio_glut`, save version 5): the 7800 lowers them all.
>
> Not in this list, but done too: a planet has 2-4 creatures out, never more than are left (all of them, before).

| | | Port before | 7800 |
|---|---|---|---|
| [x] A1 | Planets | each sector 40% | **exactly two in every five sectors**, never a port, so there's always one near |
| [x] A2 | Nebulae outside safe space | 12% | 20% of what's left |
| [x] A3 | Starting credits | 200 | **500** |
| [x] A4 | Hull | to 200, 20 upgrades, 1,000 + 200 each | **to 250, 30 upgrades, 500 each**; REFIT's text too |
| [x] A5 | Holds upgrades | 3,000, then 6,000 | **1,000 each** |
| [x] A6 | Guns' sweep, lines a second, levels 1-5 | 15, 20, 30, 60, 60 | **15, 15, 30, 45, 60** |
| [x] A7 | Frames between pulses, levels 1-5 | 140, 115, 90, 65, 45 | **150, 135, 120, 90, 60** (still x 0.5 to 1.5 by chance) |
| [x] A8 | Creatures by level | from a band of three; blinkers (SKITTER) one in three at levels 4-5 | bands start at 0, 1, 2, 2, 3; **blinkers rare**: just one, on one level 4-5 planet in ten |
| [x] A9 | The Ark leaves a planet by itself | when all the creatures are caught | when **every creature and crate** is delivered, and never after the klaxon |
| [x] A10 | Gunships | park anywhere round the Ark, so they can fly over it | park between lanes **on the side they came in by** |
| [x] A11 | One-way warps | red in the sector view only | **red on the star chart and close-up** too |

- **A8 needs a guarantee with it:** make sure every galaxy has a blinker planet, or about
  one in four can't earn PAIRS or SURVEY or finish the story (it was a bug in 1.0; the
  port, with common blinkers, doesn't have it).
- **A9:** the port puts 3 crates on a planet, the 7800 has 2. All 3 before the klaxon may
  be too much.

## B. After 1.0 (2026-11-30)

- [x] B1. **Encounters stop at wave 6**, but sectors 62-64 are always **wave 7**. DEEP RAID
  is a wave-7 encounter survived (now: wave 10). Change its text.
- [x] B2. **The Ark lost keeps about three in four** of the hull and hold upgrades (now:
  all lost). 7800: `gx_salv`.
- [x] B3. **The Relic pays 5,000** (now 2,000). See D5: selling it becomes a choice.
- [x] B4. **Creatures and a low shuttle.** Fright is a flat 75% now. On the 7800 it climbs
  to certain over the lowest 16 lines, creatures there dart to and fro instead of running
  off, and may dodge the beam (up to 75% at the very bottom). Hugging the ground was the
  best way, and too easy. 7800: `pl_overhead`, `pl_dodge`; test on feel.
- [x] B5. **The Relic's rumour** names a sector one warp from it. The port prints its own
  number less one, which may be nowhere near on the map.

## C. People and jobs (7800: `docs/QUESTS.md`, `story/people.txt`)

- [x] C1. **A TALK tab** at every port: portrait, name, title, standing, and words that
  change with standing. The 11 people go **in order of sector**: `port_sec[]` isn't
  sorted, so use a port's rank, not its index. The 7800 also spreads the rim's ports out
  (one each in 16-23, 24-31, 32-40, 41-48, 49-56, 57-64).
- [x] C2. **Standing**, 0-30 each, from 8: POOR 0-3, STRANGER 4-13, TRUSTED 14-23,
  FRIEND 24-30. Only jobs move it.
- [x] C3. **Jobs, one at a time**: specimens or a parcel (2-4 holds), with a last day.
  +2 done, +3 hard, +1 for a parcel's receiver, -1 or -2 with the opposite number, -2
  given up or the Ark lost, -4 late. Evil people pay half as much again.
- [x] C4. **Offers change with every visit.** The port saves all the time, so save the
  offer as well, or reloading becomes a way to choose one. *(As on the 7800, it's worked out
  from the galaxy's seed, the person and the stardate, so a reload gives the same one.)*
- [x] C5. **Where a job shows:** a line in the sector view (red for the last two days), a
  blinking `!` on the star chart, `JOB` on the BIO tab, and what the creatures look like
  on TALK. A parcel counts in `voy_holds_used`.
- [x] C6. **Amends:** a POOR person asks one free job, which puts them back to STRANGER.
- [x] C7. **Lady Zill** steals about one visit in five as you leave. While she's POOR,
  encounters are 30 points likelier.
- [x] C8. **Eleven favours** from people who trust you, each touching a different rule
  (repairs, bounties, encounters, pirates' pay, the chart...). QUESTS.md section 3.
- [x] C9. **Keepsakes** from FRIENDS, three with a hull upgrade, and **KEEPSAKES**, the 17th
  achievement.

## D. The story (7800: `docs/STORY.md`, `story/story.txt`)

> Done 2026-12-23, by the 7800's rules, with tests (`tests/chapters.py`). As built: `story.c` (chapters, deals, everyone
> aboard) and `scene.c` (the pictures) are in the starport's overlay, now the biggest at 17.7K, for docking, TALK and the
> pictures all lead into each other. 25.9K is still free. The pictures were the 7800's; they've since been redrawn (`docs/ART.md`). They stand still:
> on the 7800 too, the glows its art notes ask for were never made.

- [x] D1. **The opening:** the vault, the stolen Ark, then Oma Brisk's advice. It can be
  skipped, and the voyage starts **docked at sector 1**, not on the map.
- [x] D2. **Six chapters**, told on TALK before any talk of work. No deadlines, and they
  don't use the job slot.
- [x] D3. **`NEXT:`** on the BIO tab: who to see for the next chapter.
- [x] D4. **Lady Zill's lens and her offer** (10,000, 5,000 or a gift, by standing); her
  pirates hunt you while you carry the Relic and don't have the lens.
- [x] D5. **The Relic stays aboard** until the player sells it, on the TRADE tab. RELIC is
  earned on docking. Sold, Lady Zill will always sell it back. Now, docking sells it
  automatically. An old save with it already delivered must be able to buy it back.
- [x] D6. **Two endings**, with everyone coming aboard in the true one, and **THE ARK**, the
  18th achievement. The voyage goes on after either.
- [x] D7. **Five pictures** (`art/story/*.png`, 160 x 96) and **11 portraits** (`art/faces/`,
  56 x 64). They're PNGs already: at 4 bits a pixel, 7.5K a picture and 1.8K a portrait,
  so XRAM holds one of either easily. The port can show 16 colours, so they could be
  redrawn richer.

## E. Goes with the rest

- [x] E1. **18 achievements:** `ach_bits` and `popcount16` are 16 bits, the cursor wraps at
  16, the screen says `/16`, and a fifth row runs into the description box.
- [x] E2. **Names:** the 7800 says BURROWER and BLINKER for the port's DODGER and SKITTER,
  and the story's words use them. Easiest to rename here.
- [x] E3. The manual, README and `tools/playtest.py`, for all of it.

## F. After 2.0: battles by the 7800's numbers

- [x] F1. **Order:** every raider, then the gunships; the first after 200 frames, then one every 120.
- [x] F2. **Hits:** anything takes one hit from a pirate (2 for a raider, 5 for a gunship); the laser and turret took two.
- [x] F3. **The fighter** has 20 frames' grace after a hit. A rock still destroys it.
- [x] F4. **Rocks** take 188 frames to the hull on wave 1, 160 from wave 4 (they took 167 to 125). One that runs into something
  leaves no pieces.
- [x] F5. **Pirates' speeds**, their shots', their first shots, a missile's life, the hit boxes, and how they sidestep a rock.
- [x] F6. The last batch of rocks is the wave + 1; the Ark keeps its last point of energy; the pirates' music lasts as long as they do.

## Already in the port
The holds count on a planet, warping from the star chart, tab bars, leaving a planet
early, the bank, the escape pod, three save slots, practice modes on the title. The 7800's
scrambled-screen fix is about its memory banks, so there's nothing to bring over.

## An order that works
1. Section 0's save version and generator, then A and B: a "1.1" that plays like the
   7800's rules. Mostly numbers, but even these need a little of section 0's room.
2. Make room properly.
3. C1-C5, then C6-C9.
4. D, then E as each part lands.
