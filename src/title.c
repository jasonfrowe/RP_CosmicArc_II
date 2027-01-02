#include <rp6502.h>
#include <string.h>
#include "galaxy.h"
#include "game.h"
#include "input.h"
#include "math_fixed.h"
#include "music.h"
#include "overlay.h"
#include "people.h"
#include "save.h"
#include "sfx.h"
#include "title.h"
#include "video.h"
#include "xram.h"

#pragma clang section text=".ovlT.text" rodata=".ovlT.rodata"

static void voy_new(uint32_t seed)
{
    memset(&g_voy, 0, sizeof(g_voy));
    g_voy.magic = SAVE_1X_MAGIC;
    g_voy.galaxy_gen = GX_GEN_NEW;
    g_voy.seed = seed ? seed : 0xC051C202u;
    g_voy.sector = 0;
    g_voy.stardate = 1;
    g_voy.credits = CREDITS_START;
    g_voy.energy = EN_BASE;
    memset(g_voy.stand, STAND_NEW, PEOPLE);
    g_pending_ach = 0xFFu;
}

/* ------------------------------------------------------------------ */
/* Title Screen & 3-Slot Save Picker                                  */
/* ------------------------------------------------------------------ */

static uint8_t title_sel = 0;
static uint16_t title_ticks = 0;
static bool slot_mode = false; /* choosing a voyage: an empty slot starts a new one */
static uint8_t slot_sel = 0;
static bool slot_ask; /* asking whether to erase the slot */
static save_info_t slot_info[SAVE_SLOTS];

static const char title_items[][17] = {
    "VOYAGES",
    "QUICK DEEP SPACE",
    "QUICK PLANET RUN",
    "QUIT"
};
/* QUIT is there only if a launcher started us: without one, exit() stops a MiSTer, a Pocket, RetroArch or a web page for good */
static uint8_t title_nitems;

static void probe_all_slots(void)
{
    for (uint8_t i = 0; i < SAVE_SLOTS; i++)
        save_probe(i, &slot_info[i]);
}

static void title_draw_item(uint8_t i)
{
    uint8_t row = (uint8_t)(16 + i * 2);
    bool sel = (i == title_sel);
    txt_fill(10, row, 20, sel ? C_PANEL : C_TRANS);
    if (sel) {
        txt_str(10, row, T("> "), C_GOLD, C_PANEL);
        txt_str(12, row, title_items[i], C_WHITE, C_PANEL);
        txt_str(28, row, T(" <"), C_GOLD, C_PANEL);
    } else {
        txt_str(10, row, T("  "), C_GREY, C_TRANS);
        txt_str(12, row, title_items[i], C_GREY, C_TRANS);
        txt_str(28, row, T("  "), C_GREY, C_TRANS);
    }
}

static void slot_draw_item(uint8_t i)
{
    uint8_t row = (uint8_t)(18 + i * 2);
    bool sel = (i == slot_sel);
    uint8_t bg = sel ? C_FRAME : C_PANEL;
    txt_fill(2, row, 36, bg);
    txt_str(3, row, sel ? T(">") : T(" "), C_GOLD, bg);
    txt_str(4, row, T("SLOT "), C_CYAN, bg);
    txt_num(9, row, (uint32_t)(i + 1), 1, C_WHITE, bg);
    if (slot_info[i].status == SAVE_DAMAGED) {
        txt_str(12, row, T("DAMAGED SAVE"), C_RED, bg);
    } else if (slot_info[i].status == SAVE_NEWER) {
        txt_str(12, row, T("FROM A NEWER VERSION"), C_RED, bg);
    } else if (slot_info[i].status == SAVE_OK) {
        txt_str(12, row, T("S"), C_GREY, bg);
        txt_num(13, row, (uint32_t)(slot_info[i].sector + 1), 2, C_WHITE, bg);
        txt_str(16, row, T("D"), C_GREY, bg);
        txt_num(17, row, slot_info[i].stardate, 3, C_CYAN, bg);
        txt_str(21, row, T("$"), C_GOLD, bg);
        txt_num(22, row, slot_info[i].credits, 5, C_WHITE, bg);
        txt_str(29, row, T("ACH"), C_GREEN, bg);
        txt_num(33, row, slot_info[i].ach_count, 2, C_GOLD, bg);
    } else {
        txt_str(14, row, T("NEW VOYAGE"), sel ? C_GREEN : C_TEAL, bg);
    }
}

static void slot_draw_footer(void)
{
    txt_fill(0, 25, 40, C_TRANS);
    if (slot_ask) {
        txt_center(25, T("ERASE THIS VOYAGE?  [A] YES   [B] NO"), C_RED, C_FRAME);
    } else {
        txt_center(25, T("A:SELECT   B:BACK   X:ERASE"), C_GREY, C_TRANS);
    }
}

static void title_draw_menu(void)
{
    txt_clear(C_TRANS);
    txt_center(7,  T("ALPHA RO CLUSTER"), C_CYAN, C_TRANS); /* the name's in the backdrop */

    if (!slot_mode) {
        for (uint8_t i = 0; i < title_nitems; i++)
            title_draw_item(i);
        txt_center(24, T("D-PAD/WASD: MOVE    A/Z: FIRE/SELECT"), C_GREY, C_TRANS);
        txt_center(25, T("X: FIGHTER   B/ESC: BACK   L1/R1: TABS"), C_GREY, C_TRANS);
        txt_center(26, T("START/P: PAUSE"), C_GREY, C_TRANS);
        txt_center(28, T("PICOCOMPUTER 6502  -  OPL2 FM AUDIO"), C_TEAL, C_TRANS);
    } else {
        txt_center(15, T("CHOOSE A VOYAGE"), C_GOLD, C_PANEL);
        for (uint8_t i = 0; i < SAVE_SLOTS; i++)
            slot_draw_item(i);
        slot_draw_footer();
    }
}

