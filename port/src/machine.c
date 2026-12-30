/* By DexterZoo */
/* Memoire, registres, DMA, minuteries, interruptions, fonctions systeme et sauvegarde. */
#include "moteur.h"
#include <stdio.h>
#include <math.h>

u32 R[16], suite; int saute, instr_ligne = 600; s32 budget = 0;
__declspec(align(16)) u8 ewram[0x40000], iwram[0x8000], vram[0x18000], palram[0x400], oam[0x400];
u8 *rom; u32 taille_rom; u16 ior[0x200]; u32 no_image;
extern const Entree table_fonctions[], table_ram[]; extern const int nb_fonctions, nb_ram;
static Fct *acces;                                         /* une case par demi-mot de ROM */
int ligne; static int en_irq_masque; static u32 irq_vues; static u32 mode = 0x1F, spsr_irq, banc[2][2]; u16 touches = 0x3FF;
void image_finie(void); void arret(const char *m);
#define IO(a) ior[((a) & 0x3FF) >> 1]
#define INSTR_PAR_LIGNE instr_ligne

/* ------------------------------------------------------------------ appels */
void init_appels(void) {
    acces = calloc(0x800000, sizeof(Fct));
    for (int i = 0; i < nb_fonctions; i++) acces[(table_fonctions[i].a & 0x1FFFFFF) >> 1] = table_fonctions[i].f;
}
void appel(u32 a) {
    u32 z = a >> 24;
    if ((z == 8 || z == 9) && (a & 0x1FFFFFF) < 0x1000000) { Fct f = acces[(a & 0x1FFFFFF) >> 1]; if (f) { f(); return; } }
    else for (int i = 0; i < nb_ram; i++) if (table_ram[i].a == (a & ~1u)) { table_ram[i].f(); return; }
    char m[400]; int n = sprintf(m, "fonction inconnue %08X (lr=%08X, sp=%08X)", a, R[14], R[13]);
    if (z == 2 || z == 3) {                                /* code copie en RAM : retrouve sa source */
        u8 *p = z == 2 ? ewram + (a & 0x3FFFE) : iwram + (a & 0x7FFE);
        for (u32 o = 0; o + 24 < taille_rom; o += 2) if (!memcmp(rom + o, p, 24)) { n += sprintf(m + n, "\n  copie de %08X -> parametre 0x%08X:0x%08X:0x%08X", 0x08000000 + o, 0x08000000 + o, a & ~1u, (0x08000000 + o) | (a & 1)); break; }
    }
    arret(m);
}
void saut_inconnu(u32 p, u32 c) { char m[100]; sprintf(m, "saut inconnu en %08X vers %08X", p, c); arret(m); }
void invalide_en(const char *f, int l) { char m[300]; sprintf(m, "instruction invalide, %s:%d", f, l); arret(m); }

/* ------------------------------------------------------------------ etat du processeur */
static int no_banc(u32 m) { return (m & 0x1F) == 0x12; }
u32 lire_psr(int s, u32 zn, u32 c, u32 v) { return s ? spsr_irq : (zn & 0x80000000) | (zn == 0) << 30 | (c & 1) << 29 | (v & 1) << 28 | en_irq_masque << 7 | mode; }
void ecrire_psr(int s, int ch, u32 v) {
    if (!(ch & 1)) return;
    if (s) { spsr_irq = v; return; }
    int a = no_banc(mode), b = no_banc(v);
    if (a != b) { banc[a][0] = R[13]; banc[a][1] = R[14]; R[13] = banc[b][0]; R[14] = banc[b][1]; }
    mode = v & 0x1F; en_irq_masque = v >> 7 & 1;
}
static void servir_irq(void) {
    static int prof = 0;
    if (en_irq_masque || !(IO(0x208) & 1) || !(IO(0x200) & IO(0x202)) || prof > 4) return;
    u32 S[16], m = mode, sp = spsr_irq, e = en_irq_masque, B[2][2]; memcpy(S, R, 64); memcpy(B, banc, sizeof B);
    irq_vues |= IO(0x200) & IO(0x202);
    if (!no_banc(mode)) { banc[0][0] = R[13]; banc[0][1] = R[14]; R[13] = banc[1][0] ? banc[1][0] : 0x03007FA0; }
    spsr_irq = m; mode = 0x12; en_irq_masque = 1; R[13] -= 24; R[0] = 0x04000000; R[14] = 0x138;
    s32 bu = budget; u32 su = suite; suite = 0; prof++; appel(r32(0x03007FFC)); prof--; suite = su; budget = bu < budget ? bu : budget;
    memcpy(R, S, 64); memcpy(banc, B, sizeof B); mode = m; spsr_irq = sp; en_irq_masque = e;
}

