/* What every mode may ask of the galaxy. The generator is in galgen.c, the map screens in map.c. */
#include <string.h>
#include "galaxy.h"
#include "game.h"
#include "math_fixed.h"
#include "people.h"

uint8_t map_enc_wave = 1;
uint8_t map_dest_sector = 0;

/* 8 compass directions: 0=N, 1=NE, 2=E, 3=SE, 4=S, 5=SW, 6=W, 7=NW */
const int8_t gdx[8] = {  0,  1,  1,  1,  0, -1, -1, -1 };
const int8_t gdy[8] = { -1, -1,  0,  1,  1,  1,  0, -1 };

const uint8_t level_kinds[5] = { 0, 1, 2, 2, 3 };

/* ------------------------------------------------------------------ */
/* Helpers                                                            */
/* ------------------------------------------------------------------ */

uint8_t galaxy_planet_level(uint8_t sec)
{
    uint8_t lv;
    if (sec < 10) lv = 1;
    else if (sec < 16) lv = 2;
    else if (sec < 28) lv = 3;
    else if (sec < 44) lv = 4;
    else lv = 5;
    if ((g_gx.info[sec] & 0x20u) && lv > 1)
        lv--;
    return lv;
}

bool galaxy_has_blinker(uint8_t sec)
{
    return sec_type(sec) == GT_PLANET && galaxy_planet_level(sec) >= 4
        && (uint8_t)(sec + g_gx.blink) % 10u == 0;
}

uint8_t galaxy_planet_pop(uint8_t sec)
{
    uint8_t m = g_voy.planet_miss[sec];
    return (m >= PL_POP_MAX) ? 0 : (uint8_t)(PL_POP_MAX - m);
}

uint8_t galaxy_port_index(uint8_t sec)
{
    for (uint8_t i = 0; i < PT_NPORTS; i++)
        if (g_gx.port_sec[i] == sec) return i;
    return 0;
}

int8_t sector_at_cell(uint8_t x, uint8_t y)
{
    uint8_t code = (uint8_t)((y << 4) | x);
    for (uint8_t s = 0; s < GX_SECTORS; s++)
        if (g_gx.cell[s] == code) return (int8_t)s;
    return -1;
}

int8_t neighbor_sector(uint8_t s, uint8_t d)
{
    if (!(g_gx.warp[s] & (uint8_t)(1u << d)))
        return -1;
    int8_t x = (int8_t)((g_gx.cell[s] & 0x0Fu) + gdx[d]);
    int8_t y = (int8_t)((g_gx.cell[s] >> 4) + gdy[d]);
    if (x < 0 || x >= GX_GRID_W || y < 0 || y >= GX_GRID_H)
        return -1;
    return sector_at_cell((uint8_t)x, (uint8_t)y);
}

void galaxy_visit(uint8_t sec)
{
    if (sec >= GX_SECTORS) return;
    g_voy.visited[sec] |= 3u;
    for (uint8_t d = 0; d < 8; d++) {
        int8_t nb = neighbor_sector(sec, d);
        if (nb >= 0) g_voy.visited[nb] |= 2u;
    }
    ach_check_all();
}

bool galaxy_roll_encounter(uint8_t sec)
{
    uint8_t tier = sec_tier(sec);
    if (tier == TIER_SAFE) return false;
    static const uint8_t odds[4] = { 0, 77, 115, 154 }; /* 0%, 30%, 45%, 60% of 256 */
    uint16_t ch = odds[tier];
    /* Pirates hide in nebulae: 25% more. But Sister Ansel's favour is to say where. */
    if (sec_type(sec) == GT_NEBULA && !trusts(WHO_ANSEL)) ch += 64;
    if (person_level(WHO_ZILL) == LV_POOR) ch += 77; /* she pays them to: 30% */
    if (rng_u8() < ch) {
        uint8_t w = (uint8_t)(g_gx.danger[sec] + (rng_u8() & 1u));
        if (w < 1) w = 1;
        if (w > WV_MAX) w = WV_MAX;
        if (sec >= GX_SECTORS - WV_TOPN) w = WV_TOP;
        map_enc_wave = w;
        return true;
    }
    return false;
}
