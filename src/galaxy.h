/* 64-Sector Galaxy Generator, Sector View, Star Chart & Close-Up Circuit Chart */

#ifndef GALAXY_H
#define GALAXY_H

#include <stdbool.h>
#include <stdint.h>
#include "game.h"

typedef enum {
    MAP_STAY = 0,
    MAP_GO_SPACE,   /* Transit or departure encounter (wave = map_enc_wave) */
    MAP_GO_PLANET,  /* Land on current sector's planet */
    MAP_GO_PORT,    /* Dock at current sector's starport */
    MAP_GO_ACHIEVE, /* Open 4x4 achievements screen */
    MAP_GO_TITLE    /* Return to title screen */
} map_action_t;

/* The 8 compass directions, clockwise from north */
extern const int8_t gdx[8], gdy[8];

/* By a planet's level, from 1: the first of the three kinds of creature there, up to 4 */
extern const uint8_t level_kinds[5];

static inline uint8_t sec_tier(uint8_t s) { return (uint8_t)((g_gx.info[s] >> 6) & 3u); }
static inline uint8_t sec_type(uint8_t s) { return (uint8_t)(g_gx.info[s] & 3u); }
static inline uint8_t sec_sub(uint8_t s) { return (uint8_t)((g_gx.info[s] >> 2) & 7u); }

extern uint8_t map_enc_wave;
extern uint8_t map_dest_sector;

uint8_t galaxy_planet_level(uint8_t sec);
bool    galaxy_has_blinker(uint8_t sec); /* a SKITTER lives there: rare, but every galaxy has one */
uint8_t galaxy_planet_pop(uint8_t sec);
uint8_t galaxy_port_index(uint8_t sec);
bool    galaxy_roll_encounter(uint8_t sec);
void    galaxy_visit(uint8_t sec);
int8_t  sector_at_cell(uint8_t x, uint8_t y);
int8_t  neighbor_sector(uint8_t s, uint8_t d);

/* galgen.c, in the title's overlay */
void    galaxy_generate(uint32_t seed, uint8_t gen); /* gen: voyage_t's galaxy_gen */
void    galaxy_init_voyage_stocks(void);

/* map.c, in the map's overlay */
void         galaxy_draw_tabs(uint8_t active);
void         map_enter(void);
void         map_enter_tab(uint8_t tab); /* 0=Sector, 1=Chart, 2=Close-Up */
map_action_t map_update(void);

#endif /* GALAXY_H */
