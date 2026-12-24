/* The map: sector view, star chart, close-up chart, and warping. An overlay, shared with achieve.c. */
#include "achieve.h"
#include "galaxy.h"
#include "game.h"
#include "input.h"
#include "music.h"
#include "overlay.h"
#include "people.h"
#include "save.h"
#include "sfx.h"
#include "video.h"

#pragma clang section text=".ovlM.text" rodata=".ovlM.rodata"

static const char dir_lbl[8][3] = { "N ", "NE", "E ", "SE", "S ", "SW", "W ", "NW" };
static const char tier_lbl[4][11] = { "SAFE SPACE", "CORE", "MID-RIM", "OUTER RIM" };
static const uint8_t tier_col[4] = { C_GREEN, C_CYAN, C_GOLD, C_RED };

/* Map view state */
#define MV_SECTOR  0
#define MV_CHART   1
#define MV_CLOSEUP 2

static uint8_t mv_mode = MV_SECTOR;
static uint8_t mv_sel = 0;
static uint8_t mv_nitems = 0;
static uint8_t mv_items[12]; /* 0..63=warp to sec, 0x80=land, 0x81=dock, 0x82=save */
static uint8_t mv_item_dir[12];
static uint8_t chart_cx = 5, chart_cy = 3;
static bool mv_confirm_exit = false;

static void galaxy_step_turn(void)
{
    g_voy.stardate++;
    if (g_voy.job.st && !(g_voy.job.st & JOB_FREE) && g_voy.stardate > g_voy.job.due) {
        job_fail(-4);
        map_say = SAY_LATE;
    }
    /* Port stock steps back toward normal every jump */
    for (uint8_t p = 0; p < PT_NPORTS; p++) {
        uint8_t cls = sec_sub(g_gx.port_sec[p]);
        for (uint8_t c = 0; c < 3; c++) {
            if (cls & (1u << c)) {
                if (g_voy.port_stock[p][c] < PT_NORMAL) g_voy.port_stock[p][c]++;
            } else {
                if (g_voy.port_stock[p][c] > 0) g_voy.port_stock[p][c]--;
            }
        }
    }
    /* Glut decays every 2 jumps */
    if (++g_voy.tick_port >= 2) {
        g_voy.tick_port = 0;
        for (uint8_t p = 0; p < PT_NPORTS; p++)
            if (g_voy.port_glut[p] > 0) g_voy.port_glut[p]--;
    }
    /* Planets repopulate every 3 jumps */
    if (++g_voy.tick_planet >= 3) {
        g_voy.tick_planet = 0;
        for (uint8_t s = 0; s < GX_SECTORS; s++)
            if (g_voy.planet_miss[s] > 0) g_voy.planet_miss[s]--;
    }
}

/* ------------------------------------------------------------------ */
/* UI Drawing: Sector View, Star Chart, Close-Up Circuit Chart        */
/* ------------------------------------------------------------------ */

static uint8_t skitter_sec; /* Wren Adair's favour: a world with them, or 0xFF */

static void find_skitters(void)
{
    skitter_sec = 0xFFu;
    if (trusts(WHO_ADAIR))
        for (uint8_t s = GX_SECTORS; s--;)
            if (galaxy_has_blinker(s)) skitter_sec = s;
}

/* Does the player know what's there? By going, or by a favour (Hollis Vane's is the ports). */
static bool is_known(uint8_t s)
{
    return (g_voy.visited[s] & 1u) || s == skitter_sec || (sec_type(s) == GT_PORT && trusts(WHO_VANE));
}

static void build_sector_items(void)
{
    uint8_t s = g_voy.sector;
    uint8_t t = sec_type(s);
    mv_nitems = 0;

    if (t == GT_PORT) {
        mv_items[mv_nitems] = 0x81;
        mv_item_dir[mv_nitems] = 8;
        mv_nitems++;
    } else if (t == GT_PLANET) {
        mv_items[mv_nitems] = 0x80;
        mv_item_dir[mv_nitems] = 8;
        mv_nitems++;
    }

    for (uint8_t d = 0; d < 8; d++) {
        int8_t nb = neighbor_sector(s, d);
        if (nb >= 0 && mv_nitems < 11) {
            mv_items[mv_nitems] = (uint8_t)nb;
            mv_item_dir[mv_nitems] = d;
            mv_nitems++;
        }
    }
    if (mv_sel >= mv_nitems) mv_sel = 0;
}

