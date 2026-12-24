/* The TALK tab, in the starport's overlay: the 7800's talk.asm, words.asm and jobs.asm.
 *
 * An offer is worked out from the galaxy's seed, the person and the stardate, not from
 * rng_u8(): asking again, or loading the voyage, gives the same one, and coming back some
 * warps later another. */
#include <fcntl.h>
#include <rp6502.h>
#include <string.h>
#include <unistd.h>
#include "galaxy.h"
#include "math_fixed.h"
#include "overlay.h"
#include "people.h"
#include "port.h"
#include "sfx.h"
#include "story.h"
#include "talk.h"
#include "video.h"

#pragma clang section text=".ovlD.text" rodata=".ovlD.rodata"

#ifndef SEEK_SET
#define SEEK_SET 0
#endif

#define KINDS 5       /* a job never asks for SKITTERs */
#define NEAR  8       /* an ordinary job's farthest port or planet, in warps */
#define NO_WAY 0xFFu

/* The person's words, as tools/people.py writes them after the portrait */
typedef struct {
    char title[27], favour[31], keepsake[39];
    char says[2][39]; /* in the file, two lines for each level */
} words_t;
#define FACE_SIZE (sizeof(palette256_t) + FACE_BYTES)
#define TEXT_SIZE offsetof(words_t, says)
_Static_assert(PERSON_SIZE == FACE_SIZE + TEXT_SIZE + 4 * 78, "talk.c and tools/people.py differ");

/* g_arena: the search for ways, while an offer's worked out */
#define sec_at (g_arena)       /* [128] the sector in each cell of the grid */
#define dist   (g_arena + 128) /* [64] warps from where the search began */
#define queue  (g_arena + 192) /* [64] */
static words_t words; /* kept, so that a redraw reads no file */
static uint8_t words_who = WHO_NOBODY, words_level;

static enum { PG_TALK, PG_NEWS, PG_GIFT, PG_STORY } page;
static enum { EV_PARCEL, EV_SPEC, EV_GAVE_UP, EV_AMENDS } event;
static uint8_t gift;       /* with the keepsake: 1 a hull upgrade, 2 credits */
bool talk_turned, talk_paged;
static bool    sure;       /* asked whether to give the job up */
static uint8_t who, level; /* the person here */
static job_t   offer;

/* ------------------------------------------------------------------ */
/* The offer                                                          */
/* ------------------------------------------------------------------ */

static uint16_t dice;

static uint8_t roll(uint8_t n) /* 0 to n - 1 */
{
    for (uint8_t i = 0; i < 8; i++) {
        bool c = dice & 1u;
        dice >>= 1;
        if (c) dice ^= 0xB400u;
    }
    return (uint8_t)(((dice & 0xFFu) * n) >> 8);
}

/* The warps from a sector to every other, into dist */
static void __attribute__((noinline)) find_ways(uint8_t from)
{
    memset(dist, NO_WAY, GX_SECTORS);
    dist[from] = 0;
    queue[0] = from;
    uint8_t head = 0, tail = 1;
    while (head != tail) {
        uint8_t s = queue[head++];
        uint8_t w = g_gx.warp[s];
        for (uint8_t d = 0; d < 8; d++, w >>= 1) {
            if (!(w & 1u)) continue;
            uint8_t cell = (uint8_t)(g_gx.cell[s] + gdy[d] * 16 + gdx[d]);
            uint8_t to = (cell < 128) ? sec_at[cell] : NO_WAY;
            if (to != NO_WAY && dist[to] == NO_WAY) {
                dist[to] = (uint8_t)(dist[s] + 1u);
                queue[tail++] = to;
            }
        }
    }
}

static uint8_t port_of(uint8_t person)
{
    uint8_t s = 0;
    while (sec_type(s) != GT_PORT || person--)
        s++;
    return s;
}

/* Half as much again from the evil, a quarter more from a friend */
static void set_pay(uint16_t pay)
{
    static const uint8_t side[PEOPLE] = PERSON_SIDES_INIT;
    if (side[who] == 2) pay += pay / 2u;
    if (level == LV_FRIEND) pay += pay / 4u;
    offer.pay = pay;
}

