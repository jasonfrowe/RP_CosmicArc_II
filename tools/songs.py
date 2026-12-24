"""The songs of Cosmic Arc II, for gen_music.py.

A song is sections, played in order, and all the parts of a section play at once.

  chords  a bar each, between |; two in a bar share it. "Bb/D" has D in the bass
  lead    a tune: note:sixteenths, r for a rest; bars between |
  second  the second voice: "echo" (the lead again, late and soft), "harmony" (under the lead, in the
          chord), or a tune of its own
  bass    a bar's pattern, or a list taken in turn, a character for each sixteenth: R root, O its octave,
          5 fifth, 3 third, a a step up to the next chord's root, - hold, . rest
  arp     the same: 0-7 the chord's notes going up
  pad     the same: x all three notes of the chord
  kit     two lines: K kick, S snare, s a soft one, T M L toms / h hat, o open, C crash, r ride
  fill    the kit of the section's last bar
  ins     instruments, for the parts that change theirs
  mix     decibels up or down, for parts
  up      semitones to raise it all

The Ark's theme (D A G A | Bb A F) is the title's, and comes back, changed, in the others.
"""

ARK_1 = "D5:6 A5:6 G5:2 A5:2|A#5:6 A5:2 F5:8|C5:6 F5:6 E5:2 F5:2|G5:6 E5:2 C5:8"

FOUR = "K...S...K...S..."
ROCK = "K..K..K.S.....K."
HATS = "h.h.h.h.h.h.h.o."
HATS16 = "hhhhh.hhhhhhh.ho"
NONE = "................"

TITLE_A = dict(
    chords="Dm|Bb|F|C|Dm|Bb|Gm|Asus4 A",
    lead=ARK_1 + "|D5:6 A5:6 G5:2 A5:2|A#5:4 D6:4 C6:4 A#5:4|A5:6 G5:2 A#5:4 G5:4|A5:12 r:2 A5:2",
    second="echo", bass=["R..RO.R.R..RO.5.", "R..RO.R.R.O.R.a."],
    arp=["0123432101234321", "0213243502132435"], pad="x---------------",
    kit=["K...S..K..K.S...", HATS], fill=["K...S..K..S.SSTL", "h.h.h.h.o......."])
TITLE_A2 = dict(
    chords="Dm|Bb|F|C|Gm|Bb|A|Dm",
    lead="D6:6 C6:2 A5:4 F5:4|G5:2 F5:2 D5:4 F5:8|C6:6 A5:2 F5:4 C5:4|E5:4 G5:4 C6:6 A#5:2|"
         "A#5:6 A5:2 G5:4 D5:4|F5:4 A#5:4 D6:8|C#6:6 D6:2 E6:4 C#6:4|D6:14 r:2",
    second="harmony", bass=["R.RRO.R.R.RRO.5.", "R.RRO.R.R.O.R.a."],
    arp=["0123432101234321", "4321234543212345"], pad="x-------x-------",
    kit=["K...S..K..K.S...", HATS16], fill=["K..KS.SSTTMML.S.", "o...o..........."])

