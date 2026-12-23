#include <fcntl.h>
#include <stdint.h>
#include <stdlib.h>
#include <unistd.h>
#include "overlay.h"

void overlay_load(char which)
{
    extern uint8_t __ovl_start[], __ovl_end[];
    static char name[] = "ROM:code0.bin";
    static char loaded;
    if (which == loaded)
        return;
    name[8] = which;
    int fd = open(name, O_RDONLY);
    /* Without its code there is no game to go on with. */
    if (fd < 0 || read(fd, __ovl_start, (size_t)(__ovl_end - __ovl_start)) <= 0)
        exit(1);
    close(fd);
    loaded = which;
}
