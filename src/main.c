#include <rp6502.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "achieve.h"
#include "galaxy.h"
#include "game.h"
#include "input.h"
#include "pause.h"
#include "math_fixed.h"
#include "music.h"
#include "planet.h"
#include "overlay.h"
#include "people.h"
#include "port.h"
#include "save.h"
#include "sfx.h"
#include "space.h"
#include "title.h"
#include "video.h"
#include "xram.h"

game_mode_t g_mode = GM_TITLE;
voyage_t    g_voy;
galaxy_t    g_gx;
uint8_t     g_frame = 0;
uint8_t     g_arena[256];
uint8_t     g_save_slot = 0;
uint8_t     g_pending_ach = 0xFFu;
volatile uint16_t lag_frames = 0;

static bool quick_run = false;
static bool space_from_warp = false;

const char *const WORLD_NAMES[NUM_WORLDS] = {
    "VERDA", "RUBRA", "GLACI", "UMBRA", "ARENA", "TOXIS"
};

const char *const SPECIES_NAMES[NUM_SPECIES] = {
    "WALKER", "HOPPER", "RUNNER", "DODGER", "GLIDER", "SKITTER"
};

/* ------------------------------------------------------------------ */
/* Voyage Helpers                                                     */
/* ------------------------------------------------------------------ */

uint8_t voy_hull_max(void)
{
    uint16_t m = (uint16_t)EN_BASE + (uint16_t)g_voy.u_hull * EN_STEP;
    return (m > EN_TOP) ? EN_TOP : (uint8_t)m;
}

uint8_t voy_holds_max(void)
{
    static const uint8_t tbl[3] = {10, 15, 20};
    return tbl[g_voy.u_holds > 2 ? 2 : g_voy.u_holds];
}

uint8_t voy_holds_used(void)
{
    uint16_t u = (uint16_t)g_voy.ore + g_voy.org + g_voy.eqp;
    for (uint8_t i = 0; i < NUM_SPECIES; i++)
        u += g_voy.stasis[i];
    if (job_kind() == JOB_PARCEL)
        u += g_voy.job.size;
    return (u > 255u) ? 255u : (uint8_t)u;
}

bool voy_has_hold_room(void)
{
    return voy_holds_used() < voy_holds_max();
}

bool ach_has(uint8_t id)
{
    return (id < 16) ? (g_voy.ach_bits >> id) & 1u : (g_voy.ach_more >> (id - 16)) & 1u;
}

uint8_t ach_count(void)
{
    uint8_t n = 0;
    for (uint8_t i = 0; i < ACH_COUNT; i++)
        n += ach_has(i);
    return n;
}

void ach_set(uint8_t id)
{
    if (!ach_has(id)) {
        if (id < 16) g_voy.ach_bits |= (uint16_t)(1u << id);
        else g_voy.ach_more |= (uint8_t)(1u << (id - 16));
        g_pending_ach = id;
        sfx_play(SFX_FANFARE, SFX_PRI_TOP);
    }
}

void ach_check_all(void)
{
    uint8_t pairs = 0, ones = 0;
    for (uint8_t i = 0; i < NUM_SPECIES; i++) {
        if (g_voy.keep[i] >= 1) ones++;
        if (g_voy.keep[i] >= 2) pairs++;
    }
    if (pairs == NUM_SPECIES) ach_set(ACH_PAIRS);
    if (ones == NUM_SPECIES && g_voy.stardate <= 150) ach_set(ACH_SURVEY);
    if (g_voy.kills >= 50) ach_set(ACH_ACE);
    uint8_t vis = 0;
    for (uint8_t i = 0; i < GX_SECTORS; i++)
        if (g_voy.visited[i] & 1u) vis++;
    if (vis == GX_SECTORS) ach_set(ACH_CHARTED);
    if (g_voy.credits >= 10000u) ach_set(ACH_TYCOON);
    if (g_voy.u_hull >= EN_UPS_MAX && g_voy.u_holds >= 2) ach_set(ACH_REFIT);
    if (g_voy.relic_state == 2) ach_set(ACH_RELIC);
    if (g_voy.storms >= 5) ach_set(ACH_STORMS);
    if (g_voy.sector == 63) ach_set(ACH_FARSHORE);
    if (g_voy.sold_goods >= 50) ach_set(ACH_MERCHANT);
    if (g_voy.bank >= 5000u) ach_set(ACH_BANKER);
    if (voy_holds_used() >= 20) ach_set(ACH_LOADED);
    if (g_voy.keepsakes == (1u << PEOPLE) - 1u) ach_set(ACH_KEEPSAKES);
}

/* ------------------------------------------------------------------ */
/* Changes of mode. Only here: the overlay must be in first.          */
/* ------------------------------------------------------------------ */

static void set_mode(game_mode_t mode)
{
    static const char code[] = {
        [GM_TITLE] = 'T', [GM_MAP] = 'M', [GM_PORT] = 'D', [GM_ACHIEVE] = 'M',
        [GM_SPACE] = 'S', [GM_PLANET] = 'P', [GM_ESCAPEPOD] = 'S'
    };
    overlay_load(code[mode]);
    g_mode = mode;
}

static void enter_title(void)
{
    quick_run = false;
    map_say = SAY_NOTHING;
    set_mode(GM_TITLE);
    title_enter();
}

static void enter_map(uint8_t tab)
{
    set_mode(GM_MAP);
    map_enter_tab(tab);
}

/* START pauses, but at the title, and where it only means go on: a picture of the story's, the
 * escape pod's end */
