#include <fcntl.h>
#include <rp6502.h>
#include <stdbool.h>
#include <unistd.h>
#include "xram.h"

#define SFX_TABLES
#include "sfx.h"

/*
 * As in MegaGammaForce. Most effects play on the PSG, from streams of steps in XRAM. Its eight
 * channels are four lanes of two voices (gen/sfx_ids.h), each with its own
 * priority: guns, chimes, enemies and explosions never cut each other off.
 *
 * The big moments are samples, on the PCM device: one at a time, streamed
 * from ROM:pcm.bin through a buffer in XRAM. The music has all of the OPL2.
 */

_Static_assert(SFX_BLOB_SIZE <= SFX_DATA_MAX, "Grow SFX_DATA_MAX in xram.h");

/* What a channel does for some frames, as tools/gen_sfx.py writes it. */
typedef struct
{
    uint8_t frames; /* 0 ends the stream; with RESTART, a new note */
    int16_t slide;  /* added to freq each frame */
    uint16_t freq;  /* from here on, a psg_channel_t up to its gate */
    uint8_t duty, attack, decay, release_wave, pan_gate;
} step_t;
_Static_assert(sizeof(step_t) == 10, "step_t must match gen_sfx.py's stream()");
#define RESTART 0x80

/* As in vgm.c: stdio.h is a lot to bring in for this. */
#ifndef SEEK_SET
#define SEEK_SET 0
#endif

#define VOICES (LANE_COUNT * 2)
static uint16_t v_next[VOICES]; /* the next step, in XRAM */
static uint16_t v_freq[VOICES];
static int16_t v_slide[VOICES];
static uint8_t v_frames[VOICES]; /* left of this step; 0 when idle */
static uint8_t lane_priority[LANE_COUNT];

/* What sfx_play() asked for this frame, by lane, the samples' last. */
static uint8_t want[LANE_COUNT + 1], want_priority[LANE_COUNT + 1];

#define CHANNEL(v) (XRAM_PSG + (uint8_t)((v) * sizeof(psg_channel_t)))

static __attribute__((noinline)) void let_go(uint8_t v)
{
    xram0_poke8(CHANNEL(v) + offsetof(psg_channel_t, pan_gate), 0);
}

/* The next step of voice v; at the end its note is let go. */
static __attribute__((noinline)) void step(uint8_t v)
{
    static step_t s;
    xram0_read(&s, v_next[v], sizeof(s));
    v_next[v] += sizeof(s);
    v_frames[v] = s.frames & (uint8_t)~RESTART;
    if (!v_frames[v] || (s.frames & RESTART))
        let_go(v);
    if (!v_frames[v])
        return;
    v_freq[v] = s.freq;
    v_slide[v] = s.slide;
    xram0_write(CHANNEL(v), &s.freq, offsetof(psg_channel_t, pan_gate) + 1);
}

/* ---- samples ---- */

#define PCM_N (SFX_COUNT - SFX_PCM)

static int pcm_dev = -1, pcm_rom = -1;
static uint16_t pcm_len[PCM_N];
static uint16_t pcm_left;           /* of the sample, still in the ROM */
static uint16_t pcm_at, pcm_filled; /* the part of the buffer yet to go */
static uint8_t pcm_priority;        /* 0 when idle */

static void pcm_init(void)
{
    pcm_rom = open("ROM:pcm.bin", O_RDONLY);
    if (pcm_rom >= 0)
        read(pcm_rom, pcm_len, sizeof(pcm_len));
    pcm_dev = open("PCM:22050,8,1", O_WRONLY);
}

/* A frame plays 368 bytes, and the device holds 4096: this keeps it ahead. */
static void pcm_feed(void)
{
    if (!pcm_filled) {
        if (!pcm_left) {
            pcm_priority = 0;
            return;
        }
        int got = read_xram(XRAM_PCM, pcm_left < PCM_BUFFER ? pcm_left : PCM_BUFFER, pcm_rom);
        if (got <= 0) {
            pcm_left = 0;
            return;
        }
        pcm_left -= (uint16_t)got;
        pcm_filled = (uint16_t)got;
        pcm_at = XRAM_PCM;
    }
    int put = write_xram(pcm_at, pcm_filled, pcm_dev);
    if (put > 0) {
        pcm_at += (uint16_t)put;
        pcm_filled -= (uint16_t)put;
    }
}

static void sfx_stop_pcm(void)
{
    if (!pcm_priority)
        return;
    pcm_left = pcm_filled = pcm_priority = 0;
    lseek(pcm_dev, 0, SEEK_SET); /* empties it */
}

/* False if it has to give way. */
static bool pcm_play(uint8_t n, uint8_t priority)
{
    if (priority < pcm_priority || pcm_dev < 0 || pcm_rom < 0)
        return false;
    sfx_stop_pcm();
    long at = sizeof(pcm_len);
    for (uint8_t i = 0; i < n; i++)
        at += pcm_len[i];
    lseek(pcm_rom, at, SEEK_SET);
    pcm_left = pcm_len[n];
    pcm_priority = priority;
    pcm_feed();
    return true;
}

/* ---- */

void sfx_init(void)
{
    xram0_set(XRAM_PSG, 0, sizeof(psg_t));
    xreg_ria_psg(XRAM_PSG);
    pcm_init();
}

/* Only notes it for sfx_update(), so that it costs its many callers little. */
void sfx_play(uint8_t id, uint8_t priority)
{
    uint8_t lane = id >= SFX_PCM ? LANE_COUNT : sfx_table[id].lane;
    if (priority > want_priority[lane]) {
        want_priority[lane] = priority;
        want[lane] = id;
    }
}

static void start(uint8_t lane)
{
    uint8_t id = want[lane], priority = want_priority[lane];
    want_priority[lane] = 0;
    if (priority < lane_priority[lane])
        return;
    lane_priority[lane] = priority;
    for (uint8_t i = 0; i < 2; i++) {
        uint8_t v = (uint8_t)(lane * 2 + i);
        uint16_t at = sfx_table[id].voice[i];
        v_frames[v] = 0;
        if (at == SFX_NO_VOICE) {
            let_go(v);
        } else {
            v_next[v] = XRAM_SFX_DATA + at;
            step(v);
        }
    }
}

void sfx_update(void)
{
    for (uint8_t v = 0; v < VOICES; v++) {
        if (!v_frames[v])
            continue;
        if (--v_frames[v] == 0) {
            step(v);
        } else if (v_slide[v]) {
            v_freq[v] += (uint16_t)v_slide[v];
            xram0_poke16(CHANNEL(v), v_freq[v]);
        }
    }
    for (uint8_t v = 0; v < VOICES; v += 2)
        if (!v_frames[v] && !v_frames[v + 1])
            lane_priority[v / 2] = 0;

    if (want_priority[LANE_COUNT]) {
        /* Under a sample that matters more, a blast is a plain explosion. */
        if (!pcm_play((uint8_t)(want[LANE_COUNT] - SFX_PCM), want_priority[LANE_COUNT])
            && want[LANE_COUNT] <= SFX_BIG_BOOM)
            sfx_play(SFX_BOOM, want_priority[LANE_COUNT]);
        want_priority[LANE_COUNT] = 0;
    } else if (pcm_priority) {
        pcm_feed();
    }
    for (uint8_t lane = 0; lane < LANE_COUNT; lane++)
        if (want_priority[lane])
            start(lane);
}
