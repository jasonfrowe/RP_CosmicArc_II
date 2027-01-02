# Cosmic Arc II (Picocomputer RP6502)

<!-- rp6502
preset: llvm-mos/Release
publish: RP_CosmicArc_II.zip
frames: 60
-->
[![Cosmic Arc II: a battle, a catch on a planet, and the story](docs/cosmic_arc_ii_showcase.gif)](https://jasonfrowe.github.io/RP_CosmicArc_II/RP_CosmicArc_II/)

▶ **[Play it in your browser](https://jasonfrowe.github.io/RP_CosmicArc_II/RP_CosmicArc_II/)**

A full port of **Cosmic Arc II** (originally built for the Atari 7800 + AstroCart) to the **Picocomputer RP6502**, taking advantage of the RP6502's 8 MHz 65C02 CPU, 320×240 3-plane 4bpp VGA graphics, hardware tilemap scrolling, Yamaha OPL2 FM audio, USB keyboard/gamepad input, and `SAVE:` filesystem persistence.

📖 **[Read the 24-Page Game Manual (5"×7" PDF)](docs/manual/Cosmic_Arc_II_Manual_5x7.pdf)** | [HTML Source](docs/manual/manual.html)

## Features

- **64-Sector Seeded Galaxy**: 12×8 grid-laid TradeWars-style galaxy with two-way and one-way warps, four threat tiers (Safe Space, Core, Mid-Rim, Outer Rim), 11 starports, planets, nebulae, and the Outer-Rim Relic.
- **Navigation & Charts**: Sector View, interactive 12×8 Galactic Star Chart with fog-of-war inspection, and Close-Up Sector Circuit Chart.
- **Deep Space Combat**: Defend the Ark along 8 equal-arrival firing lanes with energy-neutral point-defense lasers, or launch the **Fighter** (8-way directional flight with inertia, screen wrap, twin blasters, tether energy, invulnerable recall) while the Ark's 8-way auto-turret covers you. Battle **Raiders**, **Gunships** with homing **Missiles**, and collect **Salvage Pods** for Ark energy.
- **Planetary Extraction**: Smooth hardware-scrolled 1024-pixel wrapping worlds across 6 palettes (`VERDA`, `RUBRA`, `GLACI`, `UMBRA`, `ARENA`, `TOXIS`), Ark docking tunnel, shimmering tractor beam, 6 alien creature species with reactive AI, heavy ore crates, synchronized sweeping tower defense guns with screen-wide pulses, the 45-second meteor storm with docked Ark laser defense, and live 16-cell Planet Scanner.
- **Starports & Economy**: Tabbed menus for Commodities (dynamic stock & tier pricing + Relic rumours), Bio-Bounty (sell specimens or keep 2/2 pairs for the Ark manifest), Shipyard (energy recharge, hull upgrades up to 250, cargo holds 10/15/20), and Safe Space Bank (savings survive Ark loss).
- **People & Jobs**: Each starport has someone to talk to, with a portrait and a standing with you, from POOR to FRIEND. Bring them creatures or carry their parcels before the last day, one job at a time. Trust brings a favour, friendship a keepsake; but good and evil people are paired off, and a job for one costs you with the other. Lady Zill steals.
- **A Story**: A new voyage opens with the theft of the Ark. Six chapters follow, told by the people at the starports to someone they trust: what the ship was for, and what the Relic is. They have no deadlines, and `NEXT:` on the BIO tab says who to see. The Relic stays aboard until you choose to sell it, and there are two endings; the voyage goes on after either.
- **Escape Pod & 18 Achievements**: Losing the Ark launches the emergency escape pod back to Sector 1 (keeping bank savings, star chart, achievements, and about three in four of the upgrades). Track 18 achievements on the Achievements screen.
- **3-Slot Persistence**: The voyage is saved as you play, to `SAVE:ca2_s0.dat` .. `ca2_s2.dat`. The web player keeps them too, in the browser. Voyages from 1.0 still load, and are converted: 1.0 can't read them afterwards, so keep a copy of the `.sav` if you want to go back.
- **Audio on all three devices**: 9 looping streamed VGM tunes on all nine channels of the OPL2 (`Title`, `Map`, `Port`, `Story`, `Space`, `Pirates`, `Planet`, `Harsh`, `Lost`), 15 sound effects in four prioritized lanes on the PSG, and samples on the PCM device for the big moments: the Ark or a ship lost, the big explosions, the storm's klaxon and the Relic.
- **No MathUnit Required**: Software fixed-point trig, octant `atan2`, fast `hypot`, and 32-bit xorshift RNG in `src/math_fixed.c` running natively on the 8 MHz 65C02.

| The Opening | Setting Out | People & Jobs |
|---|---|---|
| ![The vault](docs/m5_vault.png) | ![Setting out](docs/m5_away.png) | ![Oma Brisk offers a job](docs/m5_talk.png) |

| Deep Space | Fighter & Pirates | Planet Extraction |
|---|---|---|
| ![Deep Space](docs/m2_space.png) | ![Fighter](docs/m2_fighter.png) | ![Planet](docs/m3_planet.png) |

| Sector View | Starport | Close-Up Circuit |
|---|---|---|
| ![Sector](docs/m4_sector.png) | ![Port](docs/m4_port.png) | ![Close-Up](docs/m4_closeup.png) |

## Controls

| Action | Gamepad | Keyboard |
|---|---|---|
| Move / Aim / Navigate | D-Pad / Stick | Arrow Keys or `WASD` |
| Confirm / Fire / Tractor Beam | `A` | `Z`, `J`, `Space`, or `Enter` |
| Back / Undock / Fighter / Drop Cargo | `B` | `X`, `Esc`, or `Backspace` |
| Secondary (Keep Specimen / Erase Slot) | `X` | `C` or `K` |
| Previous / Next Page or Tab | `L1` / `R1` | `Q` / `E` (or `[` / `]` / `Tab`) |
| Pause: a menu, with the title screen | `START` | `P`, and `Esc` in a fight |

Started from a launcher, such as the [Arcade](https://github.com/jasonfrowe/RP6502_Arcade), the title's menu ends with QUIT, which goes back to it.

## Building & Running

Requires **LLVM-MOS** (`mos-rp6502-clang`), **CMake 3.28+**, and **Python 3** (standard library only).

```bash
# Configure & build native ROM + web player zip
cmake --preset llvm-mos/Release
cmake --build --preset llvm-mos/Release

# Play in the bundled RP6502 emulator
build/llvm-mos/release/RP_CosmicArc_II/rp6502-emu \
    build/llvm-mos/release/RP_CosmicArc_II/RP_CosmicArc_II.rp6502

# Run the tests, headless
python3 tests/run.py
```

The game is bigger than the 6502's memory. Each mode (title, map, starport, deep space, planet) is an overlay: they
share one stretch of RAM, and each is loaded from the ROM as its mode starts. `src/overlay.ld` lays them out, and
`tools/ovlcheck.py` stops the build if one uses another.

### Regenerating Art & Audio (optional)

All generated assets are committed, and can be regenerated with standard-library Python 3:

```bash
python3 tools/gen_backdrops.py # images/space and images/worlds (needs numpy and Pillow; the build doesn't)
python3 tools/gen_art.py    # 4bpp indexed PNG sprite & tile sheets + src/gen/assets.h
python3 tools/gen_sfx.py    # music/sfx.bin + src/gen/sfx_ids.h; with --pcm, music/pcm/*.wav too
python3 tools/gen_music.py  # music/*.vgm, from the songs in tools/songs.py (tools/hear_music.py plays them into WAVs)
```

The people's words are in `story/people.txt`, the story's in `story/story.txt`; the portraits in `images/faces`, the story's
pictures in `images/story`, and the backdrops in `images/space` and `images/worlds`. Edit any of them and rebuild. [docs/ART.md](docs/ART.md) has the pictures' rules.

## License

GPL-3.0, matching the rest of the Cosmic Arc series.
