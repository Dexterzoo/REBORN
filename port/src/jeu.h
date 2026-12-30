/* By DexterZoo */
/* Interface entre le code traduit du jeu et notre moteur. */
#pragma once
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <intrin.h>
#pragma warning(disable:4102 4702 4127 4100 4189 4146 4245 4244 4390 4065 4060)
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64;
typedef int8_t s8; typedef int16_t s16; typedef int32_t s32; typedef int64_t s64;
typedef void (*Fct)(void);
typedef struct { u32 a; Fct f; } Entree;

extern u32 R[16];
extern s32 budget;                       /* instructions restantes avant la prochaine ligne d'ecran */
extern u8 *rom, ewram[0x40000], iwram[0x8000], vram[0x18000], palram[0x400], oam[0x400];
extern u32 taille_rom;
extern u32 suite;                        /* saut sans retour : adresse de retour heritee de l'appelant */

void tranche(void);                      /* fait avancer l'ecran d'une ligne, puis sert les interruptions */
void appel(u32 a);                       /* appel par adresse */
void swi(int n);
void saut_inconnu(u32 p, u32 cible);
void invalide_en(const char *f, int l);
u32 lire_psr(int s, u32 zn, u32 c, u32 v);
void ecrire_psr(int s, int champs, u32 v);
u32 io_r32(u32 a); u16 io_r16(u32 a); u8 io_r8(u32 a);
void io_w32(u32 a, u32 v); void io_w16(u32 a, u16 v); void io_w8(u32 a, u8 v);
u32 lent_r32(u32 a); u16 lent_r16(u32 a); u8 lent_r8(u32 a);
void lent_w32(u32 a, u32 v); void lent_w16(u32 a, u16 v); void lent_w8(u32 a, u8 v);

static __forceinline u32 r32(u32 a) {
    switch (a >> 24) {
    case 2: { u32 v = *(u32 *)(ewram + (a & 0x3FFFC)); return a & 3 ? _rotr(v, (a & 3) * 8) : v; }
    case 3: { u32 v = *(u32 *)(iwram + (a & 0x7FFC)); return a & 3 ? _rotr(v, (a & 3) * 8) : v; }
    case 8: case 9: { u32 o = a & 0x1FFFFFC; if (o < taille_rom) { u32 v = *(u32 *)(rom + o); return a & 3 ? _rotr(v, (a & 3) * 8) : v; } return 0; }
    }
    return lent_r32(a);
}
static __forceinline u16 r16(u32 a) {
    switch (a >> 24) {
    case 2: return *(u16 *)(ewram + (a & 0x3FFFE));
    case 3: return *(u16 *)(iwram + (a & 0x7FFE));
    case 8: case 9: { u32 o = a & 0x1FFFFFE; return o < taille_rom ? *(u16 *)(rom + o) : 0; }
    }
    return lent_r16(a);
}
static __forceinline u8 r8(u32 a) {
    switch (a >> 24) {
    case 2: return ewram[a & 0x3FFFF];
    case 3: return iwram[a & 0x7FFF];
    case 8: case 9: { u32 o = a & 0x1FFFFFF; return o < taille_rom ? rom[o] : 0; }
    }
    return lent_r8(a);
}
static __forceinline void w32(u32 a, u32 v) { if (a >> 24 == 2) *(u32 *)(ewram + (a & 0x3FFFC)) = v; else if (a >> 24 == 3) *(u32 *)(iwram + (a & 0x7FFC)) = v; else lent_w32(a, v); }
static __forceinline void w16(u32 a, u32 v) { if (a >> 24 == 2) *(u16 *)(ewram + (a & 0x3FFFE)) = (u16)v; else if (a >> 24 == 3) *(u16 *)(iwram + (a & 0x7FFE)) = (u16)v; else lent_w16(a, (u16)v); }
static __forceinline void w8(u32 a, u32 v) { if (a >> 24 == 2) ewram[a & 0x3FFFF] = (u8)v; else if (a >> 24 == 3) iwram[a & 0x7FFF] = (u8)v; else lent_w8(a, (u8)v); }

