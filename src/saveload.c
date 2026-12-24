/* Reading, erasing and converting voyages. In the title's overlay: only the slot picker needs it. */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include "game.h"
#include "people.h"
#include "save.h"

#pragma clang section text=".ovlT.text" rodata=".ovlT.rodata"

static uint8_t file_version; /* of the voyage read_file() read */

/* Fill g_voy from a file. Fields its version didn't have are 0. */
static save_status_t read_file(const char *path)
{
    memset(&g_voy, 0, sizeof(g_voy));
    int fd = open(path, O_RDONLY);
    if (fd < 0)
        return (errno == ENOENT) ? SAVE_EMPTY : SAVE_DAMAGED;

    save_status_t st = SAVE_DAMAGED;
    save_head_t h;
    memset(&h, 0, sizeof(h));
    int n = read(fd, &h, sizeof(h));
    if ((n == 4 || n == 0) && h.magic == 0) {
        st = SAVE_EMPTY; /* 1.0 erased a slot by writing four zeros */
    } else if (n == (int)sizeof(h) && h.magic == SAVE_1X_MAGIC) {
        memcpy(&g_voy, &h, sizeof(h));
        /* Ask for more than it should have, so a longer file fails too. */
        n = read(fd, (uint8_t *)&g_voy + sizeof(h), sizeof(g_voy) - sizeof(h));
        if (n == SAVE_1X_SIZE - (int)sizeof(h)) {
            file_version = 1;
            st = SAVE_OK;
        }
    } else if (n == (int)sizeof(h) && h.magic == SAVE_MAGIC) {
        if (h.version > SAVE_VERSION) {
            st = SAVE_NEWER;
        } else if (h.size <= sizeof(g_voy) && read(fd, &g_voy, h.size) == (int)h.size
                   && save_sum(h.size) == h.sum) {
            file_version = h.version;
            st = SAVE_OK;
        }
    }
    close(fd);
    return st;
}

/* Give the fields an older voyage didn't have their values. */
static void upgrade(void)
{
    if (file_version < 2)
        g_voy.galaxy_gen = GX_GEN_1X;
    if (file_version < 3)
        memset(g_voy.stand, STAND_NEW, PEOPLE);
    /* 5's bio_glut starts at 0: what was sold before wasn't counted by kind */
}

static save_status_t read_slot(uint8_t slot)
{
    save_name(slot);
    save_status_t st = read_file(save_path);
    if (st == SAVE_EMPTY || st == SAVE_DAMAGED) {
        /* The last save may have been stopped before its rename. Finish it now:
         * the next save starts by emptying the new file. */
        if (read_file(save_new_path) == SAVE_OK) {
            rename(save_new_path, save_path);
            st = SAVE_OK;
        }
    }
    if (st == SAVE_OK)
        upgrade();
    return st;
}

bool save_read(uint8_t slot)
{
    if (read_slot(slot) != SAVE_OK)
        return false;
    save_failed = false;
    if (file_version < SAVE_VERSION)
        save_write(slot);
    return true;
}

void save_erase(uint8_t slot)
{
    save_name(slot);
    remove(save_new_path); /* first, or it would come back in the old one's place */
    remove(save_path);
}

void save_probe(uint8_t slot, save_info_t *info)
{
    memset(info, 0, sizeof(*info));
    info->status = read_slot(slot);
    if (info->status != SAVE_OK)
        return;
    info->sector = g_voy.sector;
    info->stardate = g_voy.stardate;
    info->credits = g_voy.credits;
    info->ach_count = ach_count();
}
