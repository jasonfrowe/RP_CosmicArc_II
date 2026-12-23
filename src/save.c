#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>
#include "game.h"
#include "save.h"

bool save_failed;
char save_path[] = "SAVE:ca2_s0.dat";
char save_new_path[] = "SAVE:ca2_s0.new";

void save_name(uint8_t slot)
{
    save_path[10] = save_new_path[10] = (char)('0' + (slot < SAVE_SLOTS ? slot : 0));
}

uint16_t save_sum(uint16_t size)
{
    const uint8_t *p = (const uint8_t *)&g_voy;
    uint8_t a = 1, b = 0;
    while (size--) {
        a = (uint8_t)(a + *p++);
        b = (uint8_t)(b + a);
    }
    return (uint16_t)(a | ((uint16_t)b << 8));
}

/* As the RP6502 docs advise (Saves): write a new file, store it, then rename it over the old. */
__attribute__((noinline)) bool save_write(uint8_t slot)
{
    save_head_t h = { SAVE_MAGIC, SAVE_VERSION, 0, sizeof(g_voy), save_sum(sizeof(g_voy)) };
    save_name(slot);
    save_failed = true;
    int fd = open(save_new_path, O_WRONLY | O_CREAT | O_TRUNC);
    if (fd < 0)
        return false;
    bool ok = write(fd, &h, sizeof(h)) == (int)sizeof(h)
           && write(fd, &g_voy, sizeof(g_voy)) == (int)sizeof(g_voy)
           && syncfs(fd) == 0;
    if (close(fd) < 0)
        ok = false;
    if (ok && rename(save_new_path, save_path) == 0)
        save_failed = false;
    return !save_failed;
}