/* Operations avec drapeaux : ZN garde le resultat, CF la retenue, VF le depassement. */
#define ADDS(D, A, B) { u32 a_ = (A), b_ = (B), r_ = a_ + b_; CF = r_ < a_; VF = (~(a_ ^ b_) & (a_ ^ r_)) >> 31; D = ZN = r_; }
#define SUBS(D, A, B) { u32 a_ = (A), b_ = (B), r_ = a_ - b_; CF = a_ >= b_; VF = ((a_ ^ b_) & (a_ ^ r_)) >> 31; D = ZN = r_; }
#define CMP(A, B) { u32 a_ = (A), b_ = (B); ZN = a_ - b_; CF = a_ >= b_; VF = ((a_ ^ b_) & (a_ ^ ZN)) >> 31; }
#define CMN(A, B) { u32 a_ = (A), b_ = (B); ZN = a_ + b_; CF = ZN < a_; VF = (~(a_ ^ b_) & (a_ ^ ZN)) >> 31; }
#define ADCS(D, A, B) { u32 a_ = (A), b_ = (B); u64 q_ = (u64)a_ + b_ + CF; u32 r_ = (u32)q_; VF = (~(a_ ^ b_) & (a_ ^ r_)) >> 31; CF = (u32)(q_ >> 32); D = ZN = r_; }
#define SBCS(D, A, B) { u32 a_ = (A), b_ = (B); u32 e_ = !CF, r_ = a_ - b_ - e_; VF = ((a_ ^ b_) & (a_ ^ r_)) >> 31; CF = (u64)a_ >= (u64)b_ + e_; D = ZN = r_; }
#define LSLR(D, S) { u32 n_ = (S) & 255; if (n_) { CF = n_ <= 32 ? (D >> (32 - n_)) & 1 : 0; if (n_ == 32) CF = D & 1; D = n_ < 32 ? D << n_ : 0; } ZN = D; }
#define LSRR(D, S) { u32 n_ = (S) & 255; if (n_) { CF = n_ <= 32 ? (D >> (n_ - 1)) & 1 : 0; D = n_ < 32 ? D >> n_ : 0; } ZN = D; }
#define ASRR(D, S) { u32 n_ = (S) & 255; if (n_) { if (n_ > 31) { CF = D >> 31; D = (u32)((s32)D >> 31); } else { CF = (D >> (n_ - 1)) & 1; D = (u32)((s32)D >> n_); } } ZN = D; }
#define RORR(D, S) { u32 n_ = (S) & 255; if (n_) { n_ &= 31; if (n_) D = _rotr(D, n_); CF = D >> 31; } ZN = D; }
static __forceinline u32 decale(int t, u32 v, u32 n, u32 c) {
    if (!n) return v;
    switch (t) { case 0: return n < 32 ? v << n : 0; case 1: return n < 32 ? v >> n : 0; case 2: return (u32)((s32)v >> (n < 32 ? n : 31)); default: return _rotr(v, n & 31); }
}
static __forceinline u32 decale_c(int t, u32 v, u32 n, u32 c) {
    if (!n) return c;
    switch (t) { case 0: return n <= 32 ? (n == 32 ? v & 1 : v >> (32 - n) & 1) : 0; case 1: return n <= 32 ? v >> (n - 1) & 1 : 0; case 2: return n < 32 ? v >> (n - 1) & 1 : v >> 31; default: return n & 31 ? v >> ((n & 31) - 1) & 1 : v >> 31; }
}
#define RETOUR u32 ret = R[14]; if (suite) { ret = suite; suite = 0; }
#define T(n) budget -= (n)
#define BOUCLE(L) { if (budget < 0) tranche(); goto L; }
#ifdef TRACE
void entree_trace(u32 a);
#define ENTREE(a) entree_trace(a); if (budget < 0) tranche()
#else
#define ENTREE(a) if (budget < 0) tranche()
#endif
#define RETOUR_BX(x) { u32 t_ = (x); if (((t_ ^ ret) & ~1u) == 0) return; suite = ret; appel(t_); return; }
#define invalide() invalide_en(__FILE__, __LINE__)