static void fmt_port_class(char *out, uint8_t cls)
{
    out[0] = (cls & 1u) ? 'S' : 'B';
    out[1] = (cls & 2u) ? 'S' : 'B';
    out[2] = (cls & 4u) ? 'S' : 'B';
    out[3] = '\0';
}

/* A warp from sector s in direction d: is there no way back? */
static bool is_one_way(uint8_t s, uint8_t d)
{
    int8_t nb = neighbor_sector(s, d);
    return nb >= 0 && !(g_gx.warp[nb] & (uint8_t)(1u << ((d + 4u) & 7u)));
}

static void draw_sector_item(uint8_t i)
{
    uint8_t s = g_voy.sector;
    uint8_t row = (uint8_t)(10 + i);
    bool sel = (i == mv_sel);
    uint8_t bg = sel ? C_FRAME : C_PANEL;
    txt_fill(1, row, 38, bg);
    if (sel) txt_str(2, row, T(">"), C_GOLD, bg);

    uint8_t it = mv_items[i];
    if (it == 0x81) {
        txt_str(4, row, T("DOCK AT STARPORT"), C_CYAN, bg);
    } else if (it == 0x80) {
        bool can = (galaxy_planet_pop(s) > 0) || (s == g_voy.relic_sec && g_voy.relic_state == 0);
        txt_str(4, row, can ? T("LAND ON PLANET") : T("PLANET BARREN (WAIT TO REPOP)"),
                can ? C_GREEN : C_DIM, bg);
    } else {
        uint8_t d = mv_item_dir[i];
        bool oneway = is_one_way(s, d);
        txt_str(4, row, T("WARP "), C_GREY, bg);
        txt_str(9, row, dir_lbl[d], C_GOLD, bg);
        txt_str(12, row, oneway ? T("-> SEC ") : T("-- SEC "), oneway ? C_RED : C_DIM, bg);
        txt_num(19, row, (uint32_t)(it + 1), 2, C_WHITE, bg);
        if (is_known(it)) {
            uint8_t nt = sec_type(it);
            if (nt == GT_PORT) {
                char cls[4];
                fmt_port_class(cls, sec_sub(it));
                txt_str(23, row, T("PORT "), C_CYAN, bg);
                txt_str(28, row, cls, C_GOLD, bg);
            } else if (nt == GT_PLANET) {
                txt_str(23, row, WORLD_NAMES[sec_sub(it)], C_GREEN, bg);
                txt_str(29, row, T("L"), C_GREY, bg);
                txt_num(30, row, galaxy_planet_level(it), 1, C_CYAN, bg);
            } else if (nt == GT_NEBULA) {
                txt_str(23, row, T("NEBULA"), C_MAGENTA, bg);
            } else {
                txt_str(23, row, T("EMPTY"), C_DIM, bg);
            }
        } else {
            txt_str(23, row, T("???"), C_DIM, bg);
        }
    }
}

void galaxy_draw_tabs(uint8_t active)
{
    static const char tabs[4][8] = { "SECTOR", "CHART", "CLOSEUP", "ACHIEVE" };
    static const uint8_t tx[4] = { 6, 13, 19, 27 };
    txt_box(0, 0, 40, 3, C_CYAN, C_PANEL);
    txt_str(1, 1, T("[L1]"), C_CYAN, C_PANEL);
    txt_str(35, 1, T("[R1]"), C_CYAN, C_PANEL);
    for (uint8_t i = 0; i < 4; i++) {
        bool act = (i == active);
        txt_str(tx[i], 1, tabs[i], act ? C_GOLD : C_GREY, act ? C_FRAME : C_PANEL);
    }
}

/* Row 22: what has just happened, or the job in hand */
static uint8_t say_at;

static void say(const char *s, uint8_t fg)
{
    txt_str(say_at, 22, s, fg, C_TRANS);
    while (*s++) say_at++;
}

static void say_num(uint16_t v, uint8_t width, uint8_t fg)
{
    txt_num(say_at, 22, v, width, fg, C_TRANS);
    say_at += width;
}

