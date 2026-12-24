/* 3-Slot Save/Continue Persistence on RP6502 SAVE: drive
 *
 * SAVE:ca2_s<N>.dat is a save_head_t, then voyage_t. A save is written as ca2_s<N>.new and
 * renamed over the last one, so one cut short loses nothing. 1.0's files are voyage_t alone,
 * SAVE_1X_SIZE bytes, with its magic in front.
 *
 * To add to voyage_t: put fields at its end, raise SAVE_VERSION, and give them their values
 * for older voyages in upgrade() (saveload.c). They are 0 there until then. */

#ifndef SAVE_H
#define SAVE_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "game.h"

#define SAVE_SLOTS    3
#define SAVE_VERSION  5
#define SAVE_MAGIC    0x56324143u /* 'CA2V' */
#define SAVE_1X_MAGIC 0x53324143u /* 'CA2S' */
#define SAVE_1X_SIZE  219
_Static_assert(offsetof(voyage_t, galaxy_gen) == SAVE_1X_SIZE, "1.0's voyages would load wrong");

typedef struct {
    uint32_t magic;
    uint8_t  version;
    uint8_t  spare;
    uint16_t size; /* of the voyage that follows */
    uint16_t sum;  /* save_sum() of it */
} save_head_t;

/* save.c */
extern bool save_failed; /* the last save_write() didn't: tell the player */
extern char save_path[], save_new_path[];
void     save_name(uint8_t slot); /* sets both paths */
uint16_t save_sum(uint16_t size); /* of g_voy's first bytes */
bool     save_write(uint8_t slot);

/* saveload.c, in the title's overlay. All of it uses g_voy as its buffer. */
typedef enum {
    SAVE_EMPTY = 0,
    SAVE_OK,
    SAVE_DAMAGED,
    SAVE_NEWER    /* from a later version of the game */
} save_status_t;

typedef struct {
    uint8_t  status;
    uint8_t  sector;
    uint16_t stardate;
    uint32_t credits;
    uint8_t  ach_count;
} save_info_t;

bool save_read(uint8_t slot); /* converts an older voyage, in its file too */
void save_erase(uint8_t slot);
void save_probe(uint8_t slot, save_info_t *info);

#endif /* SAVE_H */
