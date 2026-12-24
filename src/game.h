/* Shared Game State and Constants for Cosmic Arc II (RP6502) */

#ifndef GAME_H
#define GAME_H

#include <stdbool.h>
#include <stdint.h>

/* ------------------------------------------------------------------ */
/* Game Modes                                                         */
/* ------------------------------------------------------------------ */

typedef enum {
    GM_TITLE = 0,
    GM_MAP,        /* Sector View / Star Chart / Close-up Chart */
    GM_PORT,       /* Starport tabbed menu */
    GM_ACHIEVE,    /* 4x4 Achievements screen */
    GM_SPACE,      /* Deep space combat (Ark + Fighter + Pirates) */
    GM_PLANET,     /* Planetary extraction (Shuttle + Beam + Storm) */
    GM_ESCAPEPOD   /* Ark destroyed -> saucer escapes to Sector 1 */
} game_mode_t;

/* ------------------------------------------------------------------ */
/* Galaxy & Economy Constants (matching 7800 Cosmic Arc II)           */
/* ------------------------------------------------------------------ */

#define GX_SECTORS    64
#define GX_GRID_W     12
#define GX_GRID_H     8
#define PT_NPORTS     11
#define PT_NORMAL     12
#define PT_FULL       15
#define PL_POP_MAX    4
#define NUM_SPECIES   6
#define NUM_WORLDS    6
#define PEOPLE        11 /* one a port */

#define GT_EMPTY      0
#define GT_PORT       1
#define GT_PLANET     2
#define GT_NEBULA     3

#define TIER_SAFE     0
#define TIER_CORE     1
#define TIER_MID      2
#define TIER_OUTER    3

#define EN_BASE       100
#define EN_STEP       5
#define EN_TOP        250 /* near a uint8_t's top: add in 16 bits */
#define EN_UPS_MAX    30
#define HULL_COST     500
#define HOLDS_COST    1000
#define CREDITS_START 500
#define RELIC_PAY     5000

/* Encounters: the strongest wave, but always WV_TOP in the last WV_TOPN sectors (DEEP RAID) */
#define WV_MAX        6
#define WV_TOP        7
#define WV_TOPN       3

/* Galaxy generators (voyage_t's galaxy_gen). A saved voyage keeps the one that made it. */
#define GX_GEN_1X     1 /* 1.0's */
#define GX_GEN_2      2 /* 2.0's: the 7800's rules for ports, planets and nebulae */
#define GX_GEN_NEW    GX_GEN_2 /* what a new voyage gets */

/* Achievements */
#define ACH_PAIRS     0
#define ACH_SURVEY    1
#define ACH_ACE       2
#define ACH_CHARTED   3
#define ACH_TYCOON    4
#define ACH_REFIT     5
#define ACH_RELIC     6
#define ACH_UNTOUCHED 7
#define ACH_SWEEP     8
#define ACH_STORMS    9
#define ACH_FARSHORE  10
#define ACH_DEEPRAID  11
#define ACH_MERCHANT  12
#define ACH_BANKER    13
#define ACH_LOADED    14
#define ACH_LIFEBOAT  15
#define ACH_KEEPSAKES 16 /* from here on in ach_more */
#define ACH_THE_ARK   17
#define ACH_COUNT     18

/* ------------------------------------------------------------------ */
/* Persistent Voyage State (saved to SAVE:ca2_s<N>.dat: see save.h)   */
/* New fields go at the end, or old voyages load wrong.               */
/* ------------------------------------------------------------------ */

/* A job for one of the people at the starports (people.h) */
typedef struct {
    uint8_t  st;      /* JOB_*; 0 for none */
    uint8_t  who;     /* whose. This and pay stay after it, for the news */
    uint16_t due;     /* the last stardate for it */
    uint8_t  time;    /* stardates given */
    uint16_t pay;
    uint8_t  dst;     /* the sector it ends in */
    uint8_t  size;    /* a parcel's holds */
    uint8_t  want[5]; /* creatures, by kind */
} job_t;

