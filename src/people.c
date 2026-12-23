/* What every mode may need of the people at the starports: the 7800's quest.asm. */
#include "galaxy.h"
#include "people.h"
#include "story.h"

const char PERSON_NAMES[PEOPLE][13] = PERSON_NAMES_INIT;

uint8_t  news_n, news_who[3];
bool     news_up[3];
uint8_t  map_say;
uint8_t  thief_kind;
uint16_t thief_credits;

/* Not galaxy_port_index(): port_sec[] isn't in order. */
uint8_t person_at(uint8_t sec)
{
    uint8_t n = 0;
    while (sec--)
        if (sec_type(sec) == GT_PORT) n++;
    return n;
}

uint8_t person_level(uint8_t who)
{
    uint8_t s = g_voy.stand[who];
    if (s >= STAND_FRIEND) return LV_FRIEND;
    if (s >= STAND_TRUSTED) return LV_TRUSTED;
    return (s >= 4) ? LV_STRANGER : LV_POOR;
}

bool trusts(uint8_t who)
{
    return g_voy.stand[who] >= STAND_TRUSTED;
}

bool zill_hunts(void)
{
    return person_level(WHO_ZILL) == LV_POOR
        || (g_voy.relic_state == 1 && g_voy.story >= ST_HUNTED && g_voy.story < ST_LENS);
}

uint16_t era(void)
{
    return g_voy.stardate / 10u;
}

void stand_move(uint8_t who, int8_t by)
{
    int8_t s = (int8_t)(g_voy.stand[who] + by);
    if (s < 0) s = 0;
    if (s > STAND_MAX) s = STAND_MAX;
    if ((uint8_t)s == g_voy.stand[who])
        return;
    g_voy.stand[who] = (uint8_t)s;
    if (news_n < sizeof(news_who)) {
        news_who[news_n] = who;
        news_up[news_n++] = by > 0;
    }
}

uint8_t job_count(uint8_t *of)
{
    uint8_t have = 0, want = 0;
    if (job_kind() == JOB_HUNT) {
        uint16_t n = g_voy.kills - g_voy.job.due;
        want = g_voy.job.time;
        have = (n > want) ? want : (uint8_t)n;
    } else {
        for (uint8_t i = 0; i < sizeof(g_voy.job.want); i++) {
            uint8_t w = g_voy.job.want[i], s = g_voy.stasis[i];
            want += w;
            have += (s < w) ? s : w;
        }
    }
    *of = want;
    return have;
}

void job_end(void)
{
    g_voy.job.st = 0;
    if (g_voy.shut_era != era()) {
        g_voy.shut_era = era();
        g_voy.shut = 0;
    }
    g_voy.shut |= (uint16_t)(1u << g_voy.job.who);
}

void job_fail(int8_t by)
{
    news_n = 0;
    if (g_voy.job.st & JOB_FREE) {
        g_voy.job.st = 0;
        return;
    }
    stand_move(g_voy.job.who, by);
    job_end();
}

void job_lost(void)
{
    if (!g_voy.job.st)
        return;
    if (g_voy.job.st & JOB_FREE) {
        /* Creatures can still be brought, and pirates destroyed */
        if (job_kind() == JOB_PARCEL)
            g_voy.job.st = 0;
        return;
    }
    job_fail(-2);
    map_say = SAY_LOST;
}