static title_action_t start_voyage(void)
{
    g_save_slot = slot_sel;
    voy_new(rng_state() ^ ((uint32_t)title_ticks << 16) ^ ((uint32_t)ria_vsync() << 8) ^ 0xA5A55A5Au);
    galaxy_generate(g_voy.seed, g_voy.galaxy_gen);
    galaxy_init_voyage_stocks();
    galaxy_visit(g_voy.sector);
    save_write(g_save_slot);
    return TITLE_GO_OPENING;
}

__attribute__((noinline)) void title_enter(void)
{
    title_nitems = ria_attr_get(RIA_ATTR_LAUNCHER) > 0 ? 4 : 3;
    slot_mode = false;
    slot_ask = false;
    title_ticks = 0;
    video_set_mode(VID_MODE_MENU, BACK_TITLE);
    title_draw_menu();
    music_play("ROM:Title.vgm");
}

__attribute__((noinline)) title_action_t title_update(void)
{
    title_ticks++;

    int16_t ay = 76 + (sin256((uint8_t)(title_ticks << 1)) >> 6);
    ark_place(0, (SCREEN_W - ARK_W) / 2, ay, (uint8_t)title_ticks);

    uint8_t ang = (uint8_t)(title_ticks * 2u);
    int16_t sx = (SCREEN_W / 2 - SAUCER_W / 2) + ((cos256(ang) * 72) >> 8);
    int16_t sy = (ay + 12) + ((sin256(ang) * 20) >> 8);
    uint16_t sau_ptr = (uint16_t)(XRAM_IMG_SAUCER + (((title_ticks >> 2) & 3u) * SAUCER_FRAME_BYTES));
    spr_place(1, sau_ptr, PAL_SAUCER, MODE5_SIZE(SAUCER_W, SAUCER_H), MODE5_4BPP, sx, sy);

    if (!slot_mode) {
        if (in_pressed & IN_UP) {
            uint8_t old = title_sel;
            title_sel = (title_sel == 0) ? (title_nitems - 1) : (uint8_t)(title_sel - 1);
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            title_draw_item(old);
            title_draw_item(title_sel);
        } else if (in_pressed & IN_DOWN) {
            uint8_t old = title_sel;
            title_sel = (uint8_t)((title_sel + 1) % title_nitems);
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            title_draw_item(old);
            title_draw_item(title_sel);
        } else if ((in_pressed & IN_B) && title_nitems == 4) { /* it only points there: nobody leaves by accident */
            uint8_t old = title_sel;
            title_sel = title_nitems - 1;
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            title_draw_item(old);
            title_draw_item(title_sel);
        } else if (in_pressed & (IN_A | IN_START)) {
            sfx_play(SFX_DOCK, SFX_PRI_EVENT);
            if (title_sel == 0) {
                probe_all_slots();
                slot_mode = true;
                slot_sel = g_save_slot; /* the last one played */
                title_draw_menu();
            } else if (title_sel == 1) {
                voy_new(0xCA200001u ^ ((uint32_t)title_ticks << 8));
                return TITLE_QUICK_SPACE;
            } else if (title_sel == 2) {
                voy_new(0xCA200002u ^ ((uint32_t)title_ticks << 8));
                return TITLE_QUICK_PLANET;
            } else {
                return TITLE_QUIT;
            }
        }
    } else {
        if (slot_ask) {
            if (in_pressed & IN_A) {
                save_erase(slot_sel);
                probe_all_slots();
                slot_ask = false;
                sfx_play(SFX_DENY, SFX_PRI_LOW);
                slot_draw_item(slot_sel);
                slot_draw_footer();
            } else if (in_pressed & (IN_B | IN_X | IN_SELECT)) {
                slot_ask = false;
                sfx_play(SFX_BLIP, SFX_PRI_LOW);
                slot_draw_footer();
            }
            return TITLE_STAY;
        }
        if (in_pressed & IN_UP) {
            uint8_t old = slot_sel;
            slot_sel = (slot_sel == 0) ? (SAVE_SLOTS - 1) : (uint8_t)(slot_sel - 1);
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            slot_draw_item(old);
            slot_draw_item(slot_sel);
        } else if (in_pressed & IN_DOWN) {
            uint8_t old = slot_sel;
            slot_sel = (uint8_t)((slot_sel + 1) % SAVE_SLOTS);
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            slot_draw_item(old);
            slot_draw_item(slot_sel);
        } else if (in_pressed & IN_B) {
            slot_mode = false;
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            title_draw_menu();
        } else if (in_pressed & (IN_X | IN_SELECT)) {
            if (slot_info[slot_sel].status != SAVE_EMPTY) {
                slot_ask = true;
                sfx_play(SFX_BLIP, SFX_PRI_LOW);
                slot_draw_footer();
            } else {
                sfx_play(SFX_DENY, SFX_PRI_LOW);
            }
        } else if (in_pressed & IN_A) {
            if (slot_info[slot_sel].status == SAVE_EMPTY)
                return start_voyage();
            g_save_slot = slot_sel;
            if (save_read(g_save_slot)) {
                galaxy_generate(g_voy.seed, g_voy.galaxy_gen);
                return TITLE_GO_VOYAGE;
            }
            sfx_play(SFX_DENY, SFX_PRI_LOW); /* damaged, or a newer version's: X erases it */
        }
    }
    return TITLE_STAY;
}
