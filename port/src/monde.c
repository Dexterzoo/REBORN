/* By DexterZoo */
/* Monde exterieur : cartes, tuiles et couleurs des 128 zones, decompressees de la ROM au demarrage. */
#include "moteur.h"
Zone zones[128]; static u8 *cache[256];
#define U16(o) (*(u16 *)(rom + (o)))
#define U32(o) (*(u32 *)(rom + (o)))
static u32 lz(u32 s, u8 *t, u32 max) {
    u32 n = U32(s) >> 8, o = 0; s += 4; if (n > max) n = max;
    while (o < n) { u8 f = rom[s++]; for (int b = 7; b >= 0 && o < n; b--) if (f >> b & 1) { u32 x = rom[s++], y = rom[s++], q = ((x & 15) << 8 | y) + 1; for (int k = (x >> 4) + 3; k-- && o < n; o++) t[o] = o >= q ? t[o - q] : 0; } else t[o++] = rom[s++]; }
    return n;
}
static u8 *feuille(int i) { if (!cache[i]) { cache[i] = calloc(1, 0x4000); lz(U32(0x2A68C0 + 4 * i) & 0x1FFFFFF, cache[i], 0x4000); } return cache[i]; }
static void blocs(u16 *p, u32 src, int dst, int n) {
    while (n--) { for (int k = 0; k < 8; k++) p[dst + k] = U16(0x439448 + 2 * (src + k)); src += 8; if (src & 0xFF && (src & 0xF8) != 0xF8) src += 8; else if ((src & 0xF8) == 0xF8) src &= 0xFF08; dst += 16; }
}
void init_monde(void) {
    for (int a = 0; a < 128; a++) {
        Zone *z = &zones[a]; int p = rom[0x1513FC + a]; u8 *m = rom + 0x2A6C6C + 8 * (p & 0x40 ? 0x21 : 0x20), *x = rom + 0x2A6FD4 + 4 * rom[0x14E034 + p];
        for (int i = 0; i < 8; i++) z->feuille[i] = feuille(i < 3 || i == 7 ? m[i] : x[i - 3] != 0xFF ? x[i - 3] : m[i]);
        s8 *g = (s8 *)rom + 0x2A748C + 4 * rom[0x14E0B4 + p]; int sc = p & 0x3F, mode = (sc == 3 || sc == 5 || sc == 7 ? 2 : 0) + (p >> 6 & 1);
        blocs(z->pal, 0xD00 + U16(0x2A73A8 + 2 * mode), 0x20, 5); blocs(z->pal, 0xE00 + U16(0x2A73B4 + 2 * (g[0] >= 0 ? g[0] : 3)), 0x28, 3);
        blocs(z->pal, 0xE00 + U16(0x2A73B4 + 2 * (g[1] >= 0 ? g[1] : 3)), 0x58, 3); blocs(z->pal, 0xC00 + U16(0x2A72D4 + 2 * (g[2] > 0 ? g[2] : 0)), 0x70, 1);
        { u16 f = a & 0x40 ? 0x2A32 : 0x23B8; for (int q = 0; q < 8; q++) { z->pal[q * 16] = f; if (q >= 2) z->pal[q * 16 + 8] = f; } }   /* herbe du fond, posee par le jeu */
        for (int k = 0; k < 2; k++) { static u16 e[4096]; lz(U32((k ? 0x15170C : 0x15148C) + 4 * a) & 0x1FFFFFF, (u8 *)e, 0x2000); for (int y = 0; y < 64; y++) for (int c = 0; c < 64; c++) z->carte[k][y * 64 + c] = e[(y / 32 * 2 + c / 32) * 1024 + y % 32 * 32 + c % 32]; }
    }
}