/* ------------------------------------------------------------------ DMA */
static struct { u32 s, d; } dm[4];
static u32 ee_adr; static u8 eeprom[0x2000]; static int ee_mode, ee_pos; static u64 ee_lu; int sauvegarde_modifiee;
u8 *zone_sauvegarde(void) { return eeprom; }
static void eeprom_ecrit(u32 src, int n) {                 /* suite de bits envoyee par DMA */
    int ab = n > 80 ? n - 67 : n - 3; if (ab != 6 && ab != 14) return;
    int cmd = (r16(src) & 1) << 1 | (r16(src + 2) & 1); u32 a = 0; src += 4;
    for (int i = 0; i < ab; i++, src += 2) a = a << 1 | (r16(src) & 1);
    a = (a & 0x3FF) * 8;
    if (cmd == 3) { ee_adr = a; ee_mode = 1; ee_pos = 0; }
    else if (cmd == 2) { for (int i = 0; i < 8; i++) { u8 v = 0; for (int b = 0; b < 8; b++, src += 2) v = v << 1 | (r16(src) & 1); eeprom[a + i] = v; } ee_mode = 0; sauvegarde_modifiee = 60; }
}
static u16 eeprom_lit(void) {
    if (!ee_mode) return 1;
    int p = ee_pos++; if (p < 4) return 0;
    p -= 4; if (p >= 63) ee_mode = 0;
    return eeprom[ee_adr + p / 8] >> (7 - p % 8) & 1;
}
static void dma(int n) {
    u32 b = 0xB0 + n * 12; u16 c = IO(b + 10); u32 nb = IO(b + 8), s = dm[n].s, d = dm[n].d; int son = (n == 1 || n == 2) && (c >> 12 & 3) == 3;
    if (!nb) nb = n == 3 ? 0x10000 : 0x4000;
    int l = c >> 10 & 1; if (son) { nb = 4; l = 1; }
    int t = l ? 4 : 2, sd = c >> 5 & 3, ss = c >> 7 & 3; s32 pd = son ? 0 : sd == 1 ? -t : sd == 2 ? 0 : t, ps = ss == 1 ? -t : ss == 2 ? 0 : t;
    if (d >> 24 == 0x0D && !l) { eeprom_ecrit(s, nb); s += 2 * nb; }
    else if (s >> 24 == 0x0D && !l) { for (u32 i = 0; i < nb; i++, d += 2) w16(d, eeprom_lit()); }
    else for (u32 i = 0; i < nb; i++, s += ps, d += pd) if (l) w32(d, r32(s & ~3u)); else w16(d, r16(s & ~1u));
    dm[n].s = s; if (sd != 3 && !son) dm[n].d = d; else if (sd == 3) dm[n].d = (IO(b + 4) | IO(b + 6) << 16) & 0x0FFFFFFF;
    if (c & 0x4000) IO(0x202) |= 0x100 << n;
    if (!(c & 0x200) || !(c >> 12 & 3)) IO(b + 10) &= 0x7FFF;
}
static void dma_quand(int q) { for (int n = 0; n < 4; n++) { u16 c = IO(0xB0 + n * 12 + 10); if (c & 0x8000 && (c >> 12 & 3) == q) dma(n); } }
int trace_dma, nb_dma[2]; void dma_son(int f) { nb_dma[f]++; for (int n = 1; n < 3; n++) { u16 c = IO(0xB0 + n * 12 + 10); if (c & 0x8000 && (c >> 12 & 3) == 3 && (dm[n].d & 0xFF) == (f ? 0xA4u : 0xA0u)) dma(n); } }

/* ------------------------------------------------------------------ minuteries */
static u32 mi_cpt[4], mi_recharge[4], mi_reste[4];
static void minuteries(int cycles) {
    static const int dec[4] = {0, 6, 8, 10}; int deb = 0;
    for (int i = 0; i < 4; i++) {
        u16 c = IO(0x102 + i * 4); int n = deb; deb = 0; if (!(c & 0x80)) continue;
        if (!(c & 4) || !i) { mi_reste[i] += cycles; n = mi_reste[i] >> dec[c & 3]; mi_reste[i] &= (1 << dec[c & 3]) - 1; }
        mi_cpt[i] += n; while (mi_cpt[i] > 0xFFFF) { mi_cpt[i] = mi_cpt[i] - 0x10000 + mi_recharge[i]; deb++; if (deb > 2000) break; }
        if (deb && c & 0x40) IO(0x202) |= 8 << i;
    }
}

