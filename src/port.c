#include <string.h>
#include "galaxy.h"
#include "game.h"
#include "input.h"
#include "music.h"
#include "overlay.h"
#include "people.h"
#include "port.h"
#include "save.h"
#include "scene.h"
#include "sfx.h"
#include "story.h"
#include "talk.h"
#include "video.h"

#pragma clang section text=".ovlD.text" rodata=".ovlD.rodata"

enum { TAB_TRADE, TAB_BIO, TAB_YARD, TAB_TALK, TAB_BANK /* safe space only */ };
static uint8_t pt_tab = 0;
static uint8_t pt_who; /* whose port it is */
static uint8_t pt_scene = SCENES; /* the story's picture that's on the screen instead, if one is */
static uint8_t pt_ntabs = 3;
static uint8_t pt_sel = 0;
static uint8_t pt_pidx = 0;
static uint8_t pt_tier = 0;
static uint8_t pt_cls = 0;
static const char *pt_msg = NULL;

static const char COMM_NAMES[3][10] = { "FUEL ORE", "ORGANICS", "EQUIPMENT" };
static const uint16_t    COMM_BASE[3]  = { 20, 30, 50 };
static const uint8_t     TIER_BUY_K[4] = { 75, 84, 94, 103 };
static const uint8_t     EN_PRICE[4]   = { 4, 5, 6, 8 };

static uint8_t *comm_qty_ptr(uint8_t c)
{
    if (c == 0) return &g_voy.ore;
    if (c == 1) return &g_voy.org;
    return &g_voy.eqp;
}

static uint16_t comm_price(uint8_t c)
{
    uint8_t st = g_voy.port_stock[pt_pidx][c];
    uint16_t k;
    if (pt_cls & (1u << c)) {
        /* Port sells (maker): K = 60 - stock */
        k = (st < 60) ? (uint16_t)(60u - st) : 1u;
    } else {
        /* Port buys (taker): K = TIER_BUY_K[tier] - bought */
        uint8_t base_k = TIER_BUY_K[pt_tier];
        k = (base_k > st) ? (uint16_t)(base_k - st) : 15u;
    }
    return (uint16_t)((COMM_BASE[c] * k) / 60u);
}

static uint16_t bio_bounty(uint8_t sp)
{
    uint16_t base = (uint16_t)(((30u + 8u * sp) * (2u + pt_tier)) / 2u);
    uint8_t glut = g_voy.port_glut[pt_pidx];
    bool favour = trusts(pt_who);
    if (glut > 4) glut = 4;
    if (favour && pt_who == WHO_DUVAL) glut = 0; /* they never fall here */
    base -= (base * glut) / 8u;
    if (favour && pt_who == WHO_ZILL) base += base / 4u;
    return base;
}

/* Of a point of energy. Tender Six's favour: half, there */
static uint8_t repair_price(void)
{
    uint8_t p = EN_PRICE[pt_tier];
    return (pt_who == WHO_SIX && trusts(WHO_SIX)) ? p / 2u : p;
}

static uint8_t tab_lines(void)
{
    if (pt_tab == 0) return (g_voy.relic_state == 1) ? 5 : 4; /* 3 commodities, the Relic if aboard + Leave */
    if (pt_tab == 1) return 7; /* 6 species + Leave */
    if (pt_tab == 2) return 4; /* Energy, Hull, Holds + Leave */
    if (pt_tab == TAB_TALK) return (uint8_t)(talk_lines() + !talk_modal());
    return 5;                  /* Dep 100, Dep All, Wdr 100, Wdr All + Leave */
}

static void turn_to(uint8_t tab)
{
    pt_tab = tab;
    pt_sel = 0;
    pt_msg = NULL;
    sfx_play(SFX_BLIP, SFX_PRI_LOW);
    if (tab == TAB_TALK) talk_open();
}

static bool leave(void)
{
    talk_thief();
    save_write(g_save_slot);
    sfx_play(SFX_LAUNCH, SFX_PRI_EVENT);
    return true;
}