TITLE = dict(speed=8, loop=0,
    ins=dict(lead="brass", second="brass", bass="synbass", pad="strings", arp="sequence"),
    sections=[
        dict(chords="Dm|Bb|Gm|A", bass="R-------R---O---", arp=["0123432101234321", "0213243502132435"],
             pad="x---------------", lead="r:16|r:16|D4:6 A4:6 G4:2 A4:2|C#5:8 E5:8", second="echo",
             ins=dict(lead="horn", second="horn"),
             kit=["K.......K.....K.", "h.h.h.h.h.h.h.h."], fill=["K.S.K.S.SSSSSTML", NONE]),
        TITLE_A, TITLE_A2,
        dict(chords="F|C/E|Dm|Bb|F|C|Gm|A",
             lead="A5:8 C6:4 A5:4|G5:12 E5:4|F5:8 A5:4 F5:4|D5:12 C5:2 D5:2|"
                  "F5:4 G5:4 A5:4 C6:4|D6:4 C6:4 G5:8|A#5:4 A5:4 G5:4 F5:4|E5:8 A5:4 C#6:4",
             second="F4:8 A4:8|E4:8 C5:8|D4:8 F4:4 A4:4|F4:12 r:4|C5:8 F5:8|E5:8 E5:8|D5:8 A#4:8|C#5:8 E5:8",
             ins=dict(lead="reed", second="horn"),
             bass=["R-----R-5---R-a-"], arp=["0.2.4.2.3.4.3.2."], pad="x---------------",
             kit=["K.......S.....K.", "r...r...r...r.r."], fill=["K...K...SsSsSTML", "r...r..........."]),
        dict(chords="Bb|C|Dm|Dm|Bb|C|F|A",
             lead="D6:4 F6:4 D6:4 A#5:4|C6:4 E6:4 C6:4 G5:4|A5:8 F6:8|r:16|"
                  "D6:4 F6:4 D6:4 A#5:4|C6:4 G5:4 E6:8|C6:8 A5:8|C#6:8 E6:8",
             second="echo", ins=dict(lead="bell", second="bell", arp="pluck"),
             bass=["R---------------"], arp=["0.2.4.5.4.2.1.2."], pad="x---------------",
             kit=["................", "r.......r......."], fill=["K.K.S.S.SSSSSSSS", "r..............."]),
        dict(TITLE_A, up=2, second="harmony", kit=["K...S..K..K.S..s", HATS16]),
        dict(TITLE_A2, up=2),
    ])

MAP_A = dict(
    chords="Am7|Fmaj7|C|G|Am7|Fmaj7|Dm7|Esus4 E",
    lead="E5:12 D5:2 C5:2|A4:8 C5:4 E5:4|G5:10 E5:6|D5:12 r:4|E5:8 A5:6 G5:2|E5:8 C5:4 A4:4|D5:6 F5:2 A5:8|A4:8 G#4:8",
    second="echo", bass=["R-----5-O---5---", "R-----5-O-----a-"],
    arp=["0.1.2.3.4.3.2.1.", "0.2.1.3.2.4.3.5."], pad="x---------------",
    kit=["K.........K.....", "..h...h...h...h."])
MAP = dict(speed=9, loop=0,
    ins=dict(lead="flute", second="flute", bass="roundbass", pad="glass", arp="pluck"),
    sections=[
        MAP_A,
        dict(chords="Fmaj7|G|Am|Em7|Fmaj7|G|Cmaj7|Esus4 E",
             lead="C5:4 E5:4 A5:8|G5:6 D5:2 B4:8|C5:4 E5:4 G5:4 A5:4|B5:8 G5:8|"
                  "A5:6 G5:2 E5:4 C5:4|D5:4 G5:4 B5:4 D6:4|E6:12 D6:2 B5:2|A5:8 G#5:8",
             second="A4:16|B4:8 G4:8|A4:8 E4:8|G4:8 E5:8|C5:16|B4:8 G5:8|G5:16|E5:8 B4:8",
             ins=dict(lead="reed", second="horn"), mix=dict(second=-1),
             bass=["R---5---O---5---", "R---5---O-5-3-a-"], arp=["0123454301234543"], pad="x---------------",
             kit=["K.....K.S.....s.", "h.h.h.h.h.h.h.h."], fill=["K.....K.S...s.ss", "h.h.h.h.o......."]),
        dict(chords="Am|F|C|G|Dm|Am|Bb|Esus4 E",
             lead="A4:6 E5:6 D5:2 E5:2|F5:6 E5:2 C5:8|G4:6 C5:6 B4:2 C5:2|D5:6 B4:2 G4:8|"
                  "D5:6 A5:6 G5:2 A5:2|C6:6 B5:2 A5:8|D5:4 F5:4 A#5:8|A5:8 G#5:8",
             second="echo", ins=dict(lead="bell", second="bell", pad="strings"),
             bass=["R---------------"], arp=["0.2.4.2.0.2.4.2.", "4.2.1.2.4.2.1.2."], pad="x---------------",
             kit=[NONE, "r.......r......."]),
        dict(MAP_A, second="harmony", ins=dict(lead="flute", second="strings", arp="bell"),
             kit=["K.....K.S.....K.", "h.h.h.h.h.h.h.o."], mix=dict(arp=-2)),
    ])

