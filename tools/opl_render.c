/* Plays VGMs (YM3812) on Nuked OPL2 Lite, for tools/hear_music.py: opl_render SECONDS CHANNELS(hex mask) IN OUT ...
 * Writes 16-bit mono at 49716 Hz. A channel out of the mask is never keyed on. */
#include <stdio.h>
#include <stdlib.h>
#include "opl2.h"

int main(int argc, char **argv)
{
    double secs = atof(argv[1]);
    unsigned mask = (unsigned)strtoul(argv[2], NULL, 16);
    for (int a = 3; a + 1 < argc; a += 2) {
        FILE *f = fopen(argv[a], "rb"), *o = fopen(argv[a + 1], "wb");
        if (!f || !o) return 1;
        static unsigned char d[1 << 20];
        size_t n = fread(d, 1, sizeof d, f), p = 0x34 + (d[0x34] | d[0x35] << 8);
        size_t loop = 0x1C + (d[0x1C] | d[0x1D] << 8 | d[0x1E] << 16);
        static opl2_chip chip;
        OPL2_Reset(&chip, 49716);
        double due = 0;
        long done = 0, end = (long)(secs * 49716);
        while (done < end && p < n) {
            unsigned c = d[p++], wait = 0;
            if (c == 0x5A) {
                unsigned r = d[p], v = d[p + 1];
                p += 2;
                if (r >= 0xB0 && r <= 0xB8 && !(mask >> (r - 0xB0) & 1)) v &= ~0x20u;
                OPL2_WriteReg(&chip, (uint8_t)r, (uint8_t)v);
            } else if (c == 0x61) { wait = d[p] | d[p + 1] << 8; p += 2; }
            else if (c == 0x62) wait = 735;
            else if (c >= 0x70 && c <= 0x7F) wait = (c & 15) + 1;
            else if (c == 0x66) { if (loop <= 0x1C) break; p = loop; }
            for (due += wait * 49716.0 / 44100.0; done < (long)due && done < end; done++) {
                int16_t s[2];
                OPL2_Generate(&chip, s);
                fwrite(s, 2, 1, o);
            }
        }
        fclose(f);
        fclose(o);
    }
    return 0;
}