static void set_msg(const char *m)
{
    pt_msg = m;
}

static void port_draw_row(uint8_t idx)
{
    uint8_t lidx = (uint8_t)(tab_lines() - 1);
    bool sel = (idx == pt_sel);
    uint8_t bg = sel ? C_FRAME : C_PANEL;

    if (idx == lidx && !(pt_tab == TAB_TALK && talk_modal())) {
        uint8_t r = (pt_tab == TAB_TALK) ? 21 : 19;
        txt_fill(1, r, 38, bg);
        txt_str(1, r, sel ? T(">") : T(" "), C_GOLD, bg);
        txt_str(2, r, T("LEAVE STARPORT"), C_ORANGE, bg);
        return;
    }

    if (pt_tab == TAB_TALK) {
        talk_draw_row(idx, sel);
    } else if (pt_tab == 0 && idx == 3) {
        txt_fill(1, 14, 38, bg);
        txt_str(1, 14, sel ? T(">") : T(" "), C_GOLD, bg);
        txt_str(2, 14, T("THE RELIC"), C_MAGENTA, bg);
        txt_str(13, 14, T("SELL"), C_GOLD, bg);
        txt_str(18, 14, T("$"), C_GOLD, bg);
        txt_num(19, 14, RELIC_PAY, 4, C_WHITE, bg);
        txt_num(31, 14, 1, 2, C_WHITE, bg);
    } else if (pt_tab == 0) {
        uint8_t c = idx;
        uint8_t r = (uint8_t)(8 + c * 2);
        bool sells = (pt_cls & (1u << c)) != 0;
        uint8_t st = g_voy.port_stock[pt_pidx][c];
        uint8_t avail = sells ? st : (uint8_t)(PT_FULL - st);
        uint16_t pr = comm_price(c);
        txt_fill(1, r, 38, bg);
        txt_str(1, r, sel ? T(">") : T(" "), C_GOLD, bg);
        txt_str(2, r, COMM_NAMES[c], C_WHITE, bg);
        txt_str(13, r, sells ? T("BUY ") : T("SELL"), sells ? C_GREEN : C_GOLD, bg);
        txt_str(18, r, T("$"), C_GOLD, bg);
        txt_num(19, r, pr, 3, C_WHITE, bg);
        txt_num(25, r, avail, 2, avail ? C_CYAN : C_RED, bg);
        txt_num(31, r, *comm_qty_ptr(c), 2, C_WHITE, bg);
    } else if (pt_tab == 1) {
        uint8_t i = idx;
        uint8_t r = (uint8_t)(8 + i);
        txt_fill(1, r, 38, bg);
        txt_str(1, r, sel ? T(">") : T(" "), C_GOLD, bg);
        txt_str(2, r, SPECIES_NAMES[i], C_WHITE, bg);
        txt_num(13, r, g_voy.stasis[i], 2, g_voy.stasis[i] ? C_GREEN : C_DIM, bg);
        txt_num(20, r, g_voy.keep[i], 1, g_voy.keep[i] >= 2 ? C_GOLD : C_CYAN, bg);
        txt_str(21, r, T("/2"), C_DIM, bg);
        txt_str(26, r, T("$"), C_GOLD, bg);
        txt_num(27, r, bio_bounty(i), 3, C_WHITE, bg);
        if (job_kind() == JOB_SPEC && i < sizeof(g_voy.job.want) && g_voy.job.want[i]) {
            txt_str(32, r, T("JOB"), C_ORANGE, bg); /* don't sell these */
            txt_num(36, r, g_voy.job.want[i], 1, C_ORANGE, bg);
        }
    } else if (pt_tab == 2) {
        uint8_t i = idx;
        uint8_t r = (uint8_t)(8 + i * 2);
        uint8_t need = (uint8_t)(voy_hull_max() - g_voy.energy);
        uint16_t ecost = (uint16_t)need * repair_price();
        txt_fill(1, r, 38, bg);
        txt_str(1, r, sel ? T(">") : T(" "), C_GOLD, bg);
        if (i == 0) {
            txt_str(2, r, T("RECHARGE ENERGY"), C_GREEN, bg);
            if (need == 0) txt_str(24, r, T("FULL"), C_DIM, bg);
            else { txt_str(23, r, T("$"), C_GOLD, bg); txt_num(24, r, ecost, 4, C_WHITE, bg); }
        } else if (i == 1) {
            txt_str(2, r, T("HULL +5 MAX EN"), C_CYAN, bg);
            if (g_voy.u_hull >= EN_UPS_MAX) txt_str(24, r, T("MAXED"), C_GOLD, bg);
            else { txt_str(23, r, T("$"), C_GOLD, bg); txt_num(24, r, HULL_COST, 4, C_WHITE, bg); }
        } else {
            txt_str(2, r, T("CARGO HOLDS +5"), C_CYAN, bg);
            if (g_voy.u_holds >= 2) txt_str(24, r, T("MAXED"), C_GOLD, bg);
            else { txt_str(23, r, T("$"), C_GOLD, bg); txt_num(24, r, HOLDS_COST, 4, C_WHITE, bg); }
        }
    } else {
        static const char blbl[4][14] = {
            "DEPOSIT $100", "DEPOSIT ALL", "WITHDRAW $100", "WITHDRAW ALL"
        };
        uint8_t r = (uint8_t)(10 + idx);
        txt_fill(1, r, 38, bg);
        txt_str(1, r, sel ? T(">") : T(" "), C_GOLD, bg);
        txt_str(2, r, blbl[idx], C_WHITE, bg);
    }
}