PORT_A = dict(
    chords="Dm7|G7|Cmaj7|A7|Dm7|G7|Cmaj7|Cmaj7",
    lead="F5:2 A5:4 F5:2 r:2 E5:2 F5:4|D5:6 B4:2 r:2 G4:2 B4:2 D5:2|E5:4 G5:2 B5:6 r:4|C#5:2 E5:2 G5:4 E5:2 C#5:2 A4:4|"
         "F5:2 A5:4 C6:2 r:2 A5:2 F5:4|G5:4 F5:2 D5:4 B4:2 r:4|E5:6 G5:2 D5:8|r:8 G4:2 A4:2 B4:2 D5:2",
    second="echo", bass=["R---3---5---a---", "R---5---3---a---"],
    arp=["................", "..........4.5.4."], pad=["..x-..x-....x-..", "x-....x-..x-...."],
    kit=["K.....K.S.....K.", "r...r.r.r...r.r."], fill=["K.....K.S..ss.s.", "r...r.r.r......."])
PORT = dict(speed=(9, 7), loop=0,
    ins=dict(lead="vibes", second="vibes", bass="roundbass", pad="epiano", arp="pluck"),
    sections=[
        PORT_A,
        dict(chords="Fmaj7|Fm7|Em7|A7|Dm7|G7|Cmaj7|A7",
             lead="A5:8 C6:4 A5:4|G#5:8 C6:4 G#5:4|G5:6 B5:2 D6:4 B5:4|C#6:4 A5:4 G5:4 E5:4|"
                  "F5:6 A5:2 C6:4 A5:4|B5:4 G5:4 F5:4 D5:4|E5:12 r:4|G5:4 E5:4 C#5:4 r:4",
             second="harmony", ins=dict(lead="flute", second="flute", arp="vibes"),
             bass=["R---5---O---a---", "R---3---5---a---"], pad="x-----x-----x---", arp=["....0.2.....4.2.", "....2.4.....5.4."],
             kit=["K.....K.S..s..K.", "r...r.r.r...r.r."], fill=["K.....K.S..sS.T.", "r...r.r.o......."]),
        dict(chords="Em7|Am7|Dm7|G7|Em7|Am7|Fmaj7|G7",
             lead="B5:2 G5:2 E5:4 r:2 D5:2 E5:4|C6:2 A5:2 G5:2 E5:6 r:4|F5:2 D5:2 F5:2 A5:6 C6:4|B5:6 A5:2 F5:4 D5:4|"
                  "G5:2 B5:4 G5:2 E5:4 r:4|A5:2 C6:4 A5:2 E5:4 r:4|A5:4 G5:2 E5:2 C5:8|D5:4 F5:4 B5:4 r:4",
             second="echo", ins=dict(lead="reed", second="epiano"),
             bass=["R---3---5---a---"], pad=["..x-..x-....x-..", "x-....x-..x-...."], arp=["..............5.", "......5.4.2....."],
             kit=["K..s..K.S..s..K.", "r...r.r.r...r.r."], fill=["K.....S.S..sSTML", "r...r.r........."]),
        dict(PORT_A, second="harmony"),
    ])

STORY_A = dict(
    chords="Dm|Bb|Gm|A|Dm|F|Gm|Asus4 A",
    lead="D5:4 A5:6 G5:2|F5:8 D5:4|A#4:4 D5:4 G5:4|E5:8 C#5:4|D5:4 A5:6 G5:2|A5:8 C6:4|A#5:4 A5:4 G5:4|A5:12",
    second="echo", bass="R-----------", arp=["0.2.4.5.4.2.", "0.1.2.4.2.1."], pad="x-----------", kit=["............"] * 2)
