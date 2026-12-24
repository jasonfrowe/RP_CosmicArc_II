#include "achieve.h"
#include "galaxy.h"
#include "game.h"
#include "input.h"
#include "overlay.h"
#include "sfx.h"
#include "video.h"

#pragma clang section text=".ovlM.text" rodata=".ovlM.rodata"

const char ACH_NAMES[ACH_COUNT][10] = {
    "PAIRS",     "SURVEY",   "ACE",      "CHARTED",
    "TYCOON",    "REFIT",    "RELIC",    "UNTOUCHED",
    "SWEEP",     "STORMS",   "FAR SHORE","DEEP RAID",
    "MERCHANT",  "BANKER",   "LOADED",   "LIFEBOAT",
    "KEEPSAKES", "THE ARK"
};

static const char ACH_DESC[ACH_COUNT][40] = {
    "KEEP A PAIR (2/2) OF ALL 6 SPECIES",
    "KEEP 1 OF EACH SPECIES BY STARDATE 150",
    "DESTROY 50 PIRATES IN DEEP SPACE",
    "VISIT ALL 64 SECTORS OF THE GALAXY",
    "CARRY 10,000 CREDITS ABOARD THE ARK",
    "MAX OUT HULL (250) AND HOLDS (20)",
    "BRING THE OUTER-RIM RELIC TO A PORT",
    "CLEAR AN ENCOUNTER WITHOUT A HIT",
    "ALL LIFE AND CRATES, NO SHUTTLE LOST",
    "SHOOT DOWN 5 PLANETARY STORM ROCKS",
    "REACH SECTOR 64 IN THE OUTER RIM",
    "SURVIVE A WAVE-7 DEEP SPACE RAID",
    "SELL 50 COMMODITY UNITS AT PORTS",
    "SAVE 5,000 CREDITS IN THE BANK",
    "FILL ALL 20 CARGO HOLDS AT ONCE",
    "RETURN HOME IN THE ESCAPE POD",
    "A KEEPSAKE FROM ALL 11 PEOPLE",
    "LIGHT THE LAMP, AND CALL THEM HOME"
};

static const uint8_t ACH_GLYPH[ACH_COUNT] = {
    2, 15, 24, 9,
    '$', 234, 4, 3,
    1, 19, 175, 21,
    157, 156, 254, 30,
    14, 127
};

static uint8_t ac_sel = 0;

static void achieve_draw_card(uint8_t i)
{
    static const uint8_t col_fg[4] = { C_GOLD, C_CYAN, C_GREEN, C_MAGENTA };
    uint8_t gx = (uint8_t)(i & 3u);
    uint8_t gy = (uint8_t)(i >> 2);
    uint8_t x = (uint8_t)(1 + gx * 10);
    uint8_t y = (uint8_t)(4 + gy * 3);
    bool has = ach_has(i);
    bool sel = (i == ac_sel);
    uint8_t bg = sel ? C_FRAME : C_PANEL;
    uint8_t fg = has ? col_fg[gx] : C_DIM;

    txt_box(x, y, 9, 3, sel ? C_WHITE : (has ? fg : C_DIM), bg);
    txt_put(x + 1, y + 1, ACH_GLYPH[i], has ? fg : C_DIM, bg);
    for (uint8_t k = 0; k < 6 && ACH_NAMES[i][k]; k++)
        txt_put((uint8_t)(x + 2 + k), y + 1, (uint8_t)ACH_NAMES[i][k],
                has ? C_WHITE : C_GREY, bg);
}