/* The first person from p on, round among those from lo up, whose port is so many warps away */
static uint8_t port_within(uint8_t p, uint8_t lo, uint8_t min, uint8_t max)
{
    for (uint8_t n = lo; n < PEOPLE; n++) {
        uint8_t d = dist[port_of(p)];
        if (d >= min && d <= max) return p;
        if (++p == PEOPLE) p = lo;
    }
    return WHO_NOBODY;
}

static void offer_parcel(void)
{
    bool hard = offer.st & JOB_HARD;
    uint8_t p;
    if (hard) {
        p = port_within((uint8_t)(8 + roll(3)), 8, 1, NO_WAY - 1); /* the outer rim's three */
    } else {
        uint8_t from = roll(PEOPLE);
        p = port_within(from, 0, 2, NEAR);
        if (p == WHO_NOBODY) p = port_within(from, 0, 1, NO_WAY - 1);
    }
    if (p == WHO_NOBODY) {
        offer.st = 0;
        return;
    }
    offer.st |= JOB_PARCEL;
    offer.dst = port_of(p);
    uint8_t d = dist[offer.dst];
    offer.time = (uint8_t)(2 * d + 4 + (trusts(WHO_PELL) ? 3 : 0));
    offer.size = hard ? 4 : (uint8_t)(2 + roll(2));
    set_pay((uint16_t)(50u + 40u * d + 30u * offer.size));
}

static uint8_t kind_dist[KINDS], kind_sec[KINDS]; /* the nearest planet with each kind */

/* From kind k on, round, the first that is near enough and not in skip */
static uint8_t near_kind(uint8_t k, uint8_t skip)
{
    for (uint8_t pass = 0; pass < 4; pass++) {
        for (uint8_t n = 0; n < KINDS; n++) {
            if (kind_dist[k] <= ((pass & 1u) ? NO_WAY - 1 : NEAR) && !(skip & (1u << k)))
                return k;
            if (++k == KINDS) k = 0;
        }
        if (pass == 1) skip = 0;
    }
    return KINDS;
}

static uint8_t tier_here(void)
{
    return sec_tier(g_voy.sector);
}

static void offer_specimens(void)
{
    static const uint8_t slots[PEOPLE] = { 0, 0, 0, 1, 0, 0, 2, 0, 3, 4, 5 };

    memset(kind_dist, NO_WAY, sizeof(kind_dist));
    for (uint8_t s = 0; s < GX_SECTORS; s++) {
        if (sec_type(s) != GT_PLANET) continue;
        uint8_t k = level_kinds[galaxy_planet_level(s) - 1];
        for (uint8_t n = 0; n < 3 && k < KINDS; n++, k++) {
            if (dist[s] < kind_dist[k]) {
                kind_dist[k] = dist[s];
                kind_sec[k] = s;
            }
        }
    }

    /* At least one kind that wasn't in what they asked for last time (on this visit, the
     * time before): a job can't be seen, fetched for, and then taken. */
    uint8_t *asked = &g_voy.ask[slots[who]];
    if (g_voy.ask_day != g_voy.stardate) {
        g_voy.ask_day = g_voy.stardate;
        g_voy.ask_prev = *asked;
    }
    uint8_t skip = g_voy.ask_prev;

    if (offer.st & JOB_HARD) {
        uint8_t out = (uint8_t)(1 + roll(4)); /* three of the four rarer kinds */
        if ((0x1Eu ^ (1u << out)) == skip && --out == 0)
            out = 4;
        for (uint8_t k = 1; k < KINDS; k++) {
            if (k == out) continue;
            if (kind_dist[k] == NO_WAY) goto none;
            offer.want[k] = 1;
        }
    } else if (offer.st & JOB_FREE) {
        uint8_t k = near_kind(roll(3), skip);
        if (k == KINDS) goto none;
        offer.want[k] = 2;
    } else {
        uint8_t k = near_kind(roll(KINDS), skip);
        if (k == KINDS) goto none;
        uint8_t n = (uint8_t)(2 + roll(2));
        if (roll(2)) { /* one of these, the rest of another */
            offer.want[k] = 1;
            n--;
            k = near_kind((uint8_t)((k + 1) % KINDS), 0);
        }
        offer.want[k] += n;
    }

    /* Twice the longest way there and back, and four stardates a creature; twice their bounties */
    offer.st |= JOB_SPEC;
    offer.dst = g_voy.sector;
    uint8_t way = 0, count = 0;
    uint16_t pay = 0;
    *asked = 0;
    for (uint8_t k = 0; k < KINDS; k++) {
        uint8_t n = offer.want[k];
        if (!n) continue;
        *asked |= (uint8_t)(1u << k);
        count += n;
        pay += (uint16_t)((30u + 8u * k) * (2u + tier_here()) * n);
        find_ways(kind_sec[k]);
        if (dist[g_voy.sector] == NO_WAY) goto none;
        uint8_t w = (uint8_t)(kind_dist[k] + dist[g_voy.sector]);
        if (w > way) way = w;
    }
    offer.time = (uint8_t)(10 + 4 * count + 2 * way);
    set_pay(pay);
    return;
none:
    memset(&offer, 0, sizeof(offer));
}