static void draw_job_line(void)
{
    const job_t *j = &g_voy.job;
    say_at = 1;
    if (map_say == SAY_THIEF) {
        if (thief_kind < NUM_SPECIES) {
            say(T("ONE "), C_GOLD);
            say(SPECIES_NAMES[thief_kind], C_GOLD);
        } else {
            say(T("$"), C_GOLD);
            say_num(thief_credits, 3, C_GOLD);
        }
        say(T(" LIGHTER. LADY ZILL WAVES."), C_GOLD);
    } else if (map_say) {
        say(map_say == SAY_LATE ? T("JOB LATE.") : T("JOB LOST."), C_RED);
        say(T(" STANDING DOWN: "), C_GOLD);
        say(PERSON_NAMES[j->who], C_GOLD);
    } else if (j->st) {
        say(T("JOB: "), C_CYAN);
        if (job_kind() == JOB_PARCEL) {
            say(T("PARCEL TO SEC "), C_WHITE);
            say_num(j->dst + 1u, 2, C_WHITE);
        } else {
            uint8_t of, have = job_count(&of);
            say(PERSON_NAMES[j->who], C_WHITE);
            say(T(" "), C_WHITE);
            say_num(have, 1, C_WHITE);
            say(T("/"), C_WHITE);
            say_num(of, 1, C_WHITE);
        }
        if (j->st & JOB_FREE) {
            say(T("  AMENDS"), C_CYAN);
        } else {
            uint8_t ink = (j->due - g_voy.stardate <= 2u) ? C_RED : C_CYAN;
            say(T("  BY "), ink);
            say_num(j->due, 4, ink);
        }
    }
}

static void draw_sector_footer(void)
{
    txt_fill(0, 29, 40, C_TRANS);
    if (mv_confirm_exit) {
        txt_center(29, T("EXIT TO TITLE?  [A] YES   [B] NO"), C_GOLD, C_FRAME);
    } else {
        txt_center(29, T("A:SELECT   L1/R1:PAGES   B/START:TITLE"), C_DIM, C_TRANS);
    }
}

static void draw_sector_view(void)
{
    uint8_t s = g_voy.sector;
    uint8_t t = sec_type(s);
    uint8_t tier = sec_tier(s);

    txt_clear(C_TRANS);
    galaxy_draw_tabs(0);
    txt_box(0, 3, 40, 4, C_FRAME, C_PANEL);
    txt_str(2, 4, T("SECTOR "), C_GREY, C_PANEL);
    txt_num(9, 4, (uint32_t)(s + 1), 2, C_WHITE, C_PANEL);
    txt_str(13, 4, tier_lbl[tier], tier_col[tier], C_PANEL);
    txt_str(26, 4, T("DAY "), C_GREY, C_PANEL);
    txt_num(30, 4, g_voy.stardate, 4, C_GOLD, C_PANEL);

    if (t == GT_PORT) {
        char cls[4];
        fmt_port_class(cls, sec_sub(s));
        txt_str(2, 5, T("STARPORT CLASS: "), C_CYAN, C_PANEL);
        txt_str(18, 5, cls, C_GOLD, C_PANEL);
    } else if (t == GT_PLANET) {
        uint8_t pop = galaxy_planet_pop(s);
        txt_str(2, 5, T("PLANET: "), C_GREEN, C_PANEL);
        txt_str(10, 5, WORLD_NAMES[sec_sub(s)], C_WHITE, C_PANEL);
        txt_str(16, 5, T("L"), C_GREY, C_PANEL);
        txt_num(17, 5, galaxy_planet_level(s), 1, C_CYAN, C_PANEL);
        if (pop > 0) {
            txt_str(20, 5, T("LIFE "), C_GREEN, C_PANEL);
            txt_num(25, 5, pop, 1, C_WHITE, C_PANEL);
        } else {
            txt_str(20, 5, T("BARREN"), C_RED, C_PANEL);
        }
        if (s == g_voy.relic_sec && g_voy.relic_state == 0)
            txt_str(28, 5, T("RELIC!"), C_MAGENTA, C_PANEL);
    } else if (t == GT_NEBULA) {
        txt_str(2, 5, T("NEBULA - HIGH PIRATE ACTIVITY"), C_MAGENTA, C_PANEL);
    } else {
        txt_str(2, 5, T("DEEP SPACE - EMPTY SECTOR"), C_DIM, C_PANEL);
    }

    if (g_pending_ach < ACH_COUNT) {
        txt_str(2, 7, T("ACHIEVEMENT UNLOCKED: "), C_GOLD, C_PANEL);
        txt_str(24, 7, ACH_NAMES[g_pending_ach], C_GREEN, C_PANEL);
    }

    /* Action & Warp list */
    txt_box(0, 8, 40, 14, C_FRAME, C_PANEL);
    txt_str(2, 8, T(" NAVIGATION & ACTIONS "), C_CYAN, C_PANEL);

    for (uint8_t i = 0; i < mv_nitems; i++)
        draw_sector_item(i);
    draw_job_line();

    /* Status Footer */
    txt_box(0, 23, 40, 5, C_CYAN, C_PANEL);
    txt_str(2, 24, T("CR:$"), C_GOLD, C_PANEL);
    txt_num(6, 24, g_voy.credits, 5, C_WHITE, C_PANEL);
    txt_str(13, 24, T("EN:"), C_GREEN, C_PANEL);
    txt_num(16, 24, g_voy.energy, 3, C_WHITE, C_PANEL);
    txt_put(19, 24, '/', C_DIM, C_PANEL);
    txt_num(20, 24, voy_hull_max(), 3, C_GREY, C_PANEL);
    txt_str(25, 24, T("HLD:"), C_CYAN, C_PANEL);
    txt_num(29, 24, voy_holds_used(), 2, C_WHITE, C_PANEL);
    txt_put(31, 24, '/', C_DIM, C_PANEL);
    txt_num(32, 24, voy_holds_max(), 2, C_GREY, C_PANEL);

    uint8_t kept = 0;
    for (uint8_t i = 0; i < NUM_SPECIES; i++) kept += g_voy.keep[i];
    txt_str(2, 26, T("MANIFEST:"), C_GREY, C_PANEL);
    txt_num(12, 26, kept, 2, C_GREEN, C_PANEL);
    txt_str(14, 26, T("/12"), C_DIM, C_PANEL);
    txt_str(20, 26, T("BANK:$"), C_GOLD, C_PANEL);
    txt_num(26, 26, g_voy.bank, 6, C_WHITE, C_PANEL);

    if (save_failed)
        txt_center(28, T("GAME NOT SAVED! CHECK THE DRIVE"), C_RED, C_PANEL);
    draw_sector_footer();
}

