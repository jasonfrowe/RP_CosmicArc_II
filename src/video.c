#include <fcntl.h>
#include <rp6502.h>
#include <string.h>
#include <unistd.h>
#include "galaxy.h"
#include "game.h"
#include "math_fixed.h"
#include "gen/assets.h"
#include "video.h"

#ifndef SEEK_SET
#define SEEK_SET 0
#endif

#define SPR_HIDDEN_Y (-64)
#define PIC_Y 24

mode5_csprite_t spr[SPR_TOTAL_COUNT];

static bool spr_dirty;
static uint8_t msg_timer;
static mode2_config_t bg0_cfg, bg1_cfg, hud_top_bg_cfg, hud_bot_bg_cfg;
static bool scroll_dirty;

/* What's on screen, and what the next video_commit() is to show. */
static vid_mode_t shown, coming;

/* The backdrop in XRAM: its record in ROM:backdrops.bin. A picture of the story's takes its place. */
#define BACK_NONE 0xFFu
static uint8_t back_in = BACK_NONE;

static void put_cell(mode1_4bpp_data_t *c, uint8_t ch, uint8_t fg, uint8_t bg)
{
    c->glyph_code = ch;
    c->bg_fg_index = (uint8_t)(((bg & 0x0Fu) << 4) | (fg & 0x0Fu));
}

static void write_mode1_cfg(uint16_t addr, int16_t y, int16_t w, int16_t h, uint16_t data)
{
    mode1_config_t cfg = {
        .x_wrap = false,
        .y_wrap = false,
        .x_pos_px = 0,
        .y_pos_px = y,
        .width_chars = w,
        .height_chars = h,
        .xram_data_ptr = data,
        .xram_palette_ptr = PAL_ADDR(PAL_HUD),
        .xram_font_ptr = 0xFFFFu, /* Built-in CP437 8x8 font */
    };
    xram0_write(addr, &cfg, sizeof(cfg));
}

static mode1_4bpp_data_t txt_row_tmp[TXT_COLS];

/* The 40x30 text screen is drawn here. Each video_commit() sends what was drawn since the last,
 * from txt_lo up to txt_hi in each row, so a screen cleared and drawn again never shows half done. */
static mode1_4bpp_data_t txt_buf[TXT_ROWS][TXT_COLS];
static uint8_t txt_lo[TXT_ROWS], txt_hi[TXT_ROWS];
static bool txt_dirty;

void video_init(void)
{
    xreg_vga_canvas(CANVAS_320X240);

    /* Palettes are preloaded into XRAM_PALETTES by RP6502 ROM asset loader */

    /* Init text configs */
    write_mode1_cfg(XRAM_TXT_CONFIG, 0, TXT_COLS, TXT_ROWS, XRAM_TXT);
    write_mode1_cfg(XRAM_HUD_TOP_CONFIG, 0, TXT_COLS, HUD_TOP_ROWS, XRAM_HUD_TOP);
    write_mode1_cfg(XRAM_HUD_BOT_CONFIG, 224, TXT_COLS, HUD_BOT_ROWS, XRAM_HUD_BOT);
    write_mode1_cfg(XRAM_MSG_CONFIG, MSG_Y, TXT_COLS, MSG_ROWS, XRAM_MSG);

    /* Init 4bpp graphical HUD tilemap configs */
    hud_top_bg_cfg.x_wrap = false;
    hud_top_bg_cfg.y_wrap = false;
    hud_top_bg_cfg.x_pos_px = 0;
    hud_top_bg_cfg.y_pos_px = 0;
    hud_top_bg_cfg.width_tiles = TXT_COLS;
    hud_top_bg_cfg.height_tiles = HUD_TOP_ROWS;
    hud_top_bg_cfg.xram_data_ptr = XRAM_MAP_HUD_TOP;
    hud_top_bg_cfg.xram_palette_ptr = PAL_ADDR(PAL_HUD);
    hud_top_bg_cfg.xram_tile_ptr = XRAM_TILES_HUD;
    xram0_write(XRAM_HUD_TOP_BG_CFG, &hud_top_bg_cfg, sizeof(hud_top_bg_cfg));

    hud_bot_bg_cfg = hud_top_bg_cfg;
    hud_bot_bg_cfg.y_pos_px = 224;
    hud_bot_bg_cfg.xram_data_ptr = XRAM_MAP_HUD_BOT;
    xram0_write(XRAM_HUD_BOT_BG_CFG, &hud_bot_bg_cfg, sizeof(hud_bot_bg_cfg));

    spr_hide_all();
    txt_clear(C_TRANS);
    hud_top_clear();
    hud_bot_clear();
    msg_clear();
    video_commit();
}