STORY = dict(speed=10, bar=12, loop=0,
    ins=dict(lead="musicbox", second="musicbox", bass="roundbass", pad="strings", arp="pluck"),
    sections=[
        STORY_A,
        dict(chords="Bb|F|Gm|Dm|Bb|Gm|A|Dm",
             lead="D6:8 C6:4|A5:8 F5:4|G5:4 A#5:4 D6:4|A5:12|F5:4 G5:4 A5:4|A#5:8 G5:4|E5:4 F5:2 E5:2 C#5:4|D5:12",
             second="F4:12|C5:8 A4:4|D5:12|F4:4 E4:4 D4:4|D5:12|D5:8 A#4:4|C#5:8 A4:4|A4:12",
             ins=dict(lead="flute", second="horn"), bass="R-------5---", arp=["0.2.4.2.4.2."], pad="x-----------",
             kit=["L...........", "............"]),
        dict(chords="F|C|Dm|Bb|F|C|Gm|A",
             lead="A5:8 G5:4|E5:8 G5:4|F5:4 A5:4 D6:4|A#5:12|C6:8 A5:4|G5:8 E5:4|A#5:4 G5:4 D5:4|C#5:8 E5:4",
             second="harmony", ins=dict(lead="reed", second="strings"), bass=["R---5---O---"],
             arp=["012345432101", "543212345432"], pad="x-----------", kit=["K...........", "r.....r....."]),
        dict(STORY_A, ins=dict(lead="flute", second="bell"), bass="R-------5---"),
    ])

SPACE_A = dict(
    chords="Am|Am|F|G|Am|Am|F|E",
    lead="A4:2 C5:2 E5:2 A5:4 G5:2 E5:2 C5:2|D5:2 E5:4 C5:2 A4:6 r:2|F4:2 A4:2 C5:2 F5:4 E5:2 C5:2 A4:2|G4:2 B4:2 D5:2 G5:6 r:4|"
         "A5:2 G5:2 E5:2 A5:4 C6:2 B5:2 A5:2|E5:4 D5:2 C5:2 E5:8|F5:2 E5:2 C5:2 A4:4 C5:2 F5:4|E5:4 G#5:4 B5:4 G#5:4",
    second="echo", bass=["R.O.R.O.R.O.R.O.", "R.O.R.ORR.O.5.a."],
    arp=["0231023102310231", "4231423142314231"], pad="x---------------",
    kit=["K..KS..K.K..S...", HATS], fill=["K..KS..KSsSsTTML", "h.h.h.h........."])
SPACE = dict(speed=7, loop=1,
    ins=dict(lead="saw", second="saw", bass="synbass", pad="strings", arp="sequence"),
    sections=[
        dict(chords="Am|F|Dm|E", lead=None, second=None, bass=["R.RRO.R.R.RRO.R."], arp=["0231023102310231", "4231423142314231"],
             pad="x---------------", kit=["K...K...K...K...", "h.h.h.h.h.h.h.o."], fill=["K.S.K.S.SSSSSSSS", NONE]),
        SPACE_A,
        dict(chords="Dm|Dm|Am|Am|F|G|E|E",
             lead="D5:2 F5:2 A5:4 D6:4 C6:2 A5:2|F5:4 E5:2 D5:2 A4:8|C5:2 E5:2 A5:4 E5:2 C5:2 A4:4|B4:2 C5:2 D5:2 E5:10|"
                  "F5:2 A5:2 C6:4 A5:2 F5:2 C5:4|G5:2 B5:2 D6:4 B5:2 G5:2 D5:4|E5:2 G#5:2 B5:2 E6:4 D6:2 B5:2 G#5:2|B5:4 G#5:4 E5:8",
             second="harmony", bass=["R.RRO.R.R.RRO.R.", "R.RRO.R.R.5.O.a."], arp=["0123432101234321"], pad="x---..x-..x-....",
             kit=["K..KS..K.K..S..s", HATS16], fill=["K..KS..KSSSSTMLL", "h.h.h.h.o......."]),
        dict(chords="F|G|Am|C|Dm|F|E|E",
             lead="C6:8 A5:8|B5:8 D6:8|C6:6 B5:2 A5:8|G5:12 E5:4|F5:8 A5:4 D6:4|C6:8 A5:8|B5:6 A5:2 G#5:8|E5:4 G#5:4 B5:4 E6:4",
             second="A4:4 C5:4 F5:8|D5:4 G5:4 B5:8|E5:12 C5:4|E5:8 C5:8|A4:8 F5:8|F5:4 A5:4 C5:8|G#5:8 E5:8|B4:8 G#4:8",
             ins=dict(lead="brass", second="horn"), bass=["R--R--R-O--O--R-", "R--R--R-O--O-5a-"],
             arp=["0212431202124312"], pad="x---------------",
             kit=["K.....K.S.....K.", "o...h...h...h..."], fill=["K.....K.S.S.STML", "o...h...h......."]),
        dict(chords="Am|F|Am|F|Dm|G|E|E",
             lead="A4:6 E5:6 D5:2 E5:2|F5:6 E5:2 C5:8|A4:6 E5:6 D5:2 E5:2|A5:12 G5:4|"
                  "F5:6 D5:2 A5:8|G5:4 F5:4 D5:4 B4:4|E5:16|r:8 E5:2 G#5:2 B5:2 D6:2",
             second="echo", ins=dict(lead="horn", second="bell"), bass=["R...R...R...R.O."],
             arp=["0231023102310231", "4231423142314231"], pad="x---------------",
             kit=["K...K...K...K...", "..h...h...h...h."], fill=["K.K.K.K.SSSSSSSS", NONE]),
        dict(SPACE_A, second="harmony", kit=["K..KS..K.K..S..s", HATS16]),
    ])