static void draw_chart_cursor(uint8_t cx, uint8_t cy, bool show)
{
    uint8_t kx = (uint8_t)(8 + cx * 2);
    uint8_t ky = (uint8_t)(4 + cy * 2);
    if (show) {
        if (kx > 0) txt_put(kx - 1, ky, '[', C_WHITE, C_TRANS);
        if (kx + 1 < TXT_COLS) txt_put(kx + 1, ky, ']', C_WHITE, C_TRANS);
    } else {
        if (kx > 0) txt_put(kx - 1, ky, ' ', C_WHITE, C_TRANS);
        if (kx + 1 < TXT_COLS) txt_put(kx + 1, ky, ' ', C_WHITE, C_TRANS);
    }
}

static void chart_set_diag(uint8_t col, uint8_t row, uint8_t tile)
{
    uint8_t cur = chart_bg_get(col, row);
    if (cur == HT_CH_EMPTY_T) {
        chart_bg_tile(col, row, tile);
        return;
    }
    bool cur_dr = (cur == HT_CH_DR || cur == HT_CH_RDR), cur_dl = (cur == HT_CH_DL || cur == HT_CH_RDL);
    bool new_dr = (tile == HT_CH_DR || tile == HT_CH_RDR);
    if (!(new_dr ? cur_dl : cur_dr))
        return; /* the same lane from its other end, or both drawn already */
    bool red_dr = (cur == HT_CH_RDR || tile == HT_CH_RDR), red_dl = (cur == HT_CH_RDL || tile == HT_CH_RDL);
    chart_bg_tile(col, row, red_dr ? (red_dl ? HT_CH_X_RR : HT_CH_X_RDR) : (red_dl ? HT_CH_X_RDL : HT_CH_X));
}

static bool is_reachable_neighbor(uint8_t dest)
{
    uint8_t s = g_voy.sector;
    for (uint8_t d = 0; d < 8; d++) {
        if (neighbor_sector(s, d) == (int8_t)dest) return true;
    }
    return false;
}