uint8_t video_region(void)
{
    return (uint8_t)(BACK_REGION + sec_tier(g_voy.sector));
}

/* Off the screen only: it takes a few frames. */
static void load_backdrop(uint8_t which)
{
    if (which == back_in)
        return;
    int fd = open("ROM:backdrops.bin", O_RDONLY);
    if (fd < 0)
        return;
    lseek(fd, (long)which * (long)BACKDROP_BYTES, SEEK_SET);
    /* A read is of 32K at most */
    read_xram(XRAM_BACK_PAL, BACKDROP_BYTES / 2, fd);
    read_xram(XRAM_BACK_PAL + BACKDROP_BYTES / 2, BACKDROP_BYTES / 2, fd);
    close(fd);
    back_in = which;
}

static void __attribute__((noinline)) vga_m2(uint8_t opt, uint16_t cfg, uint8_t plane, int16_t y0, int16_t y1)
{
    xreg_vga_mode2(opt, cfg, plane, y0, y1);
}

static void __attribute__((noinline)) vga_m1(uint16_t cfg, uint8_t plane, int16_t y0, int16_t y1)
{
    xreg_vga_mode1(MODE1_4BPP | MODE1_8X8, cfg, plane, y0, y1);
}

static void __attribute__((noinline)) set_bg_cfg(mode2_config_t *c, uint16_t addr,
    bool xw, int16_t y, int16_t wt, int16_t ht, uint16_t data, uint16_t pal, uint16_t tiles)
{
    c->x_wrap = xw;
    c->y_wrap = false;
    c->x_pos_px = 0;
    c->y_pos_px = y;
    c->width_tiles = wt;
    c->height_tiles = ht;
    c->xram_data_ptr = data;
    c->xram_palette_ptr = pal;
    c->xram_tile_ptr = tiles;
    xram0_write(addr, c, sizeof(*c));
}

/* The new screen stays off until the next video_commit(), so that the caller has filled its
 * maps by then: shown at once, the last screen's map would be drawn in the new one's tiles. */
void video_set_mode(vid_mode_t mode, uint8_t back)
{
    spr_hide_all();
    coming = mode;
    bool same = mode != VID_MODE_PICTURE && back == back_in;
    if (same && mode == shown && mode == VID_MODE_MENU)
        return; /* only the text changes */
    if (same && ((shown == VID_MODE_MENU && mode == VID_MODE_CHART) || (shown == VID_MODE_CHART && mode == VID_MODE_MENU))) {
        /* Neither draws in what the other shows: the old one stays up until the new one is ready */
    } else {
        xreg_vga_canvas(CANVAS_320X240); /* turns every plane off */
        shown = VID_MODE_NONE;
    }
    msg_clear();

    if (mode == VID_MODE_PICTURE) {
        mode3_config_t cfg = {
            .y_pos_px = PIC_Y,
            .width_px = PIC_W,
            .height_px = PIC_H,
            .xram_data_ptr = XRAM_PIC,
            .xram_palette_ptr = XRAM_PIC_PAL,
        };
        xram0_write(XRAM_PIC_CONFIG, &cfg, sizeof(cfg));
        back_in = BACK_NONE;
        return;
    }

    load_backdrop(back);
    if (mode == VID_MODE_PLANET) {
        set_bg_cfg(&bg0_cfg, XRAM_BG0_CONFIG, true, 16, SKY_COLS, SKY_ROWS,
                   XRAM_MAP_BACK, XRAM_BACK_PAL, XRAM_TILES_SKY);
        set_bg_cfg(&bg1_cfg, XRAM_BG1_CONFIG, true, 16, GROUND_COLS, GROUND_ROWS,
                   XRAM_MAP_GROUND, XRAM_BACK_PAL, XRAM_TILES_GROUND);
    } else {
        set_bg_cfg(&bg0_cfg, XRAM_BG0_CONFIG, false, 0, SPACE_COLS, SPACE_ROWS,
                   XRAM_MAP_BACK, XRAM_BACK_PAL, XRAM_TILES_SPACE);
        if (mode == VID_MODE_CHART)
            set_bg_cfg(&bg1_cfg, XRAM_BG1_CONFIG, false, 32, TXT_COLS, CHART_ROWS,
                       XRAM_MAP_CHART, PAL_ADDR(PAL_HUD), XRAM_TILES_HUD);
    }
}