/* The first sector the relic's warps reach */
static uint8_t rumour_sector(void)
{
    for (uint8_t d = 0; d < 8; d++) {
        int8_t nb = neighbor_sector(g_voy.relic_sec, d);
        if (nb >= 0) return (uint8_t)nb;
    }
    return g_voy.relic_sec;
}

static void port_draw(void)
{
    spr_hide_all();
    txt_clear(C_TRANS);
    txt_box(0, 0, 40, 4, C_CYAN, C_PANEL);
    txt_str(2, 1, T("STARPORT - SECTOR "), C_GOLD, C_PANEL);
    txt_num(20, 1, (uint32_t)(g_voy.sector + 1), 2, C_WHITE, C_PANEL);
    txt_str(25, 1, T("CR:$"), C_GOLD, C_PANEL);
    txt_num(29, 1, g_voy.credits, 6, C_WHITE, C_PANEL);

    /* Tabs */
    static const char tnames[5][6] = { "TRADE", "BIO", "YARD", "TALK", "BANK" };
    static const uint8_t tx[5] = { 6, 13, 18, 24, 30 };
    bool talk = (pt_tab == TAB_TALK);
    bool modal = talk && talk_modal();
    if (!modal) {
        txt_str(1, 2, T("[L1]"), C_CYAN, C_PANEL);
        txt_str(35, 2, T("[R1]"), C_CYAN, C_PANEL);
    }
    for (uint8_t i = 0; i < pt_ntabs && !modal; i++) {
        bool act = (i == pt_tab);
        txt_str(tx[i], 2, tnames[i], act ? C_GOLD : C_GREY, act ? C_FRAME : C_PANEL);
    }

    /* TALK needs a taller box */
    uint8_t foot = talk ? 23 : 22;
    if (talk) txt_box(0, 4, 40, 19, C_FRAME, C_PANEL);
    else txt_box(0, 5, 40, 16, C_FRAME, C_PANEL);

    if (pt_tab == 0) {
        txt_str(2, 6, T("GOOD       ACT  PRICE  STK  YOURS"), C_CYAN, C_PANEL);
        if (g_voy.relic_state == 0) {
            txt_str(2, 16, T("STRANGE READINGS NEAR SECTOR "), C_MAGENTA, C_PANEL);
            txt_num(31, 16, (uint32_t)rumour_sector() + 1, 2, C_WHITE, C_PANEL);
        }
    } else if (pt_tab == 1) {
        txt_str(2, 6, T("SPECIES   STASIS  KEPT  BOUNTY"), C_CYAN, C_PANEL);
        txt_str(2, 16, T("[A] SELL 1     [X] KEEP FOR MANIFEST"), C_GREY, C_PANEL);
        const char *next = story_next();
        if (next) {
            txt_str(2, 17, T("NEXT: "), C_MAGENTA, C_PANEL);
            txt_str(8, 17, next, C_WHITE, C_PANEL);
        }
    } else if (pt_tab == 2) {
        txt_str(2, 16, T("HULL: "), C_GREY, C_PANEL);
        txt_num(8, 16, g_voy.energy, 3, C_GREEN, C_PANEL);
        txt_put(11, 16, '/', C_DIM, C_PANEL);
        txt_num(12, 16, voy_hull_max(), 3, C_WHITE, C_PANEL);
        txt_str(19, 16, T("HOLDS: "), C_GREY, C_PANEL);
        txt_num(26, 16, voy_holds_used(), 2, C_CYAN, C_PANEL);
        txt_put(28, 16, '/', C_DIM, C_PANEL);
        txt_num(29, 16, voy_holds_max(), 2, C_WHITE, C_PANEL);
    } else if (talk) {
        talk_draw();
    } else {
        txt_str(2, 6, T("SAFE SPACE BANK (KEPT IF ARK LOST)"), C_GOLD, C_PANEL);
        txt_str(2, 8, T("SAVINGS BALANCE: $"), C_GREY, C_PANEL);
        txt_num(20, 8, g_voy.bank, 6, C_GREEN, C_PANEL);
    }

    uint8_t n = tab_lines();
    for (uint8_t i = 0; i < n; i++)
        port_draw_row(i);

    /* Status / Message box */
    txt_box(0, foot, 40, 5, C_CYAN, C_PANEL);
    if (pt_msg)
        txt_str(2, foot + 2, pt_msg, C_GOLD, C_PANEL);
    else
        txt_str(2, foot + 2, save_failed ? T("WELCOME") : T("GAME AUTO-SAVED ON DOCKING"), C_GREEN, C_PANEL);
    if (save_failed)
        txt_str(2, foot + 3, T("GAME NOT SAVED! CHECK THE DRIVE"), C_RED, C_PANEL);

    if (modal)
        txt_center(29, g_voy.story < ST_LENS ? T("A:GO ON   B:SKIP") : T("A:GO ON"), C_DIM, C_TRANS);
    else if (pt_tab == 1)
        txt_center(29, T("A:SELL  X:KEEP  B:UNDOCK  L1/R1:TABS"), C_DIM, C_TRANS);
    else
        txt_center(29, T("A:ACT   B:UNDOCK   L1/R1/LR:TABS"), C_DIM, C_TRANS);
}