PIR_A = dict(
    chords="Em|F|Em|F|Dm|C|B|B",
    lead="E5:2 r:2 E5:2 r:2 F5:2 E5:2 B4:4|F5:2 r:2 F5:2 r:2 G5:2 F5:2 C5:4|E5:2 G5:2 B5:4 A5:2 G5:2 E5:4|F5:2 A5:2 C6:4 B5:2 A5:2 G5:2 F5:2|"
         "D5:2 F5:2 A5:2 D6:2 C6:4 A5:4|C5:2 E5:2 G5:2 C6:2 B5:4 G5:4|B4:2 D#5:2 F#5:2 B5:2 A5:2 F#5:2 D#5:4|B5:4 A5:2 G5:2 F#5:4 D#5:4",
    second="harmony", bass=["R.RRR.RRR.RRO.RR", "R.RRR.RRR.RRO.5a"],
    arp=["0202030302020303", "4040303040403030"], pad="x..x..x.........",
    kit=["K.KKS.K.K.KKS.K.", "h.h.h.h.h.h.h.o."], fill=["K.KKS.K.TTMMLLSS", "h.h.h.h........."])
PIRATES = dict(speed=6, loop=1,
    ins=dict(lead="saw", second="saw", bass="growl", pad="stab", arp="sequence"),
    sections=[
        dict(chords="Em|F|Em|F", lead=None, second="r:16|r:16|E4:3 F4:3 E4:2 B4:8|F4:3 G4:3 F4:2 C5:8", ins=dict(second="horn"), mix=dict(second=5),
             bass=["R.RRR.RRR.RRO.RR"], arp=["0202030302020303"], pad="x---------------",
             kit=["K..T..M.K..T..L.", "C...h...h...h..."], fill=["K.S.K.S.SSSSTTML", "h..............."]),
        PIR_A,
        dict(chords="Am|G|F|E|Am|G|F|B",
             lead="A5:4 C6:4 E6:6 D6:2|B5:4 G5:4 D5:8|A5:4 F5:4 C6:6 A5:2|G#5:8 B5:8|"
                  "C6:2 B5:2 A5:4 E6:6 C6:2|D6:4 B5:4 G5:8|F5:2 A5:2 C6:4 F6:4 E6:4|D#6:8 B5:4 F#5:4",
             second="echo", ins=dict(lead="brass", second="brass", pad="strings"), bass=["R.RRO.RRR.RRO.RR", "R.RRO.RRR.RRO.5a"],
             arp=["0123432101234321"], pad="x---------------",
             kit=["K...S..KK...S.K.", HATS16], fill=["K...S..KSSSSTTML", "h.h.h.h........."]),
        dict(chords="Em|F|G|F|Em|F|Dm|B",
             lead="E5:3 F5:3 E5:2 B4:3 C5:3 B4:2|F5:3 G5:3 F5:2 C5:8|G5:3 A5:3 G5:2 D5:3 E5:3 D5:2|F5:3 E5:3 D5:2 C5:8|"
                  "E5:3 F5:3 E5:2 B5:8|A5:3 C6:3 A5:2 F5:8|D5:3 F5:3 A5:2 D6:8|B5:3 A5:3 F#5:2 D#5:8",
             second="harmony", ins=dict(lead="horn", second="horn"), bass=["R--R--R-R--R--R-"],
             arp=["0..2..4.0..2..4."], pad="x..x..x.x..x..x.",
             kit=["K..K..K.S..K..T.", "C..h..h.h..h..h."], fill=["K..K..K.SSTTMMLL", "h..h..h........."]),
        dict(PIR_A, up=1, second="echo", kit=["K.KKS.KKK.KKS.KK", HATS16]),
    ])