static void draw_chart_inspect(void)
{
    for (uint8_t r = 22; r <= 25; r++)
        txt_fill(1, r, 38, C_PANEL);
    int8_t hs = sector_at_cell(chart_cx, chart_cy);
    if (hs >= 0 && ((g_voy.visited[hs] & 2u) || is_known((uint8_t)hs))) {
        txt_str(2, 22, T("SECTOR "), C_GREY, C_PANEL);
        txt_num(9, 22, (uint32_t)(hs + 1), 2, C_WHITE, C_PANEL);
        txt_str(13, 22, tier_lbl[sec_tier((uint8_t)hs)], tier_col[sec_tier((uint8_t)hs)], C_PANEL);
        if ((uint8_t)hs == g_voy.sector) {
            txt_str(27, 22, T("YOU ARE HERE"), C_GOLD, C_PANEL);
        } else if (is_reachable_neighbor((uint8_t)hs)) {
            txt_str(30, 22, T("[A] WARP"), C_GREEN, C_FRAME);
        }
        if ((uint8_t)hs == skitter_sec)
            txt_str(29, 24, T("SKITTERS"), C_RED, C_PANEL);
        if (is_known((uint8_t)hs)) {
            uint8_t t = sec_type((uint8_t)hs);
            if (t == GT_PORT) {
                char cls[4]; fmt_port_class(cls, sec_sub((uint8_t)hs));
                txt_str(2, 24, T("STARPORT CLASS "), C_CYAN, C_PANEL);
                txt_str(17, 24, cls, C_GOLD, C_PANEL);
            } else if (t == GT_PLANET) {
                txt_str(2, 24, WORLD_NAMES[sec_sub((uint8_t)hs)], C_GREEN, C_PANEL);
                txt_str(9, 24, T("LEVEL "), C_GREY, C_PANEL);
                txt_num(15, 24, galaxy_planet_level((uint8_t)hs), 1, C_CYAN, C_PANEL);
                txt_str(18, 24, T("LIFE "), C_GREEN, C_PANEL);
                txt_num(23, 24, galaxy_planet_pop((uint8_t)hs), 1, C_WHITE, C_PANEL);
            } else if (t == GT_NEBULA) {
                txt_str(2, 24, T("NEBULA SECTOR"), C_MAGENTA, C_PANEL);
            } else {
                txt_str(2, 24, T("EMPTY SPACE"), C_DIM, C_PANEL);
            }
        } else {
            txt_str(2, 24, T("UNVISITED - WARP TO EXPLORE"), C_DIM, C_PANEL);
        }
    } else {
        txt_str(2, 23, T("UNCHARTED VOID"), C_DIM, C_PANEL);
    }
}

/* In turn: a ! where the job ends, and a * on the world with SKITTERs */
static void draw_chart_marks(void)
{
    bool star = g_frame & 16u;
    for (uint8_t i = 0; i < 2; i++) {
        uint8_t s = i ? skitter_sec : (g_voy.job.st ? g_voy.job.dst : 0xFFu);
        if (s < GX_SECTORS && !(i && g_voy.job.st && s == g_voy.job.dst && !star))
            txt_put((uint8_t)(8 + (g_gx.cell[s] & 0x0Fu) * 2), (uint8_t)(4 + (g_gx.cell[s] >> 4) * 2),
                    star == i ? (i ? '*' : '!') : ' ', i ? C_RED : C_GOLD, C_TRANS);
    }
}

