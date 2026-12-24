/* Starport Tabbed Menus: Commodities, Bio-Bounty, Shipyard, Safe-Space Bank */

#ifndef PORT_H
#define PORT_H

#include <stdbool.h>

void port_opening(void); /* a new voyage: the story's opening, then docked at sector 1 */
void port_enter(void);
void port_save_soon(void); /* something changed that's worth saving */
bool port_update(void); /* returns true when player leaves port */

#endif /* PORT_H */