/* ------------------------------------------------------------------ registres */
u16 io_r16(u32 a) {
    a &= 0x3FE;
    switch (a) {
    case 0x004: return (ior[2] & 0xFF38) | (ligne >= 160 && ligne < 227) | ((ligne == (ior[2] >> 8)) << 2) | (budget < INSTR_PAR_LIGNE / 5 ? 2 : 0);
    case 0x006: return (u16)ligne;
    case 0x100: case 0x104: case 0x108: case 0x10C: return (u16)mi_cpt[(a - 0x100) >> 2];
    case 0x130: return touches;
    case 0x088: return ior[0x44];
    }
    return ior[a >> 1];
}
u8 io_r8(u32 a) { return (u8)(io_r16(a) >> (a & 1) * 8); }
u32 io_r32(u32 a) { return io_r16(a) | io_r16(a + 2) << 16; }
extern s32 affx[2], affy[2];
static s32 s28(u32 v) { return (s32)(v << 4) >> 4; }
void io_w16(u32 a, u16 v) {
    a &= 0x3FE; u16 av = ior[a >> 1];
    if (a == 0x202) { ior[0x101] &= ~v; return; }
    if (a == 0x006 || a == 0x130) return;
    if (a >= 0xA0 && a < 0xA8) { ior[a >> 1] = v; if (a & 2) fifo_ecrit((a - 0xA0) >> 2, ior[(a >> 1) - 1] | v << 16); return; }
    if (a >= 0x60 && a < 0xA0) { son_ecrit(a, v); return; }
    ior[a >> 1] = v;
    if (a >= 0xB0 && a < 0xE0) {
        int n = (a - 0xB0) / 12; u32 b = 0xB0 + n * 12;
        if (a == b + 10 && v & 0x8000 && !(av & 0x8000)) {
            dm[n].s = (IO(b) | IO(b + 2) << 16) & 0x0FFFFFFF; dm[n].d = (IO(b + 4) | IO(b + 6) << 16) & 0x0FFFFFFF; if (trace_dma && (n == 1 || n == 2)) { extern int fifo_reste(int); printf("image %u ligne %d DMA%d depart %08X mode %04X : %d envois depuis le dernier, file %d\n", no_image, ligne, n, dm[n].s, v, nb_dma[n - 1], fifo_reste(n - 1)); nb_dma[n - 1] = 0; } if (!(v >> 12 & 3)) dma(n);
        }
    } else if (a >= 0x100 && a < 0x110) {
        int i = (a - 0x100) >> 2; if (!(a & 2)) { mi_recharge[i] = v; ior[a >> 1] = v; } else if (v & 0x80 && !(av & 0x80)) { mi_cpt[i] = mi_recharge[i]; mi_reste[i] = 0; }
    } else if (a == 0x28 || a == 0x2A) affx[0] = s28(ior[0x14] | ior[0x15] << 16);
    else if (a == 0x2C || a == 0x2E) affy[0] = s28(ior[0x16] | ior[0x17] << 16);
    else if (a == 0x38 || a == 0x3A) affx[1] = s28(ior[0x1C] | ior[0x1D] << 16);
    else if (a == 0x3C || a == 0x3E) affy[1] = s28(ior[0x1E] | ior[0x1F] << 16);
}
void io_w8(u32 a, u8 v) {
    u32 b = a & 0x3FE; if (b == 0x300) { if (a & 1) while (!(IO(0x200) & IO(0x202))) { budget = -1; tranche(); } return; }
    if (b == 0x202) { ior[0x101] &= ~(v << (a & 1) * 8); return; }
    u16 o = b >= 0x60 && b < 0xA0 ? ior[b >> 1] : ior[b >> 1]; io_w16(b, a & 1 ? (o & 0xFF) | v << 8 : (o & 0xFF00) | v);
}
void io_w32(u32 a, u32 v) { io_w16(a, (u16)v); io_w16(a + 2, (u16)(v >> 16)); }