#define M2_HUD    (MODE2_4BPP | MODE2_8X8)
#define M2_BACK   (MODE2_8BPP | MODE2_16X16)
#define M2_GROUND (MODE2_8BPP | MODE2_8X8)

static void show_planes(vid_mode_t mode)
{
    if (mode == VID_MODE_MENU) {
        vga_m2(M2_BACK, XRAM_BG0_CONFIG, 0, 0, SCREEN_H);
        xreg_vga_mode5(MODE5_CUSTOM, XRAM_SPR, SPR_TOTAL_COUNT, 1, 0, SCREEN_H);
        vga_m1(XRAM_TXT_CONFIG, 2, 0, SCREEN_H);
    } else if (mode == VID_MODE_CHART) {
        vga_m2(M2_BACK, XRAM_BG0_CONFIG, 0, 0, SCREEN_H);
        vga_m2(M2_HUD, XRAM_BG1_CONFIG, 1, 32, 168);
        vga_m1(XRAM_TXT_CONFIG, 2, 0, SCREEN_H);
    } else if (mode == VID_MODE_PICTURE) {
        xreg_vga_mode3(MODE3_8BPP, XRAM_PIC_CONFIG, 0, PIC_Y, PIC_Y + PIC_H);
        vga_m1(XRAM_TXT_CONFIG, 2, 0, SCREEN_H);
    } else if (mode == VID_MODE_SPACE) {
        vga_m2(M2_HUD, XRAM_HUD_TOP_BG_CFG, 0, 0, 16);
        vga_m2(M2_BACK, XRAM_BG0_CONFIG, 0, 16, SCREEN_H);
        xreg_vga_mode5(MODE5_CUSTOM, XRAM_SPR, SPR_TOTAL_COUNT, 1, 16, SCREEN_H);
        vga_m1(XRAM_HUD_TOP_CONFIG, 2, 0, 16);
        vga_m1(XRAM_MSG_CONFIG, 2, MSG_Y, MSG_Y + MSG_ROWS * 8);
    } else if (mode == VID_MODE_PLANET) {
        vga_m2(M2_HUD, XRAM_HUD_TOP_BG_CFG, 0, 0, 16);
        vga_m2(M2_BACK, XRAM_BG0_CONFIG, 0, 16, 224);
        vga_m2(M2_HUD, XRAM_HUD_BOT_BG_CFG, 0, 224, 240);
        vga_m2(M2_GROUND, XRAM_BG1_CONFIG, 1, 16, 224);
        xreg_vga_mode5(MODE5_CUSTOM, XRAM_SPR, SPR_TOTAL_COUNT, 2, 16, 224);
        vga_m1(XRAM_HUD_TOP_CONFIG, 2, 0, 16);
        vga_m1(XRAM_HUD_BOT_CONFIG, 2, 224, 240);
        vga_m1(XRAM_MSG_CONFIG, 2, MSG_Y, MSG_Y + MSG_ROWS * 8);
    }
}

void video_set_planet_scroll(int16_t cam_x)
{
    int16_t sx0 = (int16_t)(-(cam_x >> 1));
    int16_t sx1 = (int16_t)(-cam_x);
    if (sx0 != bg0_cfg.x_pos_px || sx1 != bg1_cfg.x_pos_px) {
        bg0_cfg.x_pos_px = sx0;
        bg1_cfg.x_pos_px = sx1;
        scroll_dirty = true;
    }
}