static bool paused;

static bool start_pauses(void)
{
    return (in_pressed & IN_START) && g_mode != GM_TITLE && g_mode != GM_ESCAPEPOD
        && video_mode() != VID_MODE_PICTURE && video_mode() != VID_MODE_NONE;
}

static void pause_open(void)
{
    bool action = g_mode == GM_SPACE || g_mode == GM_PLANET;
    paused = true;
    pause_enter(action, quick_run ? "" : action ? "QUITTING LOSES THIS TRIP" : "QUITTING SAVES THE GAME");
}

static void pause_step(void)
{
    pause_action_t act = pause_update();
    if (act == PAUSE_STAY)
        return;
    paused = false;
    if (act == PAUSE_QUIT) {
        /* A battle or a planet isn't kept: it's as it was at the last save, before it */
        if (!quick_run && g_mode != GM_SPACE && g_mode != GM_PLANET)
            save_write(g_save_slot);
        enter_title();
    }
}

static void enter_space(uint8_t wave, bool quick)
{
    set_mode(GM_SPACE);
    space_enter(wave, quick);
}

/* ------------------------------------------------------------------ */
/* Main Loop                                                          */
/* ------------------------------------------------------------------ */

int main(void)
{
    video_init();
    input_init();
    music_init();
    sfx_init();
    rng_seed(0xCA206502u ^ (uint32_t)ria_vsync());

    enter_title();

    uint8_t vs = ria_vsync();
    while (1) {
        uint8_t now;
        while ((now = ria_vsync()) == vs)
            ;
        uint8_t frames = (uint8_t)(now - vs);
        if (frames > 1u)
            lag_frames++;
        vs = now;

        video_commit();
        music_update(frames);
        sfx_update();
        input_update();
        if (paused) {
            pause_step();
            continue;
        }
        if (start_pauses()) {
            pause_open();
            continue;
        }
        g_frame++;
        msg_tick();

        switch (g_mode) {
        case GM_TITLE:
            video_twinkle_stars(g_frame);
            switch (title_update()) {
            case TITLE_GO_VOYAGE:
                enter_map(0);
                break;
            case TITLE_GO_OPENING:
                set_mode(GM_PORT);
                port_opening();
                break;
            case TITLE_QUICK_SPACE:
                quick_run = true;
                enter_space(1, true);
                break;
            case TITLE_QUICK_PLANET:
                quick_run = true;
                set_mode(GM_PLANET);
                planet_enter(0, 1, 4, true, 0);
                break;
            case TITLE_QUIT: /* back to the monitor, or a launcher */
                music_stop();
                exit(0);
            default:
                break;
            }
            break;

        case GM_MAP: {
            map_action_t act = map_update();
            if (act == MAP_GO_SPACE) {
                space_from_warp = true;
                enter_space(map_enc_wave, false);
            } else if (act == MAP_GO_PLANET) {
                uint8_t s = g_voy.sector;
                uint8_t w = (uint8_t)((g_gx.info[s] >> 2) & 7u);
                uint8_t lv = galaxy_planet_level(s);
                uint8_t pop = galaxy_planet_pop(s);
                bool rel = (s == g_voy.relic_sec && g_voy.relic_state == 0);
                set_mode(GM_PLANET);
                planet_enter(w, lv, pop, rel, s);
            } else if (act == MAP_GO_PORT) {
                set_mode(GM_PORT);
                port_enter();
            } else if (act == MAP_GO_ACHIEVE) {
                set_mode(GM_ACHIEVE);
                achieve_enter();
            } else if (act == MAP_GO_TITLE) {
                enter_title();
            }
            break;
        }

        case GM_PORT:
            if (port_update()) {
                /* Juno Kesh's favour: nobody waits outside a port */
                if (!trusts(WHO_KESH) && galaxy_roll_encounter(g_voy.sector)) {
                    space_from_warp = false;
                    enter_space(map_enc_wave, false);
                } else {
                    enter_map(0);
                }
            }
            break;

        case GM_ACHIEVE: {
            ach_action_t a = achieve_update();
            if (a != ACH_STAY) {
                enter_map(a == ACH_PREV ? 2 : 0);
            }
            break;
        }

        case GM_SPACE: {
            space_result_t r = space_update();
            if (r == SPACE_ARK_LOST) {
                set_mode(GM_ESCAPEPOD);
                escape_enter();
            } else if (r == SPACE_CLEARED) {
                if (quick_run) {
                    enter_title();
                } else {
                    if (space_from_warp) {
                        g_voy.sector = map_dest_sector;
                        galaxy_visit(g_voy.sector);
                        space_from_warp = false;
                    }
                    ach_check_all();
                    save_write(g_save_slot);
                    enter_map(0);
                }
            }
            break;
        }

        case GM_PLANET: {
            planet_result_t r = planet_update();
            if (r == PLANET_ARK_LOST) {
                set_mode(GM_ESCAPEPOD);
                escape_enter();
            } else if (r == PLANET_DONE) {
                if (quick_run) {
                    enter_title();
                } else {
                    ach_check_all();
                    save_write(g_save_slot);
                    if (galaxy_roll_encounter(g_voy.sector)) {
                        space_from_warp = false;
                        enter_space(map_enc_wave, false);
                    } else {
                        enter_map(0);
                    }
                }
            }
            break;
        }

        case GM_ESCAPEPOD:
            if (escape_update()) {
                if (quick_run) {
                    enter_title();
                } else {
                    save_write(g_save_slot);
                    enter_map(0);
                }
            }
            break;
        }
    }
}