static void show_scene(uint8_t scene)
{
    pt_scene = scene;
    scene_enter(scene);
}

/* From a picture, or just docked: the port's screen */
static void show_port(uint8_t tab)
{
    pt_scene = SCENES;
    pt_tab = tab;
    pt_sel = 0;
    video_set_mode(VID_MODE_MENU, 0);
    port_draw();
}

/* A picture's last page is read (or skipped): what comes after it? */
static void after_scene(void)
{
    switch (pt_scene) {
    case SCENE_VAULT:
        if (!(in_pressed & IN_B)) {
            show_scene(SCENE_AWAY);
            break;
        }
        /* fall through */
    case SCENE_AWAY:
        pt_scene = SCENES;
        port_enter();
        talk_papers();
        show_port(TAB_TALK);
        break;
    case SCENE_LAMP:
        talk_cast();
        show_port(TAB_TALK);
        break;
    case SCENE_BASKET:
        story_end();
        talk_home();
        save_write(g_save_slot);
        /* fall through */
    default:
        show_port(TAB_TRADE);
        music_play("ROM:Map.vgm");
        break;
    }
}

/* What the story's last act leads to */
static void after_story(void)
{
    uint8_t then = story_then;
    story_then = THEN_NOTHING;
    if (then == THEN_PORT) {
        pt_tab = TAB_TRADE;
        pt_sel = 0;
    } else if (then == THEN_BASKET) {
        show_scene(SCENE_BASKET);
    } else if (then == THEN_DRAWING_ROOM) {
        show_scene(SCENE_DRAWING_ROOM);
    }
}