void video_twinkle_stars(uint8_t frame)
{
    if ((frame & 7u) != 0 || back_in == BACK_NONE)
        return;
    /* Colours 1 to 4 of every backdrop: the stars that backdrops.py's TWINKLE marks */
    static const uint16_t tw[4] = {
        0xFFFFu, /* white */
        0xD6B5u, /* fading */
        0x7BAFu, /* dim, blue */
        0xC631u, /* coming back */
    };
    uint8_t p = (frame >> 3) & 3u;
    uint16_t c[4];
    for (uint8_t i = 0; i < 4; i++)
        c[i] = tw[(i + p) & 3u];
    xram0_write((uint16_t)(XRAM_BACK_PAL + 2u), c, sizeof(c));
}

static void txt_send(void)
{
    uint16_t to = XRAM_TXT;
    for (uint8_t r = 0; r < TXT_ROWS; r++, to += sizeof(txt_buf[0])) {
        uint8_t lo = txt_lo[r], hi = txt_hi[r];
        if (lo >= hi) continue;
        xram0_write((uint16_t)(to + lo * 2u), &txt_buf[r][lo], (uint16_t)((hi - lo) * 2u));
        txt_lo[r] = TXT_COLS;
        txt_hi[r] = 0;
    }
    txt_dirty = false;
}

void video_commit(void)
{
    if (txt_dirty)
        txt_send();
    if (spr_dirty) {
        xram0_write(XRAM_SPR, spr, sizeof(spr));
        spr_dirty = false;
    }
    if (scroll_dirty) {
        xram0_write((uint16_t)(XRAM_BG0_CONFIG + offsetof(mode2_config_t, x_pos_px)),
                    &bg0_cfg.x_pos_px, 2);
        xram0_write((uint16_t)(XRAM_BG1_CONFIG + offsetof(mode2_config_t, x_pos_px)),
                    &bg1_cfg.x_pos_px, 2);
        scroll_dirty = false;
    }
    if (coming != VID_MODE_NONE) {
        if (coming != shown) {
            if (shown != VID_MODE_NONE)
                xreg_vga_canvas(CANVAS_320X240);
            show_planes(coming);
        }
        shown = coming;
        coming = VID_MODE_NONE;
    }
}

/* ------------------------------------------------------------------ */
/* Sprites                                                            */
/* ------------------------------------------------------------------ */

void spr_hide_all(void)
{
    for (uint8_t i = 0; i < SPR_TOTAL_COUNT; i++) {
        spr[i].x_pos_px = 0;
        spr[i].y_pos_px = SPR_HIDDEN_Y;
        spr[i].xram_sprite_ptr = XRAM_IMG_ROCK_S;
        spr[i].palette_ptr = PAL_ADDR(PAL_ROCK);
        spr[i].width_height = MODE5_SIZE(8, 8);
        spr[i].options = MODE5_4BPP;
    }
    spr_dirty = true;
}

void spr_hide(uint8_t idx)
{
    if (idx < SPR_TOTAL_COUNT) {
        spr[idx].y_pos_px = SPR_HIDDEN_Y;
        spr_dirty = true;
    }
}

void spr_place(uint8_t idx, uint16_t img_addr, uint8_t pal, uint8_t wh,
               uint8_t opt, int16_t x, int16_t y)
{
    if (idx >= SPR_TOTAL_COUNT)
        return;
    mode5_csprite_t *s = &spr[idx];
    if (x <= -64 || x >= SCREEN_W || y <= -64 || y >= SCREEN_H) {
        s->y_pos_px = SPR_HIDDEN_Y;
    } else {
        s->x_pos_px = x;
        s->y_pos_px = y;
        s->xram_sprite_ptr = img_addr;
        s->palette_ptr = PAL_ADDR(pal);
        s->width_height = wh;
        s->options = opt;
    }
    spr_dirty = true;
}