/* Someone in POOR standing asks a free job: one of two that suit them */
static void offer_amends(void)
{
    static const uint8_t suits[2][PEOPLE] = {
        { JOB_PARCEL, JOB_PARCEL, JOB_SPEC, JOB_SPEC, JOB_PARCEL, JOB_PARCEL, JOB_SPEC, JOB_PARCEL,
          JOB_SPEC, JOB_HUNT, JOB_SPEC },
        { JOB_GIVE, JOB_GIVE, JOB_GIVE, JOB_GIVE, JOB_HUNT, JOB_GIVE, JOB_GIVE, JOB_HUNT,
          JOB_GIVE, JOB_GIVE, JOB_HUNT }
    };
    static const uint8_t pirates[4] = { 5, 6, 8, 9 };
    static const uint16_t credits[4] = { 1000, 1500, 2000, 3000 };
    uint8_t kind = suits[roll(2)][who];
    offer.st = JOB_FREE;
    if (kind == JOB_HUNT) {
        offer.st |= JOB_HUNT;
        offer.dst = g_voy.sector;
        offer.time = pirates[tier_here()];
        return;
    }
    if (kind == JOB_PARCEL) offer_parcel();
    if (kind == JOB_SPEC) offer_specimens();
    offer.pay = 0;
    if (kind == JOB_GIVE || !offer.st) { /* or nowhere to go for the other */
        offer.st = JOB_FREE | JOB_GIVE;
        offer.pay = credits[tier_here()];
    }
    offer.who = who;
}

static bool shut(void)
{
    return g_voy.shut_era == era() && (g_voy.shut & (1u << who));
}

static void make_offer(void)
{
    enum { ANY = 0 };
    static const uint8_t gives[PEOPLE] = {
        JOB_PARCEL, JOB_PARCEL, JOB_SPEC, JOB_SPEC, JOB_PARCEL, JOB_PARCEL, ANY, JOB_PARCEL,
        JOB_SPEC, ANY, JOB_SPEC
    };
    memset(&offer, 0, sizeof(offer));
    offer.who = who;
    level = person_level(who);
    if (level != LV_POOR && shut())
        return;

    const uint8_t *seed = (const uint8_t *)&g_voy.seed;
    dice = (uint16_t)((g_voy.stardate * 2049u) ^ ((uint16_t)seed[2] << 8) ^ ((uint16_t)seed[3] << 8)
                      ^ (uint8_t)(who * 18u + 2u) ^ seed[1]);
    if (!dice) dice = 1;
    roll(1);
    roll(1);

    memset(sec_at, NO_WAY, 128);
    for (uint8_t s = 0; s < GX_SECTORS; s++)
        sec_at[g_gx.cell[s]] = s;
    find_ways(g_voy.sector);

    if (level == LV_POOR) {
        offer_amends();
        return;
    }
    if (roll(4) && level >= LV_TRUSTED)
        offer.st = JOB_HARD;
    uint8_t kind = gives[who];
    if (kind == ANY) kind = (uint8_t)(JOB_SPEC + roll(2));
    if (kind == JOB_PARCEL) offer_parcel();
    else offer_specimens();
}

/* ------------------------------------------------------------------ */
/* Jobs done                                                          */
/* ------------------------------------------------------------------ */

