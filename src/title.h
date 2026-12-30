/* Title Screen & 3-Slot Save Picker */

#ifndef TITLE_H
#define TITLE_H

typedef enum {
    TITLE_STAY = 0,
    TITLE_GO_VOYAGE,    /* A voyage was loaded */
    TITLE_GO_OPENING,   /* A new one was started: the story's opening */
    TITLE_QUICK_SPACE,
    TITLE_QUICK_PLANET,
    TITLE_QUIT
} title_action_t;

void           title_enter(void);
title_action_t title_update(void);

#endif /* TITLE_H */
