/* Title Screen & 3-Slot Save Picker */

#ifndef TITLE_H
#define TITLE_H

typedef enum {
    TITLE_STAY = 0,
    TITLE_GO_VOYAGE,    /* A voyage was started or loaded */
    TITLE_QUICK_SPACE,
    TITLE_QUICK_PLANET
} title_action_t;

void           title_enter(void);
title_action_t title_update(void);

#endif /* TITLE_H */
