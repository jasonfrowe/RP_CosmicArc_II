# Redrawing the portraits, the story's pictures and the backdrops

Save over the file of the same name and rebuild. The build says what's wrong if one doesn't fit.

| | Portraits | Pictures |
|---|---|---|
| Files | `images/faces/01_oma.png` ... `11_wren.png` | `images/story/`: `vault`, `away`, `lamp`, `basket`, `drawing_room` |
| Size | **56 x 64** exactly | **320 x 96** exactly |
| Colours | up to **255** each | up to **255** each |
| See-through | yes: the dark blue panel shows | no |
| Around it | the panel, and text close on the right and below | black, above and below; it fills the screen's width |

- PNG, not interlaced: RGB or RGBA at 8 bits a channel, or indexed.
- Pixels are square. Each file has a palette of its own.
- **The screen has 32 steps each of red, green and blue.** Every channel is cut down to a multiple of 8, so smooth
  gradients band: dither them. Colours that become the same count once.
- See-through is all or nothing: under half opaque is see-through. No soft edges or glows over the panel.
- Pictures stand still, with their words in white under them: no lettering in the picture.
- A 160 x 96 picture, like the 7800's, works too, each pixel twice as wide.

## Backdrops
| | Space | A planet's sky | A planet's ground |
|---|---|---|---|
| Files | `images/space/`: `title`, and the regions `safe`, `core`, `rim`, `outer` | `images/worlds/0_verda_sky.png` ... `5_toxis_sky.png` | `..._ground.png` |
| Size | **320 x 240** | **512 x 208**; its sides meet | **256 x 208**; its sides meet |
| Different tiles | **149**, of 16 x 16 | **117**, of 16 x 16 | **128**, of 8 x 8 |
| Colours | up to **251** | up to **251**, sky and ground together | |
| See-through | no | no | yes: the sky shows |

- They're stored as tiles, on a grid from the top left. Tiles exactly alike count once, so there's room for detail in a part of the
  picture, and the rest must repeat. Plain black, or a gradient the same all the way across, costs little: dither in a pattern
  of 8 x 8 pixels, not at random. A space picture has 300 tiles in all, so about half of them must be the same as another.
- Text and battles go over space: keep it dark, and the brightest gas away from the middle.
- Four colours twinkle: (248,248,240), (232,240,248), (248,232,208) and (208,224,248). Use them for single stars only.
- **The title's name** is in its picture. Lines 56 to 207 have the menu over them, and 224 to 231 a line of text.
- **The ground's top line and the tower stay where they are:** the game knows their places, the shuttle lands by them, and the gun
  runs up and down the tower, between lines 80 and 176. The sky is hidden below about line 180, behind the ground.
- `tools/gen_backdrops.py` painted them all, and **paints over yours** if run again.

## Ships and rocks
`tools/gen_art.py` renders them, as solids lit from the upper left, into `images/*.png`, and paints over yours if run again. They're
indexed PNGs, and the colours come from the palettes in the script, not the file: `ark.png` may use 64 (`PAL_HULL_0` to `3`; 1 to 4 are
her running lights), the rest 16. The Ark is meant to be the ship of the story's pictures.

## Working larger
Paint at a whole multiple, shrink, then tidy the pixels by hand: 1280 x 384 for a picture, 448 x 512 for a portrait.

## What must stay
- **Portraits:** who they are, for the words mention it: Lady Zill's basket and pearls, Tender Six a machine. One light, from
  the same side, for all eleven, and heads of one size.
- **The Ark** is the same ship in `vault`, `away` and `lamp`: a broad, low saucer. No lamp on her in `away`.
- **The player** is only a silhouette, in `vault`: no face.
- `vault`: the round door forced open, one lit window, the bell. `away`: the vault behind, its window still lit; the red star.
- `lamp`: the round blue lens, the beam to one edge, small ships from all sides, the red star.
- `basket`: gloved hands, pearls, the creature looking up, his one eye like the blue lens; not Lady Zill's whole face.
- `drawing_room`: the lamp lit, weak and with no lens; cages; Lady Zill small, from behind; an empty chair.

The 7800's `art/story/README.md` has more on what each picture should feel like.