typedef struct {
    uint32_t magic;       /* 1.0's mark, 'CA2S'. Unused: save.c has its own header */
    uint32_t seed;        /* Galaxy RNG seed */
    uint8_t  sector;      /* Current sector 0..63 (displayed 1..64) */
    uint16_t stardate;    /* Turns / jumps elapsed */
    uint32_t credits;     /* Credits aboard Ark */
    uint32_t bank;        /* Credits in Safe Space bank (survives loss) */
    uint8_t  energy;      /* Current Ark energy (0..hull_max) */
    uint8_t  u_hull;      /* Hull upgrades 0..30 (+5 max energy each) */
    uint8_t  u_holds;     /* Hold upgrades 0..2 (10, 15, 20 holds) */
    uint8_t  ore;         /* Fuel Ore in holds */
    uint8_t  org;         /* Organics in holds */
    uint8_t  eqp;         /* Equipment in holds */
    uint8_t  stasis[NUM_SPECIES]; /* Unsold creatures in holds */
    uint8_t  keep[NUM_SPECIES];   /* Kept specimens in Ark bays (0..2 each) */
    uint8_t  port_stock[PT_NPORTS][3]; /* Stock per port per commodity (0..15) */
    uint8_t  port_glut[PT_NPORTS];     /* Unused since version 5: bio_glut */
    uint8_t  planet_miss[GX_SECTORS];  /* Creatures depleted from each planet */
    uint8_t  visited[GX_SECTORS];      /* Bit 0: visited, Bit 1: seen */
    uint16_t ach_bits;    /* 16 achievement flags */
    uint16_t kills;       /* Pirates destroyed */
    uint8_t  storms;      /* Storm rocks shot down */
    uint8_t  sold_goods;  /* Goods sold at ports (clamped 255) */
    uint8_t  relic_sec;   /* Sector holding the Relic */
    uint8_t  relic_state; /* 0=on planet, 1=aboard Ark, 2=sold, or lit at the end */
    uint8_t  tick_port;   /* Jump counter for port restock */
    uint8_t  tick_planet; /* Jump counter for planet repop */
    /* 1.0's voyages end here */
    uint8_t  galaxy_gen;  /* GX_GEN_*: which generator made the galaxy */
    /* Version 3 */
    uint8_t  stand[PEOPLE];   /* standing with each person, 0-30 */
    job_t    job;         /* the one in hand */
    uint16_t shut_era;    /* the era (ten stardates) that shut is of */
    uint16_t shut;        /* who has no more work in it: a bit each */
    uint8_t  ask[6];      /* the kinds each person who wants creatures last asked for */
    uint16_t ask_day;     /* the stardate of the last such offer, */
    uint8_t  ask_prev;    /*   and what that person had asked for before it */
    uint16_t thief_era;   /* of Lady Zill's last theft */
    uint16_t keepsakes;   /* a bit for each person's */
    uint8_t  ach_more;    /* achievements from the 17th on */
    /* Version 4 */
    uint8_t  story;       /* the step it's at (story.h) */
    uint8_t  relic_buyer; /* BUYER_*: who had the Relic, once relic_state is 2 */
    /* Version 5 */
    uint8_t  bio_glut[PT_NPORTS][NUM_SPECIES]; /* each kind of creature sold at each port lately */
} voyage_t;

/* Rebuilt from voyage.seed on New Game / Continue */
typedef struct {
    uint8_t warp[GX_SECTORS];   /* 8-bit compass mask (bit 0=N, clockwise) */
    uint8_t cell[GX_SECTORS];   /* row * 16 + col */
    uint8_t info[GX_SECTORS];   /* bits 0-1: type, 2-4: class/world, 5: easier, 6-7: tier */
    uint8_t danger[GX_SECTORS]; /* Jumps back to safe space (encounter wave strength) */
    uint8_t port_sec[PT_NPORTS];/* Sector index of each port 0..10. Not in order */
    uint8_t blink;              /* Which level 4-5 planets have a SKITTER: see galaxy_has_blinker() */
} galaxy_t;

extern game_mode_t g_mode;
extern voyage_t    g_voy;
extern galaxy_t    g_gx;
extern uint8_t     g_frame;
extern uint8_t     g_arena[256]; /* Shared scratch/entity arena for space & planet */
extern uint8_t     g_save_slot;
extern uint8_t     g_pending_ach; /* 0xFF if none, else newly earned ach id */
extern volatile uint16_t lag_frames;

/* Helpers */
uint8_t  voy_hull_max(void);
uint8_t  voy_holds_max(void);
uint8_t  voy_holds_used(void);
bool     voy_has_hold_room(void);
void     ach_set(uint8_t id);
bool     ach_has(uint8_t id);
uint8_t  ach_count(void);
void     ach_check_all(void);

extern const char *const WORLD_NAMES[NUM_WORLDS];
extern const char *const SPECIES_NAMES[NUM_SPECIES];

#endif /* GAME_H */
