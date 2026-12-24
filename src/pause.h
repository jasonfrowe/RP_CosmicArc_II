/* START, in a voyage or a practice mode: a pause, and the way back to the title */
#ifndef PAUSE_H
#define PAUSE_H

#include <stdbool.h>
#include <stdint.h>

typedef enum { PAUSE_STAY, PAUSE_RESUME, PAUSE_QUIT } pause_action_t;

/* over the action: in a battle or on a planet, whose text is the four lines of the messages.
 * note: what becomes of the voyage, if the player quits; or "" */
void pause_enter(bool over_action, const char *note);
pause_action_t pause_update(void);

#endif /* PAUSE_H */