/* The job's done; a parcel's receiver thinks 1 better of the player. */
static void job_done(uint8_t receiver)
{
    static const uint8_t opposite[PEOPLE] = {
        WHO_NOBODY, WHO_KESH, WHO_ZILL, WHO_QUILL, WHO_NOBODY, WHO_NOBODY, WHO_DUVAL, WHO_PELL,
        WHO_ANSEL, WHO_ADAIR, WHO_MARROW
    };
    const job_t *j = &g_voy.job;
    bool hard = j->st & JOB_HARD;
    news_n = 0;
    page = PG_NEWS;
    if (j->st & JOB_FREE) {
        event = EV_AMENDS;
        stand_move(j->who, (int8_t)(STAND_NEW - g_voy.stand[j->who])); /* only back to a stranger's */
        if (receiver != WHO_NOBODY) stand_move(receiver, 1);
    } else {
        event = (receiver == WHO_NOBODY) ? EV_SPEC : EV_PARCEL;
        g_voy.credits += j->pay;
        stand_move(j->who, hard ? 3 : 2);
        uint8_t opp = opposite[j->who];
        int8_t down = hard ? -2 : -1;
        if (receiver != WHO_NOBODY && receiver == opp) down++;
        else if (receiver != WHO_NOBODY) stand_move(receiver, 1);
        if (opp != WHO_NOBODY && down) stand_move(opp, down);
    }
    job_end();
    make_offer(); /* none, if it was theirs; amends, if they're now in a temper */
    ach_check_all();
    port_save_soon();
    sfx_play(SFX_FANFARE, SFX_PRI_TOP);
}

static bool ready(void)
{
    uint8_t of;
    return g_voy.job.st && job_kind() != JOB_PARCEL && g_voy.job.who == who && job_count(&of) == of;
}

/* Before any talk of work: the story, and then a friend's keepsake, given once. Three come
 * with a hull upgrade. */
static void check_more(void)
{
    uint16_t bit = (uint16_t)(1u << who);
    if (page != PG_TALK)
        return;
    if (story_check(who)) {
        page = PG_STORY;
        return;
    }
    if (person_level(who) != LV_FRIEND || (g_voy.keepsakes & bit))
        return;
    g_voy.keepsakes |= bit;
    page = PG_GIFT;
    gift = 0;
    if (who == WHO_SIX || who == WHO_KESH || who == WHO_ADAIR) {
        if (g_voy.u_hull < EN_UPS_MAX) {
            g_voy.u_hull++;
            g_voy.energy += EN_STEP;
            gift = 1;
        } else {
            g_voy.credits += HULL_COST;
            gift = 2;
        }
    }
    sfx_play(SFX_FANFARE, SFX_PRI_TOP);
    ach_check_all();
    port_save_soon();
}

/* ------------------------------------------------------------------ */
/* The screen                                                         */
/* ------------------------------------------------------------------ */

static int people_fd = -1;

static void read_face(void)
{
    if (people_fd < 0)
        people_fd = open("ROM:people.bin", O_RDONLY);
    lseek(people_fd, (long)who * PERSON_SIZE, SEEK_SET);
    read_xram(XRAM_FACE_PAL, FACE_SIZE, people_fd);
}

/* The words for the level they are at now */
static void read_words(void)
{
    if (words_who == who && words_level == level)
        return;
    words_who = who;
    words_level = level;
    long at = (long)who * PERSON_SIZE + FACE_SIZE;
    lseek(people_fd, at, SEEK_SET);
    read(people_fd, &words, TEXT_SIZE);
    lseek(people_fd, at + TEXT_SIZE + level * sizeof(words.says), SEEK_SET);
    read(people_fd, words.says, sizeof(words.says));
}

bool talk_dock(void)
{
    who = person_at(g_voy.sector);
    page = PG_TALK;
    sure = false;
    if (job_kind() == JOB_PARCEL && g_voy.job.dst == g_voy.sector)
        job_done(who);
    else
        make_offer();
    read_face();
    return page == PG_NEWS;
}

void talk_open(void)
{
    sure = false;
    story_open();
    check_more();
}

void talk_moved(void)
{
    sure = false;
    story_moved();
}

bool talk_modal(void)
{
    return page == PG_STORY && story_modal();
}

void talk_papers(void)
{
    page = PG_STORY;
    story_papers();
}

/* Someone else's portrait, or back to the one whose port it is */
static void turn_to(uint8_t person)
{
    if (person != who) {
        who = person;
        read_face();
    }
}

void talk_cast(void)
{
    page = PG_STORY;
    story_cast();
    turn_to(story_who(who));
}