static void draw_star_chart(void)
{
    video_set_mode(VID_MODE_CHART, video_region());
    chart_bg_clear();
    txt_clear(C_TRANS);
    galaxy_draw_tabs(1);

    /* Draw ALL 8 hyperlane directions from every visited sector on 4bpp Plane 1 */
    static const uint8_t d_tile[8] = {
        HT_CH_V, HT_CH_DL, HT_CH_H, HT_CH_DR, HT_CH_V, HT_CH_DL, HT_CH_H, HT_CH_DR
    };
    static const uint8_t d_red[8] = {
        HT_CH_RV, HT_CH_RDL, HT_CH_RH, HT_CH_RDR, HT_CH_RV, HT_CH_RDL, HT_CH_RH, HT_CH_RDR
    };
    for (uint8_t s = 0; s < GX_SECTORS; s++) {
        if (!(g_voy.visited[s] & 1u)) continue;
        int8_t cx = (int8_t)(g_gx.cell[s] & 0x0Fu);
        int8_t cy = (int8_t)(g_gx.cell[s] >> 4);
        int8_t sx = (int8_t)(8 + cx * 2);
        int8_t sy = (int8_t)(cy * 2);
        uint8_t w = g_gx.warp[s];
        for (uint8_t d = 0; d < 8; d++) {
            if (!(w & (uint8_t)(1u << d))) continue;
            int8_t nx = cx + gdx[d], ny = cy + gdy[d];
            if (nx < 0 || nx >= GX_GRID_W || ny < 0 || ny >= GX_GRID_H) continue;
            uint8_t tx = (uint8_t)(sx + gdx[d]);
            uint8_t ty = (uint8_t)(sy + gdy[d]);
            uint8_t tile = is_one_way(s, d) ? d_red[d] : d_tile[d];
            if (gdx[d] && gdy[d]) chart_set_diag(tx, ty, tile);
            else chart_bg_tile(tx, ty, tile);
        }
    }

    /* Draw 4bpp graphical sector nodes on top of hyperlanes */
    for (uint8_t s = 0; s < GX_SECTORS; s++) {
        if (!(g_voy.visited[s] & 2u) && !is_known(s)) continue;
        uint8_t cx = g_gx.cell[s] & 0x0Fu;
        uint8_t cy = g_gx.cell[s] >> 4;
        uint8_t sx = (uint8_t)(8 + cx * 2);
        uint8_t sy = (uint8_t)(cy * 2);

        uint8_t tile;
        if (s == g_voy.sector) {
            tile = HT_CH_ARK;
        } else if (is_known(s)) {
            uint8_t t = sec_type(s);
            tile = (t == GT_PORT) ? HT_CH_PORT :
                   (t == GT_PLANET ? HT_CH_PLANET :
                   (t == GT_NEBULA ? HT_CH_NEBULA : HT_CH_EMPTY));
        } else {
            tile = HT_CH_SEEN;
        }
        chart_bg_tile(sx, sy, tile);
    }

    draw_chart_cursor(chart_cx, chart_cy, true);
    txt_box(0, 21, 40, 6, C_CYAN, C_PANEL);
    draw_chart_inspect();
    draw_chart_marks();

    txt_center(27, T("RED LANE: ONE WAY ONLY"), C_RED, C_TRANS);
    txt_center(28, T("GOLD:ARK  CYAN:PORT  GRN:PLANET  MAG:NEB"), C_GREY, C_TRANS);
    txt_center(29, T("A:WARP   B:BACK   L1/R1:PAGES"), C_DIM, C_TRANS);
}