static void achieve_draw_desc(void)
{
    for (uint8_t r = 22; r <= 26; r++)
        txt_fill(1, r, 38, C_PANEL);

    bool has = ach_has(ac_sel);
    txt_str(2, 22, ACH_NAMES[ac_sel], C_GOLD, C_PANEL);
    txt_str(15, 22, has ? T("[EARNED]") : T("[LOCKED]"), has ? C_GREEN : C_DIM, C_PANEL);
    txt_str(1, 24, ACH_DESC[ac_sel], C_WHITE, C_PANEL);

    if (ac_sel == ACH_ACE) {
        txt_str(2, 26, T("PIRATES DESTROYED: "), C_GREY, C_PANEL);
        txt_num(21, 26, g_voy.kills, 3, C_CYAN, C_PANEL);
        txt_str(24, 26, T("/50"), C_GREY, C_PANEL);
    } else if (ac_sel == ACH_CHARTED) {
        uint8_t v = 0;
        for (uint8_t i = 0; i < GX_SECTORS; i++) if (g_voy.visited[i] & 1u) v++;
        txt_str(2, 26, T("SECTORS VISITED: "), C_GREY, C_PANEL);
        txt_num(19, 26, v, 2, C_CYAN, C_PANEL);
        txt_str(21, 26, T("/64"), C_GREY, C_PANEL);
    } else if (ac_sel == ACH_MERCHANT) {
        txt_str(2, 26, T("GOODS SOLD: "), C_GREY, C_PANEL);
        txt_num(14, 26, g_voy.sold_goods, 3, C_CYAN, C_PANEL);
        txt_str(17, 26, T("/50"), C_GREY, C_PANEL);
    } else if (ac_sel == ACH_STORMS) {
        txt_str(2, 26, T("STORM ROCKS SHOT: "), C_GREY, C_PANEL);
        txt_num(20, 26, g_voy.storms, 2, C_CYAN, C_PANEL);
        txt_str(22, 26, T("/5"), C_GREY, C_PANEL);
    } else if (ac_sel == ACH_KEEPSAKES) {
        uint8_t n = 0;
        for (uint16_t k = g_voy.keepsakes; k; k >>= 1) n += k & 1u;
        txt_str(2, 26, T("KEEPSAKES: "), C_GREY, C_PANEL);
        txt_num(13, 26, n, 2, C_CYAN, C_PANEL);
        txt_str(15, 26, T("/11"), C_GREY, C_PANEL);
    } else if (ac_sel == ACH_PAIRS || ac_sel == ACH_SURVEY) {
        txt_str(2, 26, T("PAIRS (OUT OF 2): "), C_GREY, C_PANEL);
        for (uint8_t i = 0; i < NUM_SPECIES; i++) {
            txt_put((uint8_t)(20 + i * 3), 26, (uint8_t)('0' + g_voy.keep[i]),
                    g_voy.keep[i] >= 2 ? C_GREEN : (g_voy.keep[i] ? C_GOLD : C_DIM), C_PANEL);
        }
    }
}

static void achieve_draw(void)
{
    txt_clear(C_TRANS);
    galaxy_draw_tabs(3);

    for (uint8_t i = 0; i < ACH_COUNT; i++)
        achieve_draw_card(i);

    txt_box(0, 21, 40, 7, C_CYAN, C_PANEL);
    txt_str(26, 21, T(" EARNED "), C_GREY, C_PANEL);
    txt_num(34, 21, ach_count(), 2, C_GREEN, C_PANEL);
    txt_str(36, 21, T("/18"), C_GREY, C_PANEL);
    achieve_draw_desc();
    txt_center(29, T("D-PAD:SELECT   B:BACK   L1/R1:PAGES"), C_DIM, C_TRANS);
}

__attribute__((noinline)) void achieve_enter(void)
{
    ach_check_all();
    video_set_mode(VID_MODE_MENU, video_region());
    achieve_draw();
}

__attribute__((noinline)) ach_action_t achieve_update(void)
{
    video_twinkle_stars(g_frame);
    uint8_t old = ac_sel;

    /* Round the row or the column, over the last row's empty places */
    if (in_pressed & IN_LEFT)
        do ac_sel = (uint8_t)((ac_sel & ~3u) | ((ac_sel + 3u) & 3u)); while (ac_sel >= ACH_COUNT);
    if (in_pressed & IN_RIGHT)
        do ac_sel = (uint8_t)((ac_sel & ~3u) | ((ac_sel + 1u) & 3u)); while (ac_sel >= ACH_COUNT);
    if (in_pressed & IN_UP)
        do ac_sel = (ac_sel < 4) ? (uint8_t)(ac_sel + ((ACH_COUNT + 3) & ~3) - 4) : (uint8_t)(ac_sel - 4);
        while (ac_sel >= ACH_COUNT);
    if (in_pressed & IN_DOWN)
        ac_sel = (ac_sel + 4 >= ACH_COUNT) ? (ac_sel & 3u) : (uint8_t)(ac_sel + 4);

    if (ac_sel != old) {
        sfx_play(SFX_BLIP, SFX_PRI_LOW);
        achieve_draw_card(old);
        achieve_draw_card(ac_sel);
        achieve_draw_desc();
    }
    if (in_pressed & IN_L1) {
        sfx_play(SFX_BLIP, SFX_PRI_LOW);
        return ACH_PREV;
    }
    if (in_pressed & IN_R1) {
        sfx_play(SFX_BLIP, SFX_PRI_LOW);
        return ACH_NEXT;
    }
    if (in_pressed & IN_B) {
        sfx_play(SFX_BLIP, SFX_PRI_LOW);
        return ACH_BACK;
    }
    return ACH_STAY;
}
