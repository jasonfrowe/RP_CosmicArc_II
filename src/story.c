/* The story, on the TALK tab: the 7800's story.asm. The words are in story/story.txt.
 *
 * Six chapters, in steps (g_voy.story). Each step waits for one person, with a standing or
 * something kept or aboard; talked to then, they say its moment before anything else, and
 * once its last page is read the story goes on a step. Lady Zill deals: she sells the lens, or
 * the Relic if she has it; or she buys the Relic, which is the false ending. */
#include <fcntl.h>
#include <unistd.h>
#include "overlay.h"
#include "people.h"
#include "port.h"
#include "sfx.h"
#include "story.h"
#include "story_gen.h"
#include "video.h"

#pragma clang section text=".ovlD.text" rodata=".ovlD.rodata"

#ifndef SEEK_SET
#define SEEK_SET 0
#endif

enum { NEEDS_NOTHING, NEEDS_FIVE, NEEDS_RELIC };
static const struct {
    uint8_t step, who, level, needs, moment;
} steps[] = {
    { 0, WHO_BRISK, LV_TRUSTED, NEEDS_NOTHING, MOMENT_LEDGER },
    { 1, WHO_SIX, LV_POOR, NEEDS_NOTHING, MOMENT_SIX },
    { 2, WHO_SIX, LV_TRUSTED, NEEDS_NOTHING, MOMENT_MEMORY },
    { 3, WHO_ANSEL, LV_POOR, NEEDS_NOTHING, MOMENT_ANSEL },
    { 4, WHO_QUILL, LV_TRUSTED, NEEDS_NOTHING, MOMENT_PAIRS },
    { 5, WHO_QUILL, LV_POOR, NEEDS_FIVE, MOMENT_FIVE },
    { 6, WHO_ADAIR, LV_STRANGER, NEEDS_NOTHING, MOMENT_WREN },
    { 7, WHO_ADAIR, LV_POOR, NEEDS_RELIC, MOMENT_RELIC },
    { 8, WHO_ZILL, LV_STRANGER, NEEDS_NOTHING, MOMENT_ZILL },
    { ST_LENS, WHO_BRISK, LV_POOR, NEEDS_NOTHING, MOMENT_HOME },
};

static enum { SH_MOMENT, SH_DEAL, SH_CAST } showing;
static uint8_t moment, moment_page;
static enum { DEAL_RELIC, DEAL_LENS } deal;
static uint8_t refused; /* since TALK was opened: a bit for each deal */
static bool    sell_sure;    /* asked whether to sell her the Relic */
static uint8_t aboard;  /* who's coming: their place in the order */
uint8_t story_then;

static uint8_t pages_of(uint8_t m)
{
    static const uint8_t pages[MOMENTS] = MOMENT_PAGES_INIT;
    return pages[m];
}

const page_t *story_read(uint8_t m, uint8_t n)
{
    static const uint8_t first[MOMENTS] = MOMENT_FIRST_INIT;
    _Static_assert(sizeof(page_t) <= sizeof(g_arena), "A page doesn't fit");
    static int fd = -1;
    if (fd < 0)
        fd = open("ROM:story.bin", O_RDONLY);
    lseek(fd, (long)(first[m] + n) * sizeof(page_t), SEEK_SET);
    read(fd, g_arena, sizeof(page_t));
    return (const page_t *)g_arena;
}

static void show(uint8_t m)
{
    showing = SH_MOMENT;
    moment = m;
    moment_page = 0;
}

static void show_deal(uint8_t which)
{
    showing = SH_DEAL;
    deal = which;
    sell_sure = false;
}

static bool have(uint8_t needs)
{
    if (needs == NEEDS_RELIC)
        return g_voy.relic_state == 1;
    if (needs == NEEDS_FIVE)
        for (uint8_t i = 0; i < 5; i++)
            if (!g_voy.keep[i]) return false;
    return true;
}