void ark_place(uint8_t idx, int16_t x, int16_t y, uint8_t frame)
{
    spr_place(idx, XRAM_IMG_ARK, PAL_HULL_0, MODE5_SIZE(ARK_W, ARK_H), MODE5_8BPP, x, y);
    if ((frame & 7u) != 0)
        return;
    /* Colours 1 to 4 are her lights along the rim, in turn */
    static const uint16_t light[4] = { 0x5E3Fu, 0x2BF9u, 0x19EEu, 0x19EEu };
    uint16_t c[4];
    for (uint8_t i = 0; i < 4; i++)
        c[i] = light[(uint8_t)((frame >> 3) - i) & 3u];
    xram0_write((uint16_t)(PAL_ADDR(PAL_HULL_0) + 2u), c, sizeof(c));
}

/* ------------------------------------------------------------------ */
/* Number formatting helper                                           */
/* ------------------------------------------------------------------ */

static void fmt_u32(char *buf, uint32_t val, uint8_t width)
{
    /* By subtracting: a 32-bit division for each digit was most of the work of a screen */
    static const uint32_t tens[10] = {
        1000000000u, 100000000u, 10000000u, 1000000u, 100000u, 10000u, 1000u, 100u, 10u, 1u
    };
    for (uint8_t i = 0; i < 10; i++) {
        char c = '0';
        while (val >= tens[i]) {
            val -= tens[i];
            c++;
        }
        if (i >= (uint8_t)(10 - width)) *buf++ = c;
    }
    *buf = '\0';
}

/* ------------------------------------------------------------------ */
/* Fullscreen 40x30 text, into txt_buf                                */
/* ------------------------------------------------------------------ */

/* The cells from col on in a row, w of which are about to be written */
static mode1_4bpp_data_t *__attribute__((noinline)) txt_cells(uint8_t col, uint8_t row, uint8_t w)
{
    uint8_t end = (uint8_t)(col + w);
    if (col < txt_lo[row]) txt_lo[row] = col;
    if (end > txt_hi[row]) txt_hi[row] = end;
    txt_dirty = true;
    return &txt_buf[row][col];
}

static void __attribute__((noinline)) txt_run(uint8_t col, uint8_t row, uint8_t w, uint8_t ch, uint8_t fg, uint8_t bg)
{
    if (row >= TXT_ROWS || col >= TXT_COLS) return;
    if ((uint8_t)(col + w) > TXT_COLS) w = (uint8_t)(TXT_COLS - col);
    if (!w) return;
    uint8_t *p = (uint8_t *)txt_cells(col, row, w);
    uint8_t ink = (uint8_t)((bg << 4) | (fg & 0x0Fu));
    w <<= 1;
    for (uint8_t i = 0; i < w; i += 2) {
        p[i] = ch;
        p[(uint8_t)(i + 1)] = ink;
    }
}

void txt_fill(uint8_t col, uint8_t row, uint8_t w, uint8_t bg)
{
    txt_run(col, row, w, ' ', C_WHITE, bg);
}

void txt_clear(uint8_t bg)
{
    for (uint8_t r = 0; r < TXT_ROWS; r++)
        txt_fill(0, r, TXT_COLS, bg);
}

void txt_put(uint8_t col, uint8_t row, uint8_t ch, uint8_t fg, uint8_t bg)
{
    if (col < TXT_COLS && row < TXT_ROWS)
        put_cell(txt_cells(col, row, 1), ch, fg, bg);
}

void txt_str(uint8_t col, uint8_t row, const char *s, uint8_t fg, uint8_t bg)
{
    if (row >= TXT_ROWS || col >= TXT_COLS) return;
    uint8_t n = 0, room = (uint8_t)(TXT_COLS - col);
    while (n < room && s[n]) n++;
    if (!n) return;
    uint8_t *p = (uint8_t *)txt_cells(col, row, n);
    uint8_t ink = (uint8_t)((bg << 4) | (fg & 0x0Fu));
    for (uint8_t i = 0, at = 0; i < n; i++) {
        p[at++] = (uint8_t)s[i];
        p[at++] = ink;
    }
}