static void draw_closeup_chart(void)
{
    video_set_mode(VID_MODE_MENU, video_region());
    txt_clear(C_TRANS);
    galaxy_draw_tabs(2);

    int8_t ax = (int8_t)(g_gx.cell[g_voy.sector] & 0x0Fu);
    int8_t ay = (int8_t)(g_gx.cell[g_voy.sector] >> 4);
    int8_t ox = ax - 2;
    int8_t oy = ay - 2;
    if (ox < 0) ox = 0;
    if (ox > GX_GRID_W - 5) ox = GX_GRID_W - 5;
    if (oy < 0) oy = 0;
    if (oy > GX_GRID_H - 5) oy = GX_GRID_H - 5;

    /* Pass 1: Draw ALL 8 warp directions from every visited sector in the 5x5 window */
    static const int8_t cz_x1[8] = {  3,  6,  6,  6,  3, -1, -1, -1 };
    static const int8_t cz_y1[8] = { -1, -1,  1,  3,  3,  3,  1, -1 };
    static const int8_t cz_x2[8] = {  3,  7,  7,  7,  3, -2, -2, -2 };
    static const int8_t cz_y2[8] = { -2, -2,  1,  4,  4,  4,  1, -2 };
    static const uint8_t cz_ch[8] = { '|', '/', '-', '\\', '|', '/', '-', '\\' };
    for (uint8_t ry = 0; ry < 5; ry++) {
        for (uint8_t rx = 0; rx < 5; rx++) {
            int8_t s = sector_at_cell((uint8_t)(ox + rx), (uint8_t)(oy + ry));
            if (s < 0 || !(g_voy.visited[s] & 1u)) continue;
            int8_t sx = (int8_t)(1 + rx * 8);
            int8_t sy = (int8_t)(4 + ry * 5);
            uint8_t w = g_gx.warp[s];
            for (uint8_t d = 0; d < 8; d++) {
                if (!(w & (uint8_t)(1u << d))) continue;
                int8_t nrx = (int8_t)rx + gdx[d], nry = (int8_t)ry + gdy[d];
                if (nrx < 0 || nrx >= 5 || nry < 0 || nry >= 5) continue;
                uint8_t col = is_one_way((uint8_t)s, d) ? C_RED : ((d & 1u) ? C_TEAL : C_CYAN);
                txt_put((uint8_t)(sx + cz_x1[d]), (uint8_t)(sy + cz_y1[d]), cz_ch[d], col, C_TRANS);
                txt_put((uint8_t)(sx + cz_x2[d]), (uint8_t)(sy + cz_y2[d]), cz_ch[d], col, C_TRANS);
            }
        }
    }

    /* Pass 2: Draw sector boxes cleanly on top */
    for (uint8_t ry = 0; ry < 5; ry++) {
        for (uint8_t rx = 0; rx < 5; rx++) {
            int8_t s = sector_at_cell((uint8_t)(ox + rx), (uint8_t)(oy + ry));
            if (s < 0 || !((g_voy.visited[s] & 2u) || is_known((uint8_t)s))) continue;

            uint8_t sx = (uint8_t)(1 + rx * 8);
            uint8_t sy = (uint8_t)(4 + ry * 5);
            bool is_ark = ((uint8_t)s == g_voy.sector);
            bool vis = is_known((uint8_t)s);

            uint8_t bfg = is_ark ? C_GOLD : (vis ? C_CYAN : C_DIM);
            uint8_t bbg = is_ark ? C_FRAME : C_PANEL;
            txt_box(sx, sy, 6, 3, bfg, bbg);
            txt_num(sx + 1, sy + 1, (uint32_t)(s + 1), 2, is_ark ? C_GOLD : C_WHITE, bbg);
            uint8_t ch = '?';
            uint8_t cf = C_DIM;
            if (vis) {
                uint8_t t = sec_type((uint8_t)s);
                if (t == GT_PORT) { ch = 'P'; cf = C_CYAN; }
                else if (t == GT_PLANET) { ch = 'O'; cf = C_GREEN; }
                else if (t == GT_NEBULA) { ch = '#'; cf = C_MAGENTA; }
                else { ch = '.'; cf = C_GREY; }
            }
            txt_put(sx + 4, sy + 1, ch, cf, bbg);
        }
    }

    txt_center(28, T("RED LANE: ONE WAY ONLY"), C_RED, C_TRANS);
    txt_center(29, T("B:BACK TO SECTOR     L1/R1:PAGES"), C_DIM, C_TRANS);
}

/* ------------------------------------------------------------------ */
/* Public Map Loop                                                    */
/* ------------------------------------------------------------------ */

static map_action_t perform_warp(uint8_t dest)
{
    map_dest_sector = dest;
    galaxy_step_turn();
    sfx_play(SFX_LAUNCH, SFX_PRI_EVENT);
    if (galaxy_roll_encounter(dest)) {
        return MAP_GO_SPACE;
    }
    g_voy.sector = dest;
    galaxy_visit(dest);
    save_write(g_save_slot);
    chart_cx = g_gx.cell[dest] & 0x0Fu;
    chart_cy = g_gx.cell[dest] >> 4;
    build_sector_items();
    if (mv_mode == MV_CHART) {
        draw_star_chart();
    } else {
        video_set_mode(VID_MODE_MENU, video_region());
        draw_sector_view();
    }
    return MAP_STAY;
}

__attribute__((noinline)) void map_enter_tab(uint8_t tab)
{
    mv_mode = tab;
    mv_confirm_exit = false;
    galaxy_visit(g_voy.sector);
    find_skitters();
    chart_cx = g_gx.cell[g_voy.sector] & 0x0Fu;
    chart_cy = g_gx.cell[g_voy.sector] >> 4;
    build_sector_items();
    if (tab == MV_CHART) {
        draw_star_chart();
    } else if (tab == MV_CLOSEUP) {
        draw_closeup_chart();
    } else {
        mv_mode = MV_SECTOR;
        video_set_mode(VID_MODE_MENU, video_region());
        draw_sector_view();
    }
    music_play("ROM:Map.vgm");
}

__attribute__((noinline)) void map_enter(void)
{
    map_enter_tab(MV_SECTOR);
}