PLAN_A = dict(
    chords="Dm|G|Dm|C|F|C|Gm|A",
    lead="D5:2 r:2 F5:2 A5:2 r:2 G5:2 F5:2 E5:2|D5:2 r:2 B4:2 D5:2 G5:4 r:4|A5:2 r:2 A5:2 G5:2 F5:2 E5:2 D5:4|E5:2 G5:2 C6:4 r:2 B5:2 G5:4|"
         "A5:2 r:2 C6:2 A5:2 F5:4 G5:2 A5:2|G5:2 r:2 E5:2 G5:2 C5:4 r:4|D5:2 G5:2 A#5:2 D6:2 C6:2 A#5:2 A5:2 G5:2|A5:4 E5:2 C#5:2 A4:4 r:4",
    second="echo", bass=["R..R..5.O..5..R.", "R..R..5.O.5.3.a."],
    arp=["..0.2.4...2.4.5.", "..4.2.0...4.5.4."], pad="x---------------",
    kit=["K..s..K.S..s..K.", "h.hhh.h.h.hhh.o."], fill=["K..s..K.S.T.M.L.", "h.hhh.h........."])
PLANET = dict(speed=8, loop=0,
    ins=dict(lead="marimba", second="marimba", bass="roundbass", pad="glass", arp="pluck"),
    sections=[
        PLAN_A,
        dict(chords="Bb|F|Gm|Dm|Bb|C|Am|A",
             lead="D5:2 F5:2 A#5:4 r:2 A5:2 F5:4|C6:6 A5:2 F5:4 r:4|A#5:2 A5:2 G5:4 r:2 D5:2 G5:4|F5:6 E5:2 D5:4 r:4|"
                  "D5:2 F5:2 A#5:4 r:2 C6:2 D6:4|E6:6 C6:2 G5:4 r:4|E5:2 A5:2 C6:4 B5:2 A5:2 E5:4|C#5:4 E5:4 A5:4 r:4",
             second="harmony", ins=dict(lead="flute", second="marimba"), bass=["R..R..O.R..R..5.", "R..R..O.R..R..a."],
             arp=["0.2.4.2.0.2.4.2.", "4.2.1.2.4.2.1.2."], pad="x-------x-------",
             kit=["K..K..K.S.....K.", "h.h.h.h.h.h.h.o."], fill=["K..K..K.S.s.TTML", "h.h.h.h........."]),
        dict(chords="Dm|Bb|F|C|Gm|Dm|Bb|A",
             lead=ARK_1 + "|A#4:4 D5:4 G5:8|F5:6 E5:2 D5:8|D5:4 F5:4 A#5:4 G5:4|A5:8 E5:4 C#5:4",
             second="D4:8 F4:8|D4:8 A#4:8|A4:8 C5:8|E5:8 G4:8|G4:8 D5:8|A4:8 F4:8|A#4:16|C#5:8 A4:8",
             ins=dict(lead="reed", second="strings", arp="bell"), bass=["R-----5-O-------"],
             arp=["0...2...4...2...", "..4...2...1...2."], pad="x---------------", kit=["K.......s.......", "r...r...r...r..."],
             fill=["K...K...S.s.TTML", "r...r..........."]),
        dict(PLAN_A, second="harmony", kit=["K..sS.K.K..sS.K.", "h.hhh.h.h.hhh.o."]),
    ])