static u32 vm(u32 a) { a &= 0x1FFFF; return a >= 0x18000 ? a - 0x8000 : a; }
u16 lent_r16(u32 a) {
    switch (a >> 24) { case 4: return io_r16(a); case 5: return *(u16 *)(palram + (a & 0x3FE)); case 6: return *(u16 *)(vram + (vm(a) & ~1u)); case 7: return *(u16 *)(oam + (a & 0x3FE)); case 0xD: return eeprom_lit(); case 0xA: case 0xB: case 0xC: return 0; }
    return 0;
}
u8 lent_r8(u32 a) { return a >> 24 == 0xD ? 0 : (u8)(lent_r16(a) >> (a & 1) * 8); }
u32 lent_r32(u32 a) { u32 b = a & ~3u, v = lent_r16(b) | lent_r16(b + 2) << 16; return a & 3 ? _rotr(v, (a & 3) * 8) : v; }
void places_copiees(void);
void lent_w16(u32 a, u16 v) {
    switch (a >> 24) { case 4: io_w16(a, v); break; case 5: *(u16 *)(palram + (a & 0x3FE)) = v; break; case 6: *(u16 *)(vram + (vm(a) & ~1u)) = v; break; case 7: *(u16 *)(oam + (a & 0x3FE)) = v; if ((a & 0x3FE) == 0x3FE) places_copiees(); break; }      /* derniere case ecrite : la liste entiere est arrivee */
}
void lent_w8(u32 a, u8 v) {
    switch (a >> 24) { case 4: io_w8(a, v); break; case 5: lent_w16(a, v * 0x101); break; case 6: if (vm(a) < ((ior[0] & 7) >= 3 ? 0x14000u : 0x10000u)) lent_w16(a, v * 0x101); break; }
}
void lent_w32(u32 a, u32 v) {
    if (a >> 24 == 4) { io_w32(a & ~3u, v); return; }
    lent_w16(a & ~3u, (u16)v); lent_w16((a & ~3u) + 2, (u16)(v >> 16));
}

/* ------------------------------------------------------------------ le temps */
void tranche(void) {
    static int dedans = 0; if (dedans) { budget = 100; return; } dedans = 1;
    budget += INSTR_PAR_LIGNE; if (budget < 0) budget = INSTR_PAR_LIGNE;
    if (ligne < 160) { capturer_ligne(ligne); dma_quand(2); }
    if (ior[2] & 0x10) ior[0x101] |= 2;
    minuteries(1232); if (!saute) son_ligne();
    if (++ligne == 228) { ligne = 0; affine_debut_image(); }
    if (ligne == 160) { if (ior[2] & 8) ior[0x101] |= 1; dma_quand(1); no_image++; image_finie(); }
    if ((ior[2] & 0x20) && ligne == ior[2] >> 8) ior[0x101] |= 4;
    dedans = 0; servir_irq();
}