void txt_center(uint8_t row, const char *s, uint8_t fg, uint8_t bg)
{
    uint8_t len = (uint8_t)strlen(s);
    uint8_t col = (len < TXT_COLS) ? (uint8_t)((TXT_COLS - len) / 2u) : 0;
    txt_str(col, row, s, fg, bg);
}

void txt_num(uint8_t col, uint8_t row, uint32_t val, uint8_t width, uint8_t fg, uint8_t bg)
{
    char buf[12];
    fmt_u32(buf, val, width);
    txt_str(col, row, buf, fg, bg);
}

void txt_box(uint8_t x, uint8_t y, uint8_t w, uint8_t h, uint8_t fg, uint8_t bg)
{
    if (w < 2 || h < 2) return;
    uint8_t right = (uint8_t)(x + w - 1), last = (uint8_t)(y + h - 1);
    for (uint8_t r = y; r <= last; r++) {
        bool top = (r == y), edge = top || r == last;
        txt_run((uint8_t)(x + 1), r, (uint8_t)(w - 2), edge ? 196 : ' ', fg, bg);
        txt_put(x, r, top ? 218 : (edge ? 192 : 179), fg, bg);
        txt_put(right, r, top ? 191 : (edge ? 217 : 179), fg, bg);
    }
}

/* ------------------------------------------------------------------ */
/* HUD Top / Bottom (Direct XRAM 4bpp Tile Panel + Mode 1 Overlay)    */
/* ------------------------------------------------------------------ */

static void __attribute__((noinline)) hud_clear_ex(uint8_t is_bot)
{
    uint16_t map_base = is_bot ? XRAM_MAP_HUD_BOT : XRAM_MAP_HUD_TOP;
    uint16_t txt_base = is_bot ? XRAM_HUD_BOT : XRAM_HUD_TOP;
    uint8_t *row = (uint8_t *)txt_row_tmp;
    memset(row, is_bot ? HT_BOT_RIM : HT_PANEL, TXT_COLS);
    xram0_write(map_base, row, TXT_COLS);
    memset(row, is_bot ? HT_PANEL : HT_TOP_RIM, TXT_COLS);
    xram0_write((uint16_t)(map_base + TXT_COLS), row, TXT_COLS);
    for (uint8_t c = 0; c < TXT_COLS; c++)
        put_cell(&txt_row_tmp[c], ' ', C_WHITE, C_TRANS);
    xram0_write(txt_base, txt_row_tmp, sizeof(txt_row_tmp));
    xram0_write((uint16_t)(txt_base + TXT_COLS * 2u), txt_row_tmp, sizeof(txt_row_tmp));
}

static void __attribute__((noinline)) hud_tile_ex(uint8_t is_bot, uint8_t col, uint8_t row, uint8_t tile)
{
    uint16_t map_base = is_bot ? XRAM_MAP_HUD_BOT : XRAM_MAP_HUD_TOP;
    if (col < TXT_COLS && row < 2u)
        xram0_poke8((uint16_t)(map_base + (uint16_t)row * TXT_COLS + col), tile);
}

static void __attribute__((noinline)) hud_put_ex(uint8_t is_bot, uint8_t col, uint8_t row, uint8_t ch, uint8_t fg, uint8_t bg)
{
    uint16_t txt_base = is_bot ? XRAM_HUD_BOT : XRAM_HUD_TOP;
    if (col < TXT_COLS && row < 2u) {
        mode1_4bpp_data_t cell;
        put_cell(&cell, ch, fg, bg);
        xram0_write((uint16_t)(txt_base + ((uint16_t)row * TXT_COLS + col) * 2u), &cell, 2);
    }
}

static void __attribute__((noinline)) hud_str_ex(uint8_t is_bot, uint8_t col, uint8_t row, const char *s, uint8_t fg)
{
    uint16_t txt_base = is_bot ? XRAM_HUD_BOT : XRAM_HUD_TOP;
    if (row >= 2u || col >= TXT_COLS) return;
    uint8_t n = 0;
    while (*s && (uint8_t)(col + n) < TXT_COLS)
        put_cell(&txt_row_tmp[n++], (uint8_t)*s++, fg, C_TRANS);
    if (n)
        xram0_write((uint16_t)(txt_base + ((uint16_t)row * TXT_COLS + col) * 2u), txt_row_tmp, (uint16_t)n * 2u);
}