HARSH_A = dict(
    chords="Em|Em|C|Em|Em|Em|Am|B",
    lead="B4:6 C5:2 B4:8|G4:4 A4:4 B4:8|E5:6 D5:2 C5:4 G4:4|B4:12 r:4|B4:6 C5:2 B4:4 E5:4|F#5:4 G5:4 E5:8|C5:6 B4:2 A4:4 E5:4|D#5:12 r:4",
    second="echo", bass=["R-----R-R---O-R-", "R-----R-R---5-a-"],
    arp=["0...4...2...4...", "....5...4...2..."], pad="x---------------",
    kit=["K..M..L.K..M.LL.", "h...h...h...h.h."], fill=["K..M..L.TTMMLLLL", "h...h..........."])
HARSH = dict(speed=8, loop=0,
    ins=dict(lead="reed", second="horn", bass="growl", pad="glass", arp="bell"),
    sections=[
        HARSH_A,
        dict(chords="C|D|Em|Em|C|D|G|B",
             lead="E5:8 G5:6 E5:2|A5:6 F#5:2 D5:8|G5:4 F#5:2 E5:2 B4:8|r:4 E5:4 G5:4 B5:4|"
                  "C6:6 B5:2 G5:8|A5:6 G5:2 F#5:8|G5:4 B5:4 D6:8|D#6:8 B5:4 F#5:4",
             second="harmony", ins=dict(second="reed", arp="sequence"), bass=["R..RR.R.R..RO.R.", "R..RR.R.R..RO.a."],
             arp=["0.2.4.2.0.2.4.2."], pad="x-------x-------",
             kit=["K..M..K.S..M..L.", "h.h.h.h.h.h.h.h."], fill=["K..M..K.STTMMLLL", "h.h.h.h........."]),
        dict(chords="Em|C|G|D|Em|C|Am|B",
             lead="E5:6 B5:6 A5:2 B5:2|C6:6 B5:2 G5:8|D5:6 G5:6 F#5:2 G5:2|A5:6 F#5:2 D5:8|"
                  "E5:6 B5:6 A5:2 B5:2|C6:4 E6:4 D6:4 C6:4|B5:6 A5:2 C6:4 A5:4|B5:12 r:4",
             second="E4:8 G4:8|G4:8 E5:8|B4:8 D5:8|F#5:8 A4:8|G4:8 E5:8|G5:8 E5:8|C5:8 E5:8|D#5:8 F#5:8",
             ins=dict(lead="brass", pad="strings", arp="sequence"), bass=["R.RRO.R.R.RRO.R.", "R.RRO.R.R.RRO.a."],
             arp=["0231023102310231"], pad="x---------------",
             kit=["K...S..K..K.S...", "h.h.h.h.h.h.h.o."], fill=["K...S..KTTMMLLSS", "h.h.h.h........."]),
        dict(HARSH_A, second="harmony"),
    ])

LOST = dict(speed=11, loop=0,
    ins=dict(lead="horn", second="flute", bass="roundbass", pad="strings", arp="musicbox"),
    sections=[dict(
        chords="Dm|Bb|Gm|A|Dm|Bb|Asus4 A|Dm",
        lead="A5:6 D5:6 E5:2 F5:2|G5:6 F5:2 D5:8|A#4:8 D5:8|C#5:12 r:4|A5:6 D5:6 E5:2 F5:2|A#5:6 A5:2 F5:8|D5:8 C#5:8|D5:12 r:4",
        second="harmony", bass=["R---------------", "R-------5-------"], arp=["....4.......2...", "....2.......4..."],
        pad="x---------------", kit=["L...............", NONE])])

SONGS = dict(Title=TITLE, Map=MAP, Port=PORT, Story=STORY, Space=SPACE, Pirates=PIRATES, Planet=PLANET, Harsh=HARSH, Lost=LOST)