__attribute__((noinline)) void port_opening(void)
{
    show_scene(SCENE_VAULT);
}

__attribute__((noinline)) void port_enter(void)
{
    uint8_t s = g_voy.sector;
    pt_pidx = galaxy_port_index(s);
    pt_tier = (uint8_t)((g_gx.info[s] >> 6) & 3u);
    pt_cls  = (uint8_t)((g_gx.info[s] >> 2) & 7u);
    pt_ntabs = (pt_tier == TIER_SAFE) ? 5 : 4;
    pt_who  = person_at(s);
    pt_tab = 0;
    pt_sel = 0;
    pt_msg = NULL;

    /* It stays aboard, for the player to sell or not */
    if (g_voy.relic_state == 1)
        ach_set(ACH_RELIC);

    /* A parcel for this port: its person has something to say first */
    bool news = talk_dock();

    /* Auto-save on docking */
    save_write(g_save_slot);

    if (!news && story_home()) {
        music_play("ROM:Title.vgm");
        show_scene(SCENE_LAMP);
        return;
    }
    show_port(news ? TAB_TALK : TAB_TRADE);
    music_play("ROM:Map.vgm");
}

__attribute__((noinline)) bool port_update(void)
{
    if (pt_scene != SCENES) {
        if (scene_update()) after_scene();
        return false;
    }
    video_twinkle_stars(g_frame);
    uint8_t n = tab_lines();
    if (pt_tab == TAB_TALK && talk_modal()) {
        /* Only on with it; or past the opening */
        if ((in_pressed & IN_B) && g_voy.story < ST_LENS) {
            talk_home();
            turn_to(TAB_TRADE);
            port_draw();
            return false;
        }
        in_pressed &= IN_A;
    }

    if (in_pressed & IN_UP) {
        uint8_t old = pt_sel;
        pt_sel = (pt_sel == 0) ? (uint8_t)(n - 1) : (uint8_t)(pt_sel - 1);
        sfx_play(SFX_BLIP, SFX_PRI_LOW);
        if (pt_tab == TAB_TALK) talk_moved();
        port_draw_row(old);
        port_draw_row(pt_sel);
    } else if (in_pressed & IN_DOWN) {
        uint8_t old = pt_sel;
        pt_sel = (uint8_t)((pt_sel + 1) % n);
        sfx_play(SFX_BLIP, SFX_PRI_LOW);
        if (pt_tab == TAB_TALK) talk_moved();
        port_draw_row(old);
        port_draw_row(pt_sel);
    } else if (in_pressed & (IN_R1 | IN_RIGHT)) {
        turn_to((uint8_t)((pt_tab + 1) % pt_ntabs));
        port_draw();
    } else if (in_pressed & (IN_L1 | IN_LEFT)) {
        turn_to((pt_tab == 0) ? (uint8_t)(pt_ntabs - 1) : (uint8_t)(pt_tab - 1));
        port_draw();
    } else if (in_pressed & IN_B) {
        return leave();
    } else if (pt_tab == 1 && (in_pressed & IN_X) && pt_sel < NUM_SPECIES) {
        /* Keep 1 specimen for manifest */
        if (g_voy.stasis[pt_sel] == 0) {
            set_msg(T("NONE IN STASIS"));
            sfx_play(SFX_DENY, SFX_PRI_LOW);
        } else if (g_voy.keep[pt_sel] >= 2) {
            set_msg(T("MANIFEST PAIR ALREADY COMPLETE"));
            sfx_play(SFX_DENY, SFX_PRI_LOW);
        } else {
            g_voy.stasis[pt_sel]--;
            g_voy.keep[pt_sel]++;
            ach_check_all();
            save_write(g_save_slot);
            set_msg(T("SPECIMEN KEPT IN ARK MANIFEST!"));
            sfx_play(SFX_TRADE, SFX_PRI_EVENT);
        }
        port_draw();
    } else if (in_pressed & IN_A) {
        if (pt_sel == n - 1 && !(pt_tab == TAB_TALK && talk_modal()))
            return leave();
        if (pt_tab == TAB_TALK) {
            set_msg(talk_act(pt_sel));
            if (pt_sel >= tab_lines() || talk_turned) pt_sel = 0;
            talk_turned = false;
            if (story_then != THEN_NOTHING) {
                save_write(g_save_slot);
                after_story();
                if (pt_scene != SCENES) return false;
            }
        } else if (pt_tab == 0 && pt_sel == 3) {
            g_voy.relic_state = 2;
            g_voy.relic_buyer = BUYER_PORT;
            g_voy.credits += RELIC_PAY;
            pt_sel = 0;
            ach_check_all();
            set_msg(T("RELIC SOLD, FOR $5000"));
            sfx_play(SFX_FANFARE, SFX_PRI_EVENT);
        } else if (pt_tab == 0) {
            uint8_t c = pt_sel;
            bool sells = (pt_cls & (1u << c)) != 0;
            uint16_t pr = comm_price(c);
            uint8_t *qty = comm_qty_ptr(c);
            if (sells) {
                if (g_voy.port_stock[pt_pidx][c] == 0) {
                    set_msg(T("SOLD OUT AT THIS PORT"));
                    sfx_play(SFX_DENY, SFX_PRI_LOW);
                } else if (!voy_has_hold_room()) {
                    set_msg(T("CARGO HOLDS FULL"));
                    sfx_play(SFX_DENY, SFX_PRI_LOW);
                } else if (g_voy.credits < pr) {
                    set_msg(T("NOT ENOUGH CREDITS"));
                    sfx_play(SFX_DENY, SFX_PRI_LOW);
                } else {
                    g_voy.credits -= pr;
                    (*qty)++;
                    g_voy.port_stock[pt_pidx][c]--;
                    ach_check_all();
                    set_msg(T("PURCHASED 1 UNIT"));
                    sfx_play(SFX_TRADE, SFX_PRI_EVENT);
                }
            } else {
                if (*qty == 0) {
                    set_msg(T("NONE IN CARGO HOLDS"));
                    sfx_play(SFX_DENY, SFX_PRI_LOW);
                } else if (g_voy.port_stock[pt_pidx][c] >= PT_FULL) {
                    set_msg(T("PORT WANTS NO MORE"));
                    sfx_play(SFX_DENY, SFX_PRI_LOW);
                } else {
                    (*qty)--;
                    g_voy.credits += pr;
                    g_voy.port_stock[pt_pidx][c]++;
                    if (g_voy.sold_goods < 255) g_voy.sold_goods++;
                    ach_check_all();
                    set_msg(T("SOLD 1 UNIT"));
                    sfx_play(SFX_TRADE, SFX_PRI_EVENT);
                }
            }
        } else if (pt_tab == 1) {
            uint8_t sp = pt_sel;
            if (g_voy.stasis[sp] == 0) {
                set_msg(T("NONE OF THAT SPECIES IN STASIS"));
                sfx_play(SFX_DENY, SFX_PRI_LOW);
            } else {
                uint16_t pay = bio_bounty(sp);
                g_voy.stasis[sp]--;
                g_voy.credits += pay;
                if (g_voy.port_glut[pt_pidx] < 8) g_voy.port_glut[pt_pidx]++;
                ach_check_all();
                set_msg(T("BOUNTY COLLECTED!"));
                sfx_play(SFX_TRADE, SFX_PRI_EVENT);
            }
        } else if (pt_tab == 2) {
            if (pt_sel == 0) {
                uint8_t mx = voy_hull_max();
                if (g_voy.energy >= mx) {
                    set_msg(T("ENERGY ALREADY FULL"));
                    sfx_play(SFX_DENY, SFX_PRI_LOW);
                } else {
                    uint8_t rate = repair_price();
                    uint8_t need = (uint8_t)(mx - g_voy.energy);
                    uint32_t can = g_voy.credits / rate;
                    if (can == 0) {
                        set_msg(T("NOT ENOUGH CREDITS"));
                        sfx_play(SFX_DENY, SFX_PRI_LOW);
                    } else {
                        uint8_t buy = (can < need) ? (uint8_t)can : need;
                        g_voy.energy += buy;
                        g_voy.credits -= (uint32_t)buy * rate;
                        set_msg(T("ARK ENERGY RECHARGED"));
                        sfx_play(SFX_TRADE, SFX_PRI_EVENT);
                    }
                }
            } else if (pt_sel == 1) {
                if (g_voy.u_hull >= EN_UPS_MAX) {
                    set_msg(T("HULL ALREADY MAXED"));
                    sfx_play(SFX_DENY, SFX_PRI_LOW);
                } else if (g_voy.credits < HULL_COST) {
                    set_msg(T("NOT ENOUGH CREDITS"));
                    sfx_play(SFX_DENY, SFX_PRI_LOW);
                } else {
                    g_voy.credits -= HULL_COST;
                    g_voy.u_hull++;
                    g_voy.energy += EN_STEP;
                    ach_check_all();
                    set_msg(T("HULL UPGRADED (+5 MAX EN)"));
                    sfx_play(SFX_FANFARE, SFX_PRI_EVENT);
                }
            } else if (pt_sel == 2) {
                if (g_voy.u_holds >= 2) {
                    set_msg(T("CARGO HOLDS ALREADY MAXED"));
                    sfx_play(SFX_DENY, SFX_PRI_LOW);
                } else if (g_voy.credits < HOLDS_COST) {
                    set_msg(T("NOT ENOUGH CREDITS"));
                    sfx_play(SFX_DENY, SFX_PRI_LOW);
                } else {
                    g_voy.credits -= HOLDS_COST;
                    g_voy.u_holds++;
                    ach_check_all();
                    set_msg(T("CARGO HOLDS EXPANDED (+5)"));
                    sfx_play(SFX_FANFARE, SFX_PRI_EVENT);
                }
            }
        } else if (pt_tab == TAB_BANK) {
            if (pt_sel == 0 && g_voy.credits >= 100u) {
                g_voy.credits -= 100u; g_voy.bank += 100u;
                set_msg(T("DEPOSITED $100")); sfx_play(SFX_TRADE, SFX_PRI_EVENT);
            } else if (pt_sel == 1 && g_voy.credits > 0) {
                g_voy.bank += g_voy.credits; g_voy.credits = 0;
                set_msg(T("DEPOSITED ALL CREDITS")); sfx_play(SFX_TRADE, SFX_PRI_EVENT);
            } else if (pt_sel == 2 && g_voy.bank >= 100u) {
                g_voy.bank -= 100u; g_voy.credits += 100u;
                set_msg(T("WITHDREW $100")); sfx_play(SFX_TRADE, SFX_PRI_EVENT);
            } else if (pt_sel == 3 && g_voy.bank > 0) {
                g_voy.credits += g_voy.bank; g_voy.bank = 0;
                set_msg(T("WITHDREW ALL SAVINGS")); sfx_play(SFX_TRADE, SFX_PRI_EVENT);
            } else {
                set_msg(T("INSUFFICIENT FUNDS")); sfx_play(SFX_DENY, SFX_PRI_LOW);
            }
            ach_check_all();
        }
        save_write(g_save_slot);
        port_draw();
    }
    return false;
}