void talk_home(void)
{
    page = PG_TALK;
    turn_to(person_at(g_voy.sector));
}

enum { DO_NOTHING, DO_GO_ON, DO_TAKE, DO_GIVE, DO_HAND_OVER, DO_GIVE_UP, DO_STORY };

/* What line idx does, if there is one */
static uint8_t line_does(uint8_t idx)
{
    if (page == PG_STORY)
        return idx < story_lines() ? DO_STORY : DO_NOTHING;
    if (page != PG_TALK)
        return idx ? DO_NOTHING : DO_GO_ON;
    if (!g_voy.job.st) {
        if (idx || !offer.st) return DO_NOTHING;
        return ((offer.st & JOB_KIND) == JOB_GIVE) ? DO_GIVE : DO_TAKE;
    }
    if (ready()) {
        if (!idx) return DO_HAND_OVER;
        idx--;
    }
    return idx ? DO_NOTHING : DO_GIVE_UP;
}

uint8_t talk_lines(void)
{
    uint8_t n = 0;
    while (line_does(n)) n++;
    return n;
}

/* Text one piece after another */
static uint8_t cx, cy;

static void say(const char *s, uint8_t fg)
{
    txt_str(cx, cy, s, fg, C_PANEL);
    cx += (uint8_t)strlen(s);
}

static void say_num(uint16_t v, uint8_t width)
{
    txt_num(cx, cy, v, width, C_WHITE, C_PANEL);
    cx += width;
}

static void at(uint8_t row)
{
    cx = 1;
    cy = row;
}

static void say_level(uint8_t person)
{
    static const char names[4][9] = { "POOR", "STRANGER", "TRUSTED", "FRIEND" };
    static const uint8_t ink[4] = { C_RED, C_WHITE, C_CYAN, C_GREEN };
    uint8_t lv = person_level(person);
    say(names[lv], ink[lv]);
}

/* What the job is, with pictures of the creatures it asks for */
static void draw_task(const job_t *j)
{
    at(16);
    switch (j->st & JOB_KIND) {
    case JOB_PARCEL:
        say(T("PARCEL TO SEC "), C_CYAN);
        say_num(j->dst + 1u, 2);
        say(T(", "), C_WHITE);
        say(PERSON_NAMES[person_at(j->dst)], C_WHITE);
        break;
    case JOB_HUNT:
        say(T("DESTROY "), C_CYAN);
        say_num(j->time, 1);
        say(T(" PIRATES"), C_CYAN);
        break;
    case JOB_GIVE:
        say(T("DONATE $"), C_CYAN);
        say_num(j->pay, 4);
        break;
    default: {
        uint8_t n = 0, x = 40; /* the pictures: at the right, in the names' order */
        for (uint8_t k = 0; k < KINDS; k++)
            if (j->want[k]) x -= 3;
        say(T("WANTED: "), C_CYAN);
        for (uint8_t k = 0; k < KINDS; k++) {
            uint8_t w = j->want[k];
            if (!w) continue;
            if (n) say(T(", "), C_WHITE);
            say_num(w, 1);
            say(T(" "), C_WHITE);
            say(SPECIES_NAMES[k], C_WHITE);
            if (w > 1) say(T("S"), C_WHITE);
            /* a window in the panel, for the sprite behind it */
            txt_fill(x, 17, 2, C_TRANS);
            txt_fill(x, 18, 2, C_TRANS);
            spr_place((uint8_t)(1 + n), (uint16_t)(XRAM_IMG_CREATURES + (k * 2u) * CREATURES_FRAME_BYTES),
                      PAL_CREATURES, MODE5_SIZE(CREATURES_W, CREATURES_H), MODE5_4BPP,
                      (int16_t)(x * 8 + 2), 17 * 8 + 2);
            x += 3;
            n++;
        }
    }
    }
}

static void say_by(uint16_t day)
{
    say(T("BY "), C_CYAN);
    say_num(day, 4);
}

