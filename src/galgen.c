/* The galaxy generator. In the title's overlay: only starting or loading a voyage needs it. */
#include <string.h>
#include "galaxy.h"
#include "game.h"
#include "math_fixed.h"
#include "video.h"

#pragma clang section text=".ovlT.text" rodata=".ovlT.rodata"

/* ------------------------------------------------------------------ */
/* Seeded 64-Sector Galaxy Generator                                  */
/* Only the seed is saved. Never change what a GX_GEN_* makes from it: */
/* it would move every sector of the voyages saved with it.           */
/* ------------------------------------------------------------------ */

__attribute__((noinline)) void galaxy_generate(uint32_t seed, uint8_t gen)
{
    (void)gen; /* GX_GEN_1X is the only one so far */
    uint32_t saved_rng = rng_state();
    rng_seed(seed ? seed : 0xCA206502u);

    memset(&g_gx, 0, sizeof(g_gx));

    /* Grid-indexed scratch (reuse idle spr[] buffer during galaxy generation) */
    uint8_t *gc_warp = (uint8_t *)spr;
    int8_t  *gc_sec  = (int8_t *)((uint8_t *)spr + 128);
    uint8_t *taken   = (uint8_t *)spr + 256;
    uint8_t n_taken = 0, n_ext = 0;

    memset(gc_warp, 0, 128);
    memset(gc_sec, -1, 128);

    /* Start spanning tree at home cell (5, 3) */
    uint8_t home = (3u << 4) | 5u;
    gc_sec[home] = 0;
    taken[n_taken++] = home;

    while (n_taken < GX_SECTORS) {
        uint8_t base = taken[rng_u8() % n_taken];
        uint8_t bx = base & 0x0Fu;
        uint8_t by = base >> 4;
        uint8_t d0 = rng_u8() & 7u;
        for (uint8_t k = 0; k < 8; k++) {
            uint8_t d = (uint8_t)((d0 + k) & 7u);
            int8_t nx = (int8_t)bx + gdx[d];
            int8_t ny = (int8_t)by + gdy[d];
            if (nx < 0 || nx >= GX_GRID_W || ny < 0 || ny >= GX_GRID_H)
                continue;
            uint8_t nc = (uint8_t)(((uint8_t)ny << 4) | (uint8_t)nx);
            if (gc_sec[nc] < 0) {
                gc_sec[nc] = (int8_t)n_taken;
                gc_warp[base] |= (uint8_t)(1u << d);
                gc_warp[nc]   |= (uint8_t)(1u << ((d + 4u) & 7u));
                taken[n_taken++] = nc;
                break;
            }
        }
    }

    /* Add up to 60 extra warps; first 5 are one-way! */
    for (uint8_t t = 0; t < 60; t++) {
        uint8_t c = taken[rng_u8() % GX_SECTORS];
        uint8_t d = rng_u8() & 7u;
        if (gc_warp[c] & (uint8_t)(1u << d)) continue;
        int8_t nx = (int8_t)(c & 0x0Fu) + gdx[d];
        int8_t ny = (int8_t)(c >> 4) + gdy[d];
        if (nx < 0 || nx >= GX_GRID_W || ny < 0 || ny >= GX_GRID_H)
            continue;
        uint8_t nc = (uint8_t)(((uint8_t)ny << 4) | (uint8_t)nx);
        if (gc_sec[nc] < 0) continue;
        gc_warp[c] |= (uint8_t)(1u << d);
        if (n_ext < 5) {
            n_ext++;
        } else {
            gc_warp[nc] |= (uint8_t)(1u << ((d + 4u) & 7u));
        }
    }

    /* BFS from home to number sectors 0..63 by distance (reuse taken[] & gc_sec[]) */
    uint8_t *q = taken;
    int8_t  *cell_to_s = gc_sec;
    memset(cell_to_s, -1, 128);
    uint8_t qh = 0, qt = 0;
    q[qt++] = home;
    cell_to_s[home] = 0;

    while (qh < qt) {
        uint8_t c = q[qh++];
        uint8_t bx = c & 0x0Fu, by = c >> 4;
        for (uint8_t d = 0; d < 8; d++) {
            if (!(gc_warp[c] & (uint8_t)(1u << d))) continue;
            uint8_t nc = (uint8_t)(((uint8_t)(by + gdy[d]) << 4) | (uint8_t)(bx + gdx[d]));
            if (cell_to_s[nc] < 0 && qt < GX_SECTORS) {
                cell_to_s[nc] = (int8_t)qt;
                q[qt++] = nc;
            }
        }
    }

    for (uint8_t s = 0; s < GX_SECTORS; s++) {
        uint8_t c = q[s];
        g_gx.cell[s] = c;
        g_gx.warp[s] = gc_warp[c];
        uint8_t tier = (s < 10) ? TIER_SAFE : (s < 15 ? TIER_CORE : (s < 40 ? TIER_MID : TIER_OUTER));
        g_gx.info[s] = (uint8_t)(tier << 6);
    }

    /* Compute danger = jumps back to Safe Space (0..9) via reverse BFS (reuse gc_warp[]) */
    uint8_t *dist = gc_warp;
    memset(dist, 0xFF, GX_SECTORS);
    qh = 0; qt = 0;
    for (uint8_t s = 0; s < 10; s++) {
        dist[s] = 0;
        q[qt++] = s;
    }
    while (qh < qt) {
        uint8_t u = q[qh++];
        /* Find sectors v that have a warp to u */
        uint8_t ux = g_gx.cell[u] & 0x0Fu, uy = g_gx.cell[u] >> 4;
        for (uint8_t d = 0; d < 8; d++) {
            int8_t vx = (int8_t)ux + gdx[d];
            int8_t vy = (int8_t)uy + gdy[d];
            if (vx < 0 || vx >= GX_GRID_W || vy < 0 || vy >= GX_GRID_H) continue;
            uint8_t vc = (uint8_t)(((uint8_t)vy << 4) | (uint8_t)vx);
            int8_t v = cell_to_s[vc];
            if (v >= 0 && dist[v] == 0xFF && (g_gx.warp[v] & (uint8_t)(1u << ((d + 4u) & 7u)))) {
                dist[v] = (uint8_t)(dist[u] + 1u);
                q[qt++] = (uint8_t)v;
            }
        }
    }
    for (uint8_t s = 0; s < GX_SECTORS; s++) {
        uint8_t d = (dist[s] == 0xFF) ? 5 : dist[s];
        if (d < 1) d = 1;
        if (d > 10) d = 10;
        g_gx.danger[s] = d;
    }

    /* Place 11 Starports: 0 (BBB), 2 more safe (1st SSS), 2 core, 3 mid, 3 outer */
    uint8_t pcnt = 0;
    /* Port 0: Home sector 0, class 0 (BBB = buys all 3) */
    g_gx.info[0] |= GT_PORT | (0u << 2);
    g_gx.port_sec[pcnt++] = 0;

    static const uint8_t p_lo[10] = { 1, 1, 10, 10, 15, 15, 15, 40, 40, 40 };
    static const uint8_t p_hi[10] = { 9, 9, 14, 14, 39, 39, 39, 63, 63, 63 };
    for (uint8_t i = 0; i < 10; i++) {
        uint8_t s;
        for (uint8_t tries = 0; tries < 64; tries++) {
            s = (uint8_t)(p_lo[i] + (rng_u8() % (uint8_t)(p_hi[i] - p_lo[i] + 1u)));
            if ((g_gx.info[s] & 3u) == GT_EMPTY) break;
        }
        uint8_t cls;
        if (i == 0) cls = 7; /* SSS: sells everything in Safe Space */
        else cls = (uint8_t)(1u + (rng_u8() % 6u)); /* mixed B/S */
        g_gx.info[s] |= (uint8_t)(GT_PORT | (cls << 2));
        g_gx.port_sec[pcnt++] = s;
    }

    /* Populate remaining sectors: 40% planets, 12% nebulae (outside safe) */
    uint8_t relic_cand = 40;
    for (uint8_t s = 1; s < GX_SECTORS; s++) {
        if ((g_gx.info[s] & 3u) != GT_EMPTY) continue;
        uint8_t r = rng_u8();
        if (r < 102) { /* 40% planet */
            uint8_t w = rng_u8() % NUM_WORLDS;
            uint8_t easy = (rng_u8() & 1u) ? 0x20u : 0u;
            g_gx.info[s] |= (uint8_t)(GT_PLANET | (w << 2) | easy);
            if (s >= 40) relic_cand = s;
        } else if (r < 133 && s >= 10) { /* 12% nebula */
            g_gx.info[s] |= GT_NEBULA;
        }
    }

    /* Ensure relic sits on an Outer Rim planet */
    if ((g_gx.info[relic_cand] & 3u) != GT_PLANET) {
        g_gx.info[60] = (uint8_t)((TIER_OUTER << 6) | GT_PLANET | ((rng_u8() % NUM_WORLDS) << 2));
        relic_cand = 60;
    }
    if (g_voy.relic_sec == 0)
        g_voy.relic_sec = relic_cand;

    spr_hide_all();
    rng_seed(saved_rng);
}

__attribute__((noinline)) void galaxy_init_voyage_stocks(void)
{
    for (uint8_t p = 0; p < PT_NPORTS; p++) {
        uint8_t cls = sec_sub(g_gx.port_sec[p]);
        for (uint8_t c = 0; c < 3; c++) {
            /* If port sells commodity c (bit set): starts at PT_NORMAL (12);
             * if it buys commodity c (bit 0): starts at 0 bought. */
            g_voy.port_stock[p][c] = (cls & (1u << c)) ? PT_NORMAL : 0;
        }
        g_voy.port_glut[p] = 0;
    }
    galaxy_visit(0);
}
