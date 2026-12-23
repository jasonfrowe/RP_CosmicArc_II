/* The story's pictures: the 7800's scene.asm. Mode 3, 320 x 96, from ROM:scenes.bin. */
#include <fcntl.h>
#include <rp6502.h>
#include <unistd.h>
#include "input.h"
#include "overlay.h"
#include "scene.h"
#include "sfx.h"
#include "story.h"
#include "video.h"

#pragma clang section text=".ovlD.text" rodata=".ovlD.rodata"

#ifndef SEEK_SET
#define SEEK_SET 0
#endif

#define PIC_SIZE (sizeof(palette256_t) + PIC_BYTES)

static uint8_t scene, scene_page;

static void draw_words(void)
{
    static const uint8_t moment[SCENES] = SCENE_MOMENT_INIT;
    const page_t *p = story_read(moment[scene], scene_page);
    for (uint8_t i = 0; i < 4; i++) {
        uint8_t row = (uint8_t)(17 + i * 2);
        txt_fill(0, row, TXT_COLS, C_TRANS);
        txt_str(1, row, p->line[i], C_WHITE, C_TRANS);
    }
}

void scene_enter(uint8_t which)
{
    scene = which;
    scene_page = 0;
    video_set_mode(VID_MODE_PICTURE, 0);
    txt_clear(C_TRANS);
    int fd = open("ROM:scenes.bin", O_RDONLY);
    if (fd >= 0) {
        lseek(fd, (long)which * PIC_SIZE, SEEK_SET);
        read_xram(XRAM_PIC_PAL, PIC_SIZE, fd);
        close(fd);
    }
    draw_words();
    bool opening = which == SCENE_VAULT || which == SCENE_AWAY;
    txt_center(28, opening ? T("A:GO ON   B:SKIP") : T("A:GO ON"), C_DIM, C_TRANS);
}

bool scene_update(void)
{
    static const uint8_t pages[MOMENTS] = MOMENT_PAGES_INIT;
    static const uint8_t moment[SCENES] = SCENE_MOMENT_INIT;
    if ((in_pressed & IN_B) && (scene == SCENE_VAULT || scene == SCENE_AWAY)) {
        sfx_play(SFX_BLIP, SFX_PRI_LOW);
        return true;
    }
    if (!(in_pressed & (IN_A | IN_START)))
        return false;
    sfx_play(SFX_BLIP, SFX_PRI_LOW);
    if (++scene_page == pages[moment[scene]])
        return true;
    draw_words();
    return false;
}
