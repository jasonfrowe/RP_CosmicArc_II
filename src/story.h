/* The story, as the TALK tab tells it. In the starport's overlay, but for the ST_* values,
 * which people.c needs too. */

#ifndef STORY_H
#define STORY_H

#include <stdbool.h>
#include <stdint.h>

/* voyage_t's story: the step it's at. Each waits for one person: see story.c */
#define ST_HUNTED 7  /* from here until the lens is had, Lady Zill hunts the Relic */
#define ST_DEAL   9  /* she'd sell the lens */
#define ST_LENS   10 /* had */
#define ST_END    12 /* the Ark has called */

/* voyage_t's relic_buyer: who last had it of the player (relic_state 2) */
enum { BUYER_1X, BUYER_PORT, BUYER_ZILL }; /* 1.0's ports took it, with no choice given */

typedef struct {
    char title[39], line[4][39];
} page_t;
const page_t *story_read(uint8_t moment, uint8_t page); /* into g_arena */

bool    story_check(uint8_t who);  /* has the story something for this person to say now? */
void    story_open(void);          /* TALK's turned to: her deals may be offered again */
void    story_papers(void);        /* the opening's third part, Oma Brisk's */
void    story_cast(void);          /* the true ending's second: everyone comes aboard */
bool    story_modal(void);         /* in one of those: no leaving, and no other tabs */
uint8_t story_who(uint8_t who);    /* whose portrait: the one coming aboard, or who */
void    story_draw(uint8_t who);   /* rows 13-17 of the TALK box */
uint8_t story_lines(void);
const char *story_line(uint8_t idx);
bool    story_asks(uint8_t idx);   /* the line is a question: SURE? */
void    story_moved(void);         /* the cursor has: the question's dropped */
bool    story_act(uint8_t idx, const char **msg); /* true: told */
const char *story_next(void);      /* what the BIO tab says of it, or NULL */
bool    story_home(void);          /* docked at home with all it takes: the Ark calls */
void    story_end(void);

/* What story_act() leaves for the port to do, once */
enum { THEN_NOTHING, THEN_PORT, THEN_BASKET, THEN_DRAWING_ROOM };
extern uint8_t story_then;

#endif /* STORY_H */
