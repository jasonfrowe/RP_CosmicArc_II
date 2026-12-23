/* The story's pictures, with their words under them. In the starport's overlay. */

#ifndef SCENE_H
#define SCENE_H

#include <stdbool.h>
#include <stdint.h>
#include "story_gen.h" /* made by the build: SCENE_*, MOMENT_* */

void scene_enter(uint8_t scene);
bool scene_update(void); /* true when it's over: A past its last page, or B */

#endif /* SCENE_H */
