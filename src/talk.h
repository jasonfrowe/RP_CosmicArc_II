/* The starport's TALK tab: its person, their jobs, amends and keepsakes. For port.c. */

#ifndef TALK_H
#define TALK_H

#include <stdbool.h>
#include <stdint.h>

/* Docked: hands over a parcel for this port, and works out what its person offers.
 * True if there's news of it to show. */
bool        talk_dock(void);
void        talk_open(void);  /* the tab's turned to */
uint8_t     talk_lines(void); /* LEAVE STARPORT's not counted */
void        talk_draw(void);
extern bool talk_paged;       /* talk_act() only turned a page: talk_draw_page() will do */
void        talk_draw_page(void);
void        talk_draw_row(uint8_t idx, bool sel);
extern bool talk_turned;       /* set as something of the story's ends: the cursor goes to the top */
bool        talk_modal(void); /* the story's in the middle of something: no leaving */
void        talk_papers(void); /* the opening's last part */
void        talk_cast(void);   /* the true ending: everyone comes aboard */
void        talk_home(void);   /* and the person here is back */
void        talk_moved(void); /* the cursor has: a question's dropped */
const char *talk_act(uint8_t idx); /* what to say of it, or NULL */
void        talk_thief(void); /* leaving Lady Zill's port */

#endif /* TALK_H */