__attribute__((noinline)) map_action_t map_update(void)
{
    video_twinkle_stars(g_frame);

    if (mv_mode == MV_SECTOR) {
        if (mv_confirm_exit) {
            if (in_pressed & IN_A) {
                mv_confirm_exit = false;
                save_write(g_save_slot);
                sfx_play(SFX_BLIP, SFX_PRI_LOW);
                return MAP_GO_TITLE;
            } else if (in_pressed & (IN_B | IN_START)) {
                mv_confirm_exit = false;
                sfx_play(SFX_BLIP, SFX_PRI_LOW);
                draw_sector_footer();
            }
            return MAP_STAY;
        }
        if (in_pressed & IN_UP) {
            uint8_t old = mv_sel;
            mv_sel = (mv_sel == 0) ? (uint8_t)(mv_nitems - 1) : (uint8_t)(mv_sel - 1);
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            draw_sector_item(old);
            draw_sector_item(mv_sel);
        } else if (in_pressed & IN_DOWN) {
            uint8_t old = mv_sel;
            mv_sel = (uint8_t)((mv_sel + 1) % mv_nitems);
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            draw_sector_item(old);
            draw_sector_item(mv_sel);
        } else if (in_pressed & IN_R1) {
            mv_mode = MV_CHART;
            g_pending_ach = 0xFFu;
            map_say = SAY_NOTHING;
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            draw_star_chart();
        } else if (in_pressed & IN_L1) {
            g_pending_ach = 0xFFu;
            map_say = SAY_NOTHING;
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            return MAP_GO_ACHIEVE;
        } else if (in_pressed & (IN_B | IN_START)) {
            mv_confirm_exit = true;
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            draw_sector_footer();
        } else if (in_pressed & IN_A) {
            g_pending_ach = 0xFFu;
            map_say = SAY_NOTHING;
            uint8_t it = mv_items[mv_sel];
            if (it == 0x81) {
                sfx_play(SFX_DOCK, SFX_PRI_EVENT);
                return MAP_GO_PORT;
            } else if (it == 0x80) {
                uint8_t s = g_voy.sector;
                if (galaxy_planet_pop(s) > 0 || (s == g_voy.relic_sec && g_voy.relic_state == 0)) {
                    sfx_play(SFX_LAUNCH, SFX_PRI_EVENT);
                    return MAP_GO_PLANET;
                } else {
                    sfx_play(SFX_DENY, SFX_PRI_LOW);
                }
            } else {
                return perform_warp(it);
            }
        }
    } else if (mv_mode == MV_CHART) {
        if (!(g_frame & 15u)) draw_chart_marks();
        uint8_t ox = chart_cx, oy = chart_cy;
        if ((in_pressed & IN_LEFT) && chart_cx > 0) chart_cx--;
        if ((in_pressed & IN_RIGHT) && chart_cx < GX_GRID_W - 1) chart_cx++;
        if ((in_pressed & IN_UP) && chart_cy > 0) chart_cy--;
        if ((in_pressed & IN_DOWN) && chart_cy < GX_GRID_H - 1) chart_cy++;
        if (chart_cx != ox || chart_cy != oy) {
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            draw_chart_cursor(ox, oy, false);
            draw_chart_cursor(chart_cx, chart_cy, true);
            draw_chart_inspect();
        } else if (in_pressed & IN_A) {
            int8_t hs = sector_at_cell(chart_cx, chart_cy);
            if (hs >= 0 && (uint8_t)hs == g_voy.sector) {
                mv_mode = MV_SECTOR;
                sfx_play(SFX_BLIP, SFX_PRI_LOW);
                video_set_mode(VID_MODE_MENU, video_region());
                draw_sector_view();
            } else if (hs >= 0 && is_reachable_neighbor((uint8_t)hs)) {
                return perform_warp((uint8_t)hs);
            } else {
                sfx_play(SFX_DENY, SFX_PRI_LOW);
            }
        } else if (in_pressed & IN_R1) {
            mv_mode = MV_CLOSEUP;
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            draw_closeup_chart();
        } else if (in_pressed & (IN_L1 | IN_B)) {
            mv_mode = MV_SECTOR;
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            video_set_mode(VID_MODE_MENU, video_region());
            draw_sector_view();
        }
    } else if (mv_mode == MV_CLOSEUP) {
        if (in_pressed & IN_R1) {
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            return MAP_GO_ACHIEVE;
        } else if (in_pressed & IN_L1) {
            mv_mode = MV_CHART;
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            draw_star_chart();
        } else if (in_pressed & IN_B) {
            mv_mode = MV_SECTOR;
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            video_set_mode(VID_MODE_MENU, video_region());
            draw_sector_view();
        }
    }

    return MAP_STAY;
}