static void __attribute__((noinline)) hud_bar_ex(uint8_t is_bot, uint8_t col, uint8_t row, uint8_t cells,
                       uint8_t val, uint8_t maxv, bool is_cyan)
{
    uint16_t map_base = is_bot ? XRAM_MAP_HUD_BOT : XRAM_MAP_HUD_TOP;
    if (row >= 2u || col >= TXT_COLS) return;
    if (maxv == 0) maxv = 1;
    uint16_t steps = (uint16_t)val * cells * 4u / maxv;
    uint8_t base = is_cyan ? HT_BAR_CYAN :
                   (((uint16_t)val * 4u <= maxv) ? HT_BAR_RED :
                   (((uint16_t)val * 2u <= maxv) ? HT_BAR_GOLD : HT_BAR_GREEN));
    uint8_t *tiles = (uint8_t *)txt_row_tmp;
    uint8_t n = 0;
    for (uint8_t i = 0; i < cells && (uint8_t)(col + i) < TXT_COLS; i++) {
        if (steps >= 4) {
            tiles[n++] = (uint8_t)(base + 3u);
            steps -= 4;
        } else if (steps > 0) {
            tiles[n++] = (uint8_t)(base + steps - 1u);
            steps = 0;
        } else {
            tiles[n++] = HT_BAR_EMPTY;
        }
    }
    if (n)
        xram0_write((uint16_t)(map_base + (uint16_t)row * TXT_COLS + col), tiles, n);
}

void hud_top_clear(void) { hud_clear_ex(0); }
void hud_top_tile(uint8_t col, uint8_t row, uint8_t tile) { hud_tile_ex(0, col, row, tile); }
void hud_top_put(uint8_t col, uint8_t row, uint8_t ch, uint8_t fg, uint8_t bg) { hud_put_ex(0, col, row, ch, fg, bg); }
void hud_top_str(uint8_t col, uint8_t row, const char *s, uint8_t fg) { hud_str_ex(0, col, row, s, fg); }
void hud_top_num(uint8_t col, uint8_t row, uint32_t val, uint8_t width, uint8_t fg)
{
    char buf[12];
    fmt_u32(buf, val, width);
    hud_str_ex(0, col, row, buf, fg);
}
void hud_top_bar(uint8_t col, uint8_t row, uint8_t cells, uint8_t val, uint8_t maxv, bool is_cyan)
{
    hud_bar_ex(0, col, row, cells, val, maxv, is_cyan);
}

void hud_bot_clear(void) { hud_clear_ex(1); }
void hud_bot_tile(uint8_t col, uint8_t row, uint8_t tile) { hud_tile_ex(1, col, row, tile); }
void hud_bot_put(uint8_t col, uint8_t row, uint8_t ch, uint8_t fg, uint8_t bg) { hud_put_ex(1, col, row, ch, fg, bg); }
void hud_bot_str(uint8_t col, uint8_t row, const char *s, uint8_t fg) { hud_str_ex(1, col, row, s, fg); }
void hud_bot_bar(uint8_t col, uint8_t row, uint8_t cells, uint8_t val, uint8_t maxv, bool is_cyan)
{
    hud_bar_ex(1, col, row, cells, val, maxv, is_cyan);
}

void chart_bg_clear(void)
{
    uint8_t *row = (uint8_t *)txt_row_tmp;
    memset(row, HT_CH_EMPTY_T, TXT_COLS);
    for (uint8_t r = 0; r < 17; r++)
        xram0_write((uint16_t)(XRAM_MAP_CHART + (uint16_t)r * TXT_COLS), row, TXT_COLS);
}

void chart_bg_tile(uint8_t col, uint8_t row, uint8_t tile)
{
    if (col < TXT_COLS && row < 17)
        xram0_poke8((uint16_t)(XRAM_MAP_CHART + (uint16_t)row * TXT_COLS + col), tile);
}

