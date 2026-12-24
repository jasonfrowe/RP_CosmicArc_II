/* The pause screen. Resident: it comes up over any mode, and the game goes on where it was. */
#include "input.h"
#include "pause.h"
#include "sfx.h"
#include "video.h"

#define BOX_X 6
#define BOX_Y 10
#define BOX_W 28
#define BOX_H 9

static bool over_msg, quit_sel;

static void draw_choice(bool quit)
{
    const char *s = quit ? "QUIT TO TITLE" : "RESUME";
    bool sel = quit == quit_sel;
    if (over_msg) {
        msg_choice((uint8_t)(1 + quit), s, sel ? C_WHITE : C_GREY, sel);
    } else {
        uint8_t row = (uint8_t)(BOX_Y + 3 + quit * 2), bg = sel ? C_FRAME : C_PANEL;
        txt_fill(BOX_X + 2, row, BOX_W - 4, bg);
        txt_center(row, s, sel ? C_WHITE : C_GREY, bg);
        if (sel) txt_str(BOX_X + 3, row, ">", C_GOLD, bg);
    }
}

void pause_enter(bool over_action, const char *note)
{
    over_msg = over_action;
    quit_sel = false;
    if (over_msg) {
        msg_keep(false);
        msg_choice(0, "PAUSED", C_GOLD, false);
        msg_choice(3, note, C_CYAN, false);
    } else {
        txt_keep(BOX_X, BOX_Y, BOX_W, BOX_H, false);
        txt_fill(BOX_X, BOX_Y, BOX_W, C_PANEL);
        for (uint8_t r = 1; r < BOX_H; r++)
            txt_fill(BOX_X, (uint8_t)(BOX_Y + r), BOX_W, C_PANEL);
        txt_box(BOX_X, BOX_Y, BOX_W, BOX_H, C_CYAN, C_PANEL);
        txt_center(BOX_Y + 1, "PAUSED", C_GOLD, C_PANEL);
        txt_center(BOX_Y + 7, note, C_TEAL, C_PANEL);
    }
    draw_choice(false);
    draw_choice(true);
    sfx_play(SFX_BLIP, SFX_PRI_LOW);
}

pause_action_t pause_update(void)
{
    if (in_pressed & (IN_UP | IN_DOWN)) {
        quit_sel = !quit_sel;
        draw_choice(false);
        draw_choice(true);
        sfx_play(SFX_BLIP, SFX_PRI_LOW);
    }
    bool chosen = in_pressed & IN_A;
    if (chosen && quit_sel) {
        sfx_play(SFX_BLIP, SFX_PRI_LOW);
        return PAUSE_QUIT;
    }
    if (!chosen && !(in_pressed & (IN_B | IN_START)))
        return PAUSE_STAY;
    if (over_msg) msg_keep(true);
    else txt_keep(BOX_X, BOX_Y, BOX_W, BOX_H, true);
    sfx_play(SFX_BLIP, SFX_PRI_LOW);
    return PAUSE_RESUME;
}