bool story_check(uint8_t who)
{
    uint8_t level = person_level(who), at = g_voy.story;
    for (uint8_t i = 0; i < sizeof(steps) / sizeof(steps[0]); i++) {
        if (steps[i].step == at && steps[i].who == who && level >= steps[i].level && have(steps[i].needs)) {
            show(steps[i].moment);
            return true;
        }
    }
    if (who != WHO_ZILL || level == LV_POOR || at < ST_HUNTED || at >= ST_END)
        return false;
    if (g_voy.relic_state == 2 && !(refused & (1u << DEAL_RELIC))) {
        show_deal(DEAL_RELIC);
        return true;
    }
    if (at == ST_DEAL && !(refused & (1u << DEAL_LENS))) {
        show_deal(DEAL_LENS);
        return true;
    }
    return false;
}

void story_open(void)
{
    refused = 0;
}

void story_papers(void)
{
    show(MOMENT_PAPERS);
}

void story_cast(void)
{
    showing = SH_CAST;
    aboard = 0;
}

bool story_modal(void)
{
    return showing == SH_CAST || (showing == SH_MOMENT && moment == MOMENT_PAPERS);
}

uint8_t story_who(uint8_t who)
{
    if (showing != SH_CAST) return who;
    if (aboard == PEOPLE - 1) return WHO_ZILL; /* she comes last */
    return (aboard >= WHO_ZILL) ? (uint8_t)(aboard + 1) : aboard;
}

/* The lens, by her standing; the Relic for 5000 more than whoever has it paid */
static uint16_t price(void)
{
    if (deal == DEAL_LENS) {
        uint8_t level = person_level(WHO_ZILL);
        return (level == LV_FRIEND) ? 0 : (level == LV_TRUSTED ? 5000 : 10000);
    }
    return (uint16_t)(5000u + 5000u * g_voy.relic_buyer);
}

void story_draw(uint8_t who)
{
    if (showing == SH_DEAL) {
        static const char words[3][2][39] = {
            { "SUCH AN UGLY LAMP. I HAD IT FROM A", "PORT. I SUPPOSE YOU WANT IT NOW." },
            { "IT DOESN'T WORK, DARLING. IT ONLY", "SHINES. DO BUY IT BACK." },
            { "THE GLASS, OR THE LAMP. ONE OF US", "GOES HOME WITH BOTH." },
        };
        uint8_t w = (deal == DEAL_LENS) ? 2 : (g_voy.relic_buyer == BUYER_ZILL);
        txt_str(1, 13, words[w][0], C_WHITE, C_PANEL);
        txt_str(1, 14, words[w][1], C_WHITE, C_PANEL);
        uint16_t p = price();
        uint8_t x = (deal == DEAL_LENS) ? 11 : 12;
        txt_str(1, 16, (deal == DEAL_LENS) ? T("THE LENS:") : T("THE RELIC:"), C_CYAN, C_PANEL);
        if (p) {
            txt_str(x, 16, T("$"), C_GOLD, C_PANEL);
            txt_num((uint8_t)(x + 1), 16, p, 5, C_WHITE, C_PANEL);
        } else {
            txt_str(x, 16, T("A GIFT"), C_GREEN, C_PANEL);
        }
        return;
    }
    const page_t *p;
    if (showing == SH_MOMENT)
        p = story_read(moment, moment_page);
    else if (aboard == PEOPLE - 1)
        p = story_read(MOMENT_LATE, 0);
    else
        p = story_read(MOMENT_CAST, (uint8_t)(aboard * 2 + !trusts(story_who(who))));
    txt_str(1, 13, p->title, C_GOLD, C_PANEL);
    for (uint8_t i = 0; i < 4; i++)
        txt_str(1, (uint8_t)(14 + i), p->line[i], C_WHITE, C_PANEL);
}

/* The lines of a deal: buy it, sell her the other (if there), not now */
enum { DO_BUY, DO_SELL, DO_REFUSE };

static bool can_sell(void)
{
    return deal == DEAL_LENS && g_voy.relic_state == 1;
}

static uint8_t deal_does(uint8_t idx)
{
    return (idx == 1 && !can_sell()) ? DO_REFUSE : idx;
}

uint8_t story_lines(void)
{
    if (showing != SH_DEAL) return 1;
    return can_sell() ? 3 : 2;
}

bool story_asks(uint8_t idx)
{
    return showing == SH_DEAL && sell_sure && deal_does(idx) == DO_SELL;
}