static void draw_job(void)
{
    const job_t *j = &g_voy.job;
    if (j->st) {
        draw_task(j);
        at(17);
        say(T("FOR "), C_CYAN);
        say(PERSON_NAMES[j->who], C_WHITE);
        say(T("  "), C_WHITE);
        if (job_kind() != JOB_PARCEL) {
            uint8_t of, have = job_count(&of);
            say_num(have, 1);
            say(T("/"), C_WHITE);
            say_num(of, 1);
            say(T("  "), C_WHITE);
        }
        if (j->st & JOB_FREE) say(T("AMENDS"), C_CYAN);
        else say_by(j->due);
    } else if (offer.st) {
        j = &offer;
        draw_task(j);
        at(17);
        if (j->st & JOB_FREE) {
            say(T("TO MAKE AMENDS"), C_GOLD);
        } else {
            say_by(g_voy.stardate + j->time);
            say(T("  PAYS $"), C_CYAN);
            say_num(j->pay, 4);
        }
        if ((j->st & JOB_KIND) == JOB_PARCEL) {
            say(T("  "), C_WHITE);
            say_num(j->size, 1);
            say(T(" HOLDS"), C_CYAN);
        }
        if (j->st & JOB_HARD) say(T("  HARD"), C_GOLD);
    } else {
        at(16);
        say(T("NO WORK NOW. ASK AGAIN ON "), C_CYAN);
        say_num(era() * 10u + 10u, 4);
    }
}

static void draw_news(void)
{
    static const char what[4][25] = {
        "PARCEL DELIVERED. PAID $", "HANDED OVER. PAID $", "JOB GIVEN UP", "AMENDS MADE"
    };
    at(13);
    say(what[event], C_GOLD);
    if (event <= EV_SPEC) say_num(g_voy.job.pay, 4);
    for (uint8_t i = 0; i < news_n; i++) {
        at((uint8_t)(14 + i));
        say(PERSON_NAMES[news_who[i]], C_WHITE);
        say(news_up[i] ? T(" STANDING UP: ") : T(" STANDING DOWN: "), news_up[i] ? C_GREEN : C_RED);
        say_level(news_who[i]);
    }
}

static void draw_gift(void)
{
    uint8_t n = 0;
    for (uint16_t k = g_voy.keepsakes; k; k >>= 1)
        n += k & 1u;
    txt_str(1, 13, T("A KEEPSAKE, FROM A FRIEND:"), C_GOLD, C_PANEL);
    txt_str(1, 14, words.keepsake, C_WHITE, C_PANEL);
    if (gift) txt_str(1, 15, gift == 1 ? T("... AND A HULL UPGRADE") : T("... AND $500"), C_WHITE, C_PANEL);
    at(17);
    say(T("KEEPSAKES "), C_CYAN);
    say_num(n, 2);
    say(T("/11"), C_CYAN);
}

/* In the box port.c has drawn: rows 5-21, columns 1-38 */
void talk_draw(void)
{
    level = person_level(who);
    read_words();

    for (uint8_t r = 5; r < 5 + FACE_H / 8; r++)
        txt_fill(1, r, FACE_W / 8, C_TRANS);
    mode5_csprite_t *s = &spr[0];
    spr_place(0, XRAM_FACE, PAL_HUD, MODE5_SIZE(FACE_W, FACE_H), MODE5_8BPP, 8, 5 * 8);
    s->palette_ptr = XRAM_FACE_PAL;

    txt_str(9, 5, PERSON_NAMES[who], C_GOLD, C_PANEL);
    txt_str(9, 6, words.title, C_GREY, C_PANEL);
    cx = 9;
    cy = 8;
    say(T("STANDING  "), C_CYAN);
    say_level(who);
    if (trusts(who)) txt_str(9, 10, words.favour, C_GOLD, C_PANEL);

    if (page == PG_NEWS) {
        draw_news();
    } else if (page == PG_STORY) {
        story_draw(who);
    } else if (page == PG_GIFT) {
        draw_gift();
    } else {
        txt_str(1, 13, words.says[0], C_WHITE, C_PANEL);
        txt_str(1, 14, words.says[1], C_WHITE, C_PANEL);
        draw_job();
    }
}

/* The story's words, and the empty lines under them for port.c to draw */
void talk_draw_page(void)
{
    for (uint8_t r = 13; r < 21; r++)
        txt_fill(1, r, 38, C_PANEL);
    story_draw(who);
}

