/* The people at the starports, their standing with the player, and the job in hand.
 * people.c is resident; the TALK tab is talk.c, in the starport's overlay. */

#ifndef PEOPLE_H
#define PEOPLE_H

#include <stdbool.h>
#include <stdint.h>
#include "game.h"
#include "people_gen.h" /* made by the build: WHO_* */

#define WHO_NOBODY 0xFFu

/* Standing, 0-30, and its levels */
#define STAND_NEW     8
#define STAND_TRUSTED 14
#define STAND_FRIEND  24
#define STAND_MAX     30
enum { LV_POOR, LV_STRANGER, LV_TRUSTED, LV_FRIEND };

/* job_t's st: what kind of job, and how. 0: none */
#define JOB_KIND   0x07
#define JOB_SPEC   1    /* bring creatures */
#define JOB_PARCEL 2    /* take a parcel to another port */
#define JOB_HUNT   3    /* amends only: destroy .time pirates, from .due kills on */
#define JOB_GIVE   4    /* an offer of amends only: .pay credits, on the spot */
#define JOB_FREE   0x40 /* amends: unpaid, no last day */
#define JOB_HARD   0x80

extern const char PERSON_NAMES[PEOPLE][13];

uint8_t person_at(uint8_t sec); /* whose port: they go in order of sector */
uint8_t person_level(uint8_t who);
bool    trusts(uint8_t who);    /* TRUSTED or better: their favour's the player's */
bool    zill_hunts(void);       /* Lady Zill has pirates out: in a temper, or for the Relic */
uint16_t era(void);             /* ten stardates each */

/* How standing moved in the last job_* call, for the TALK tab */
extern uint8_t news_n, news_who[3];
extern bool    news_up[3];
void stand_move(uint8_t who, int8_t by);

static inline uint8_t job_kind(void) { return g_voy.job.st & JOB_KIND; }
uint8_t job_count(uint8_t *of); /* creatures aboard, or pirates destroyed; of how many */
void    job_end(void);          /* and no more from its person this era */
void    job_fail(int8_t by);    /* late, lost or given up: by < 0. Amends cost nothing */
void    job_lost(void);         /* the Ark is, and the job with it */

/* What the sector view has to say, until the player does something there */
enum { SAY_NOTHING, SAY_LATE, SAY_LOST, SAY_THIEF };
extern uint8_t  map_say;
extern uint8_t  thief_kind;     /* SAY_THIEF: the kind of creature, or NUM_SPECIES for credits: */
extern uint16_t thief_credits;

#endif /* PEOPLE_H */