uint8_t chart_bg_get(uint8_t col, uint8_t row)
{
    if (col < TXT_COLS && row < 17)
        return xram0_peek8((uint16_t)(XRAM_MAP_CHART + (uint16_t)row * TXT_COLS + col));
    return HT_CH_EMPTY_T;
}

void msg_clear(void)
{
    for (uint8_t c = 0; c < TXT_COLS; c++)
        put_cell(&txt_row_tmp[c], ' ', C_WHITE, C_TRANS);
    for (uint8_t r = 0; r < MSG_ROWS; r++)
        xram0_write((uint16_t)(XRAM_MSG + (uint16_t)r * TXT_COLS * 2u), txt_row_tmp, sizeof(txt_row_tmp));
    msg_timer = 0;
}

void msg_center(uint8_t row, const char *s, uint8_t fg)
{
    if (row >= MSG_ROWS) return;
    for (uint8_t c = 0; c < TXT_COLS; c++)
        put_cell(&txt_row_tmp[c], ' ', C_WHITE, C_TRANS);
    uint8_t len = (uint8_t)strlen(s);
    if (len > 0) {
        uint8_t pad_len = (uint8_t)(len + 4u);
        uint8_t col = (pad_len < TXT_COLS) ? (uint8_t)((TXT_COLS - pad_len) / 2u) : 0;
        if (pad_len < TXT_COLS) {
            put_cell(&txt_row_tmp[col], 17, C_CYAN, C_FRAME);
            put_cell(&txt_row_tmp[col + 1], ' ', fg, C_PANEL);
            for (uint8_t i = 0; i < len; i++)
                put_cell(&txt_row_tmp[col + 2 + i], (uint8_t)s[i], fg, C_PANEL);
            put_cell(&txt_row_tmp[col + 2 + len], ' ', fg, C_PANEL);
            put_cell(&txt_row_tmp[col + 3 + len], 16, C_CYAN, C_FRAME);
        } else {
            for (uint8_t i = 0; i < len && i < TXT_COLS; i++)
                put_cell(&txt_row_tmp[i], (uint8_t)s[i], fg, C_PANEL);
        }
    }
    xram0_write((uint16_t)(XRAM_MSG + (uint16_t)row * TXT_COLS * 2u), txt_row_tmp, sizeof(txt_row_tmp));
}

void msg_choice(uint8_t row, const char *s, uint8_t fg, bool arrows)
{
    msg_center(row, s, fg);
    if (arrows) return;
    for (uint8_t c = 0; c < TXT_COLS; c++)
        if ((txt_row_tmp[c].bg_fg_index >> 4) == C_FRAME)
            put_cell(&txt_row_tmp[c], ' ', C_WHITE, C_TRANS);
    xram0_write((uint16_t)(XRAM_MSG + (uint16_t)row * TXT_COLS * 2u), txt_row_tmp, sizeof(txt_row_tmp));
}

static mode1_4bpp_data_t kept[MSG_ROWS * TXT_COLS > 28 * 9 ? MSG_ROWS * TXT_COLS : 28 * 9];

void txt_keep(uint8_t x, uint8_t y, uint8_t w, uint8_t h, bool back)
{
    mode1_4bpp_data_t *k = kept;
    for (uint8_t r = y; r < y + h; r++)
        for (uint8_t c = x; c < x + w; c++, k++) {
            if (back) txt_put(c, r, k->glyph_code, k->bg_fg_index & 15u, k->bg_fg_index >> 4);
            else *k = txt_buf[r][c];
        }
}

void msg_keep(bool back)
{
    if (back) xram0_write(XRAM_MSG, kept, MSG_ROWS * TXT_COLS * 2u);
    else xram0_read(kept, XRAM_MSG, MSG_ROWS * TXT_COLS * 2u);
}

vid_mode_t video_mode(void)
{
    return shown;
}

void msg_flash(const char *s, uint8_t fg, uint8_t frames)
{
    msg_center(1, s, fg);
    msg_timer = frames;
}

void msg_tick(void)
{
    if (msg_timer && --msg_timer == 0)
        msg_clear();
}