void talk_draw_row(uint8_t idx, bool sel)
{
    static const char does[][16] = {
        "", "GO ON", "TAKE THE JOB", "DONATE", "HAND OVER", "GIVE UP THE JOB", ""
    };
    uint8_t what = line_does(idx), row = (uint8_t)((talk_lines() > 2 ? 18 : 19) + idx), bg = sel ? C_FRAME : C_PANEL;
    const char *s = does[what];
    if (what == DO_HAND_OVER && job_kind() == JOB_HUNT) s = T("REPORT");
    if (what == DO_GIVE_UP && sure)
        s = (g_voy.job.st & JOB_FREE) ? T("SURE? IT COSTS NOTHING.  A:YES") : T("SURE? STANDING GOES DOWN.  A:YES");
    bool asks = sure && what == DO_GIVE_UP;
    if (what == DO_STORY) {
        s = story_line(idx);
        asks = story_asks(idx);
    }
    txt_fill(1, row, 38, bg);
    if (sel) txt_str(1, row, T(">"), C_GOLD, bg);
    txt_str(2, row, s, asks ? C_RED : (what == DO_GIVE_UP ? C_GREY : C_GREEN), bg);
}

const char *talk_act(uint8_t idx)
{
    talk_paged = false;
    switch (line_does(idx)) {
    case DO_GO_ON:
        page = PG_TALK;
        sfx_play(SFX_BLIP, SFX_PRI_LOW);
        check_more();
        break;
    case DO_STORY: {
        const char *msg = NULL;
        uint8_t was = who;
        if (story_act(idx, &msg)) {
            page = PG_TALK;
            talk_turned = true;
            if (story_then == THEN_NOTHING) check_more();
        } else {
            if (story_modal()) turn_to(story_who(who));
            talk_paged = (who == was);
        }
        return msg;
    }
    case DO_TAKE:
        if (voy_holds_used() + offer.size > voy_holds_max()) {
            sfx_play(SFX_DENY, SFX_PRI_LOW);
            return T("NOT ENOUGH ROOM IN THE HOLDS");
        }
        g_voy.job = offer;
        g_voy.job.due = (job_kind() == JOB_HUNT) ? g_voy.kills : g_voy.stardate + offer.time;
        ach_check_all();
        port_save_soon();
        sfx_play(SFX_TRADE, SFX_PRI_EVENT);
        return T("JOB TAKEN");
    case DO_GIVE:
        if (g_voy.credits < offer.pay) {
            sfx_play(SFX_DENY, SFX_PRI_LOW);
            return T("NOT ENOUGH CREDITS");
        }
        g_voy.credits -= offer.pay;
        g_voy.job = offer;
        job_done(WHO_NOBODY);
        break;
    case DO_HAND_OVER:
        if (job_kind() == JOB_SPEC)
            for (uint8_t k = 0; k < KINDS; k++)
                g_voy.stasis[k] -= g_voy.job.want[k];
        job_done(WHO_NOBODY);
        break;
    case DO_GIVE_UP:
        if (!sure) {
            sure = true;
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            break;
        }
        sure = false;
        sfx_play(SFX_DENY, SFX_PRI_LOW);
        job_fail(-2);
        make_offer();
        port_save_soon();
        event = EV_GAVE_UP;
        page = PG_NEWS;
        break;
    }
    return NULL;
}

/* One time in five, and once an era at most, something's gone: a creature the job doesn't need,
 * or a tenth of the credits aboard. Never the bank's, a kept one, the relic, a parcel or a SKITTER. */
void talk_thief(void)
{
    if (who != WHO_ZILL || g_voy.thief_era == era() || rng_u8() >= 51)
        return;
    thief_kind = NUM_SPECIES;
    if (rng_u8() & 1u) {
        uint8_t k = (uint8_t)(rng_u8() % KINDS);
        for (uint8_t n = 0; n < KINDS && thief_kind == NUM_SPECIES; n++) {
            uint8_t need = (job_kind() == JOB_SPEC) ? g_voy.job.want[k] : 0;
            if (g_voy.stasis[k] > need) {
                g_voy.stasis[k]--;
                thief_kind = k;
            }
            if (++k == KINDS) k = 0;
        }
    }
    if (thief_kind == NUM_SPECIES) {
        uint32_t c = g_voy.credits / 10u;
        thief_credits = (c > 500u) ? 500u : (uint16_t)c;
        if (!thief_credits) return;
        g_voy.credits -= thief_credits;
    }
    g_voy.thief_era = era();
    map_say = SAY_THIEF;
}