const char *story_line(uint8_t idx)
{
    if (showing != SH_DEAL) return T("GO ON");
    switch (deal_does(idx)) {
    case DO_BUY:  return price() ? T("BUY IT") : T("TAKE IT");
    case DO_SELL: return sell_sure ? T("SELL IT, SURE?  A:YES") : T("SELL HER THE RELIC, $10000");
    default:      return T("NOT NOW");
    }
}

void story_moved(void)
{
    sell_sure = false;
}

static bool act_deal(uint8_t idx, const char **msg)
{
    switch (deal_does(idx)) {
    case DO_BUY: {
        uint16_t p = price();
        if (g_voy.credits < p) {
            sfx_play(SFX_DENY, SFX_PRI_LOW);
            *msg = T("NOT ENOUGH CREDITS");
            return false;
        }
        g_voy.credits -= p;
        port_save_soon();
        sfx_play(SFX_TRADE, SFX_PRI_EVENT);
        if (deal == DEAL_LENS) {
            g_voy.story = ST_LENS;
            show(MOMENT_LENS); /* whose last page is no step */
            return false;
        }
        g_voy.relic_state = 1;
        return true;
    }
    case DO_SELL:
        if (!sell_sure) {
            sell_sure = true;
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            return false;
        }
        g_voy.credits += 10000u;
        port_save_soon();
        g_voy.relic_state = 2;
        g_voy.relic_buyer = BUYER_ZILL;
        ach_check_all();
        story_then = THEN_DRAWING_ROOM;
        return true;
    default:
        refused |= (uint8_t)(1u << deal);
        sfx_play(SFX_BLIP, SFX_PRI_LOW);
        return true;
    }
}

bool story_act(uint8_t idx, const char **msg)
{
    if (showing == SH_DEAL)
        return act_deal(idx, msg);
    if (showing == SH_CAST) {
        sfx_play(SFX_BLIP, SFX_PRI_LOW);
        if (aboard < PEOPLE - 1) {
            aboard++;
            return false;
        }
        story_then = THEN_BASKET;
    } else {
        if (moment_page + 1 < pages_of(moment)) {
            moment_page++;
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            return false;
        }
        if (moment == MOMENT_PAPERS) {
            sfx_play(SFX_BLIP, SFX_PRI_LOW);
            story_then = THEN_PORT;
        } else {
            sfx_play(SFX_FANFARE, SFX_PRI_EVENT);
            if (moment != MOMENT_LENS) g_voy.story++;
            port_save_soon();
        }
    }
    showing = SH_MOMENT;
    moment = MOMENT_LEDGER; /* no longer story_modal() */
    return true;
}

const char *story_next(void)
{
    static const char next[][31] = {
        "OMA BRISK, ONCE SHE TRUSTS YOU", "THE LOGBOOK, TO TENDER SIX", "TENDER SIX, ONCE IT TRUSTS YOU",
        "ITS MEMORY, TO SISTER ANSEL", "DR QUILL, ONCE HE TRUSTS YOU", "KEEP FIVE KINDS, SEE DR QUILL",
        "WREN ADAIR, ON THE OUTER RIM", "THE RELIC, TO WREN ADAIR", "LADY ZILL HAS THE LENS",
        "LADY ZILL HAS THE LENS", "PAIRS OF ALL SIX, THEN HOME", "PAIRS OF ALL SIX, THEN HOME",
    };
    if (g_voy.story >= ST_END) return NULL;
    if (g_voy.story >= ST_HUNTED && g_voy.relic_state == 2) return T("LADY ZILL HAS THE RELIC");
    return next[g_voy.story];
}

bool story_home(void)
{
    if (g_voy.sector != 0 || g_voy.story < ST_LENS || g_voy.story >= ST_END || g_voy.relic_state != 1)
        return false;
    for (uint8_t i = 0; i < NUM_SPECIES; i++)
        if (g_voy.keep[i] < 2) return false;
    return true;
}

void story_end(void)
{
    g_voy.story = ST_END;
    g_voy.relic_state = 2; /* lit, and no-one's to sell */
    ach_set(ACH_THE_ARK);
}
