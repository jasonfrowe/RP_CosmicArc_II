/* Overlays: each mode's code, loaded from the ROM when the mode starts (overlay.ld) */

#ifndef OVERLAY_H
#define OVERLAY_H

/* Load code<which>.bin, unless it is the one there. */
void overlay_load(char which);

/* A string that goes in the overlay with the code around it. A bare literal stays resident.
 * Not for anything kept after the mode ends: music_play() keeps the track's name. */
#define T(s) (__extension__({ static const char t_[] = s; (const char *)t_; }))

#endif /* OVERLAY_H */