/* ------------------------------------------------------------------ fonctions systeme (BIOS) */
static void lz(int v) {
    u32 s = R[0], d = R[1], n = r32(s) >> 8, o = 0; s += 4; static u8 t[0x100000]; if (n > sizeof t) n = sizeof t;
    while (o < n) { u8 f = r8(s++); for (int b = 7; b >= 0 && o < n; b--) if (f >> b & 1) { u8 x = r8(s++), y = r8(s++); u32 q = ((x & 15) << 8 | y) + 1; for (int k = (x >> 4) + 3; k-- && o < n; o++) t[o] = o >= q ? t[o - q] : 0; } else t[o++] = r8(s++); }
    if (v) for (u32 i = 0; i < n; i += 2) w16(d + i, t[i] | t[i + 1] << 8); else for (u32 i = 0; i < n; i++) w8(d + i, t[i]);
}
void swi(int n) {
    switch (n) {
    case 0: arret("redemarrage"); break;
    case 1: { u32 f = R[0]; if (f & 1) memset(ewram, 0, sizeof ewram); if (f & 2) memset(iwram, 0, 0x7E00); if (f & 4) memset(palram, 0, sizeof palram); if (f & 8) memset(vram, 0, sizeof vram); if (f & 16) memset(oam, 0, sizeof oam); break; }
    case 2: case 3: do { budget = -1; tranche(); } while (!(IO(0x200) & IO(0x202)) && !irq_vues); irq_vues = 0; break;
    case 5: R[0] = R[1] = 1;
    case 4: { u32 m = R[1]; if (R[0]) irq_vues &= ~m; IO(0x208) = 1; while (!(irq_vues & m)) { budget = -1; tranche(); } irq_vues &= ~m; break; }
    case 6: { s32 a = (s32)R[0], b = (s32)R[1]; if (!b) break; R[0] = (u32)(a / b); R[1] = (u32)(a % b); R[3] = (u32)abs((s32)R[0]); break; }
    case 7: { s32 a = (s32)R[1], b = (s32)R[0]; if (!b) break; R[0] = (u32)(a / b); R[1] = (u32)(a % b); R[3] = (u32)abs((s32)R[0]); break; }
    case 8: R[0] = (u32)sqrt((double)R[0]); break;
    case 9: R[0] = (u16)(s16)(atan((s16)R[0] / 16384.0) * 32768 / 3.14159265358979); break;
    case 10: R[0] = (u16)(int)(atan2((s16)R[1], (s16)R[0]) * 32768 / 3.14159265358979); break;
    case 11: { u32 s = R[0], d = R[1], c = R[2], k = c & 0x1FFFFF; int fixe = c >> 24 & 1;
        if (c >> 26 & 1) { s &= ~3u; d &= ~3u; u32 v = r32(s); for (; k--; d += 4) { if (!fixe) { v = r32(s); s += 4; } w32(d, v); } }
        else { s &= ~1u; d &= ~1u; u16 v = r16(s); for (; k--; d += 2) { if (!fixe) { v = r16(s); s += 2; } w16(d, v); } } break; }
    case 12: { u32 s = R[0] & ~3u, d = R[1] & ~3u, c = R[2], k = ((c & 0x1FFFFF) + 7) & ~7u, v = r32(s); for (; k--; d += 4) { if (!(c >> 24 & 1)) { v = r32(s); s += 4; } w32(d, v); } break; }
    case 14: for (u32 s = R[0], d = R[1], k = R[2]; k--; s += 20, d += 16) {
        double cx = (s32)r32(s) / 256.0, cy = (s32)r32(s + 4) / 256.0, x = (s16)r16(s + 8), y = (s16)r16(s + 10), sx = (s16)r16(s + 12) / 256.0, sy = (s16)r16(s + 14) / 256.0, t = (r16(s + 16) >> 8) / 128.0 * 3.14159265358979;
        double a = cos(t) * sx, b = -sin(t) * sx, c = sin(t) * sy, e = cos(t) * sy; w16(d, (int)(a * 256)); w16(d + 2, (int)(b * 256)); w16(d + 4, (int)(c * 256)); w16(d + 6, (int)(e * 256)); w32(d + 8, (u32)(s32)((cx - a * x - b * y) * 256)); w32(d + 12, (u32)(s32)((cy - c * x - e * y) * 256)); } break;
    case 15: for (u32 s = R[0], d = R[1], k = R[2], o = R[3]; k--; s += 8, d += 4 * o) {
        double sx = (s16)r16(s) / 256.0, sy = (s16)r16(s + 2) / 256.0, t = (r16(s + 4) >> 8) / 128.0 * 3.14159265358979;
        w16(d, (int)(cos(t) * sx * 256)); w16(d + o, (int)(-sin(t) * sx * 256)); w16(d + 2 * o, (int)(sin(t) * sy * 256)); w16(d + 3 * o, (int)(cos(t) * sy * 256)); } break;
    case 17: lz(0); break;
    case 18: lz(1); break;
    case 20: case 21: { u32 s = R[0], d = R[1], k = r32(s) >> 8, o = 0; s += 4; static u8 t[0x40000]; while (o < k) { u8 f = r8(s++); int l = (f & 127) + (f & 128 ? 3 : 1); if (f & 128) { u8 v = r8(s++); while (l-- && o < k) t[o++] = v; } else while (l-- && o < k) t[o++] = r8(s++); }
        for (o = 0; o < k; o += 2) w16(d + o, t[o] | t[o + 1] << 8); break; }
    case 13: R[0] = 0xBAAE187F; break;
    case 25: IO(0x88) = (IO(0x88) & 0xFC00) | (R[0] ? 0x200 : 0); break;
    case 31: { double f = r32(R[0] + 4) / pow(2, (180 - (s32)(R[1] & 255) - (R[2] & 255) / 256.0) / 12); R[0] = (u32)f; break; }
    default: { char m[60]; sprintf(m, "fonction systeme %d absente", n); arret(m); }
    }
}
