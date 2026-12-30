/* By DexterZoo */
/* Son : deux voies numeriques alimentees par DMA et quatre voies de synthese, melangees a 32768 Hz. */
#include "moteur.h"
static s8 fifo[2][32]; static int fl[2], fn[2]; static s8 cour[2]; static u32 facc[2];
static s16 anneau[65536][2]; static volatile u32 ec, le;
static struct { int on, vol, volp, vols, volt, len, lenon, duty, freq, bal, balt; u32 ph; } v[4]; static u16 lfsr = 0x7FFF;
void fifo_ecrit(int n, u32 x) { for (int i = 0; i < 4; i++) if (fn[n] < 32) { fifo[n][(fl[n] + fn[n]) & 31] = (s8)(x >> i * 8); fn[n]++; } }
void son_ecrit(u32 r, u16 x) {
    ior[r >> 1] = x;
    if (r == 0x82) { if (x & 0x800) fn[0] = 0; if (x & 0x8000) fn[1] = 0; }
    static const u8 re[4] = {0x64, 0x6C, 0x74, 0x7C}, ev[4] = {0x62, 0x68, 0x72, 0x78};
    for (int i = 0; i < 4; i++) {
        if (r == ev[i]) { if (i == 2) v[2].vol = x >> 13; else { v[i].duty = x >> 6 & 3; if (!(x >> 11)) v[i].on = 0; } v[i].len = i == 2 ? 256 - (x & 255) : 64 - (x & 63); }
        if (r == re[i]) { v[i].freq = x & 2047; v[i].lenon = x >> 14 & 1; if (x & 0x8000) { u16 e = ior[ev[i] >> 1]; v[i].on = i == 2 ? ior[0x38] >> 7 & 1 : e >> 11 != 0; if (i != 2) { v[i].vol = e >> 12; v[i].vols = e >> 11 & 1; v[i].volp = v[i].volt = e >> 8 & 7; } if (v[i].len <= 0) v[i].len = i == 2 ? 256 : 64; if (i == 3) lfsr = 0x7FFF; v[i].balt = ior[0x30] >> 4 & 7; } }
    }
}
static u8 onde[2][16];
/* avance les deux voies numeriques d'un nombre exact de cycles : le jeu compte ses envois au cycle pres */
static s8 prec[2]; static u32 per_[2] = {1, 1};
static void avancer(u32 cycles) {
    u16 h = ior[0x41];
    for (int n = 0; n < 2; n++) {
        int mi = h >> (n ? 14 : 10) & 1; u16 c = ior[0x81 + mi * 2]; if (!(c & 0x80) || !(ior[0x42] & 0x80)) { prec[n] = cour[n] = 0; continue; }
        u32 per = per_[n] = 0x10000 - ior[0x80 + mi * 2]; facc[n] += cycles;
        while (facc[n] >= per) { facc[n] -= per; prec[n] = cour[n]; if (fn[n]) { cour[n] = fifo[n][fl[n]]; fl[n] = (fl[n] + 1) & 31; fn[n]--; } if (fn[n] <= 16) dma_son(n); }
    }
}
static void un_echantillon(void) {
    static u32 t; t++; u16 h = ior[0x41];
    if (!(t & 127)) for (int i = 0; i < 4; i++) if (v[i].lenon && v[i].on && --v[i].len <= 0) v[i].on = 0;
    if (!(t & 511)) for (int i = 0; i < 4; i++) if (i != 2 && v[i].volp && --v[i].volt <= 0) { v[i].volt = v[i].volp; if (v[i].vols) { if (v[i].vol < 15) v[i].vol++; } else if (v[i].vol) v[i].vol--; }
    if (!(t & 255) && v[0].on && (ior[0x30] >> 4 & 7) && --v[0].balt <= 0) { v[0].balt = ior[0x30] >> 4 & 7; int s = ior[0x30] & 7, d = v[0].freq >> s; if (s) { v[0].freq += ior[0x30] & 8 ? -d : d; if (v[0].freq > 2047) { v[0].on = 0; v[0].freq = 2047; } } }
    int g = 0, dr = 0; u16 m = ior[0x40]; static const u8 du[4] = {1, 2, 4, 6};
    for (int i = 0; i < 4; i++) {
        if (!v[i].on) continue; int s;
        if (i < 2) { v[i].ph += (u32)(((u64)131072 << 32) / (2048 - v[i].freq) / 32768); s = (v[i].ph >> 29) < du[v[i].duty] ? v[i].vol : -v[i].vol; }
        else if (i == 2) { v[2].ph += (u32)(((u64)65536 << 32) / (2048 - v[2].freq) / 32768); int p = v[2].ph >> 27; u8 b = ((u8 *)ior)[0x90 + p / 2]; int q = (p & 1 ? b & 15 : b >> 4) - 8; static const int vo[8] = {0, 4, 2, 1, 3, 3, 3, 3}; s = q * vo[v[2].vol & 7] / 2; }
        else { u16 c = ior[0x3E]; int r = c & 7, sh = c >> 4 & 15; double f = 524288.0 / (r ? r : 0.5) / (1 << (sh + 1)); static double ac; ac += f / 32768; while (ac >= 1) { ac -= 1; int b = (lfsr ^ lfsr >> 1) & 1; lfsr = lfsr >> 1 | b << 14; if (c & 8) lfsr = (lfsr & ~0x40) | b << 6; } s = lfsr & 1 ? -v[3].vol : v[3].vol; }
        if (m >> (8 + i) & 1) dr += s; if (m >> (12 + i) & 1) g += s;
    }
    g = g * ((m >> 4 & 7) + 1); dr = dr * ((m & 7) + 1); static const int sv[4] = {4, 2, 1, 1}; g = g * 4 / sv[h & 3]; dr = dr * 4 / sv[h & 3];
    for (int n = 0; n < 2; n++) { int a = (int)((prec[n] + (cour[n] - prec[n]) * (float)facc[n] / per_[n]) * (h >> (2 + n) & 1 ? 64 : 32));   /* passage progressif d'une valeur a la suivante */ if (h >> (n ? 13 : 9) & 1) g += a; if (h >> (n ? 12 : 8) & 1) dr += a; }
    g *= 2; dr *= 2; if (g > 32767) g = 32767; if (g < -32768) g = -32768; if (dr > 32767) dr = 32767; if (dr < -32768) dr = -32768;
    if (ec - le < 65000) { anneau[ec & 65535][0] = (s16)g; anneau[ec & 65535][1] = (s16)dr; ec++; }
}
void son_ligne(void) { static u32 fait; u32 a = 1232; while (a >= 512 - fait) { avancer(512 - fait); a -= 512 - fait; fait = 0; un_echantillon(); } avancer(a); fait += a; }
int son_lire(s16 *b, int max) { int n = 0; while (n < max && le != ec) { b[2 * n] = anneau[le & 65535][0]; b[2 * n + 1] = anneau[le & 65535][1]; le++; n++; } return n; }
int fifo_reste(int n) { return fn[n]; }
