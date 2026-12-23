# Redrawing the portraits and the story's pictures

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
- Until a picture is redrawn, the 7800's 160 x 96 one still works, each pixel twice as wide.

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
