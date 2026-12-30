/* By DexterZoo */
/* Notre moteur de rendu. Le jeu remplit une Image par passage ; on la redessine a la taille de la fenetre,
   aussi souvent que l'ecran le permet, en deplacant camera et personnages entre deux images du jeu. */
#include "moteur.h"
#include <windows.h>
#include <math.h>

/* ------------------------------------------------------------------ capture (fil du jeu) */
#define M16(a) (*(u16 *)(iwram + ((a) & 0x7FFF)))
#define M8(a) iwram[(a) & 0x7FFF]
static Image tampon[6]; static int pub_a, pub_b, lu_a, lu_b, cour = 2; static SRWLOCK verrou = SRWLOCK_INIT; s32 affx[2], affy[2];
static struct { int cx, cy, lx, ly, x0, y0, x1, y1, h0, h1, dehors, module, sous, zone; } lat, act;
void affine_debut_image(void) { for (int k = 0; k < 2; k++) { int b = 0x14 + k * 8; affx[k] = (s32)((ior[b] | ior[b + 1] << 16) << 4) >> 4; affy[k] = (s32)((ior[b + 2] | ior[b + 3] << 16) << 4) >> 4; } }
void capturer_ligne(int y) {
    Image *i = &tampon[cour]; memcpy(i->reg[y], ior, 96); memcpy(i->pal[y], palram, 1024); i->aff[y][0] = affx[0]; i->aff[y][1] = affy[0]; i->aff[y][2] = affx[1]; i->aff[y][3] = affy[1];
    for (int k = 0; k < 2; k++) { affx[k] += (s16)ior[0x11 + k * 8]; affy[k] += (s16)ior[0x13 + k * 8]; }
}
/* vraie place des morceaux de personnages : notee quand le jeu les dessine, gardee quand sa liste part a l'ecran */
static struct { int x, y; } note[128]; static s16 place[128][2]; long places_larges;
void note_place(int complet) { static int fait = -1; int k = R[0] & 0xFFFF, x = (s16)R[1], y = (s16)R[2]; if (k > 127) return; if (complet) { note[k].x = x; note[k].y = y; fait = k; return; } if (fait == k) { fait = -1; return; } fait = -1; if (R[2] > 255) places_larges++; note[k].x = x; note[k].y = R[2] > 255 ? y : 0x7FFF; }
void places_copiees(void) { for (int k = 0; k < 128; k++) { const u16 *o = (const u16 *)(oam + k * 8); int y = o[0] & 255, ny = note[k].y, ok = abs((((o[1] & 511) - note[k].x + 256) & 511) - 256) <= 2 && (ny == 0x7FFF || y == (ny & 255) || y == 192); place[k][0] = ok ? (s16)note[k].x : 0x7FFF; place[k][1] = ok ? (s16)ny : 0x7FFF; } }
int transition_a_sauter(void) { int s = M8(0x3002BDD); return M8(0x3002BDC) == 9 && s >= 1 && s <= 7; }
static int s9(int v) { v &= 511; return v > 255 ? v - 512 : v; }
Image *image_capturee(void) {
    static int pg, vx, vy, vz = -1, vlarge; static u16 viv[2][128 * 128];
    Image *i = &tampon[cour]; memcpy(i->vram, vram, sizeof vram); memcpy(i->oam, oam, sizeof oam); memcpy(i->place, place, sizeof place); u16 *r = i->reg[80];
    /* la memoire lue au retour precedent correspond a l'image affichee maintenant, si la camera concorde */
    int ex = s9(r[10] - lat.cx), ey = s9(r[11] - lat.cy); if (abs(ex) <= 8 && abs(ey) <= 8) act = lat;
    ex = s9(r[10] - act.cx); ey = s9(r[11] - act.cy); int m = act.module;
    int jeu = (r[0] & 7) == 0 && r[6] == 0xF842 && abs(ex) <= 8 && abs(ey) <= 8 && (m == 7 || m == 9 || m == 11 || (m >= 14 && m <= 20));
    i->genre = !jeu ? 0 : act.dehors && act.zone < 0x80 ? 1 : 2; i->gx = act.cx + (jeu ? ex : 0); i->gy = act.cy + (jeu ? ey : 0);
    i->x0 = act.x0; i->y0 = act.y0; i->x1 = act.x1 + 240; i->y1 = act.y1 + 160; if (i->genre == 2) { i->y0 = act.h0; i->y1 = act.h1 + 160; } i->tenebres = act.zone >> 6 & 1;
    if (!jeu) { i->gx = i->gy = 0; i->x0 = i->y0 = 0; i->x1 = 240; i->y1 = 160; }
    if (i->genre == 1) {
        i->zone = (i->tenebres << 6) | (i->y0 >> 9 & 7) << 3 | (i->x0 >> 9 & 7);
        /* cases du lieu : d'abord la carte d'origine, puis tout ce que le jeu montre */
        int g = i->x1 - i->x0 > 600; if (vz != i->zone || vx != i->x0 || vy != i->y0 || vlarge != g || pg != 1) {
            vz = i->zone; vx = i->x0; vy = i->y0; vlarge = g;
            for (int k = 0; k < 2; k++) for (int y = 0; y < 128; y++) for (int x = 0; x < 128; x++) viv[k][y * 128 + x] = zones[(vz + (y >> 6) * 8 + (x >> 6)) & 127].carte[k][(y & 63) * 64 + (x & 63)];
        }
        if (!M8(0x3002BDD)) for (int k = 0; k < 2; k++) {
            u16 *a = (u16 *)(i->vram + (k ? 0xA000 : 0xC000)); int tx0 = g ? (i->gx + 7 - i->x0) >> 3 : 0, ty0 = g ? (i->gy + 7 - i->y0) >> 3 : 0, nx = g ? 29 : 64, ny = g ? 19 : 64;
            for (int y = ty0; y < ty0 + ny; y++) for (int x = tx0; x < tx0 + nx; x++) if (x >= 0 && y >= 0 && x < 128 && y < 128) { int X = x & 63, Y = y & 63; viv[k][y * 128 + x] = a[(Y >> 5) * 2048 + (X >> 5) * 1024 + (Y & 31) * 32 + (X & 31)]; }
        }
        memcpy(i->viv, viv, sizeof viv);
    }
    /* camera verrouillee : Link exactement au centre, sans arret aux bords */
    i->cx = jeu ? act.lx - 112 : i->gx; i->cy = jeu ? act.ly - 66 : i->gy; pg = i->genre;
    lat.cx = M16(0x3002B80); lat.cy = M16(0x3002B86); lat.lx = M16(0x30038F4); lat.ly = M16(0x30038F0); lat.y0 = M16(0x3002DA4); lat.y1 = M16(0x3002DA6); lat.x0 = M16(0x3002DA8); lat.x1 = M16(0x3002DAA);
    lat.h0 = lat.y0; lat.h1 = lat.y1;
    if (M8(0x3002BE2)) {                                 /* interieur : limites du quart de salle ou de la salle entiere, murs compris */
        int fx = M8(0x3002C10) ? 2 : 0, fy = M8(0x3002C11) ? 2 : 0; lat.y0 = M16(0x3002DA4 + fy); lat.y1 = M16(0x3002DA8 + fy); lat.x0 = M16(0x3002DAC + fx) - 8; lat.x1 = M16(0x3002DB0 + fx) + 8;
        if (lat.x0 > lat.cx) lat.x0 = lat.cx; if (lat.x1 < lat.cx) lat.x1 = lat.cx; if (lat.y0 > lat.cy) lat.y0 = lat.cy; if (lat.y1 < lat.cy) lat.y1 = lat.cy;   /* passage d'une salle a l'autre */
        int tq = fy ? 512 : 256, bq = (lat.y0 + 80) & ~(tq - 1); lat.h0 = min(lat.y0, bq + 16); lat.h1 = max(lat.y1, bq + tq - 176);
    }
    lat.dehors = !M8(0x3002BE2); lat.module = M8(0x3002BDC); lat.sous = M8(0x3002BDD); lat.zone = M8(0x30030A2);
    AcquireSRWLockExclusive(&verrou); { LARGE_INTEGER h; QueryPerformanceCounter(&h); i->heure = h.QuadPart; } pub_a = pub_b; pub_b = cour; for (cour = 0; cour == pub_a || cour == pub_b || cour == lu_a || cour == lu_b; cour++); ReleaseSRWLockExclusive(&verrou);
    return i;
}
void images_courantes(const Image **a, const Image **b) { AcquireSRWLockExclusive(&verrou); lu_a = pub_a; lu_b = pub_b; *a = &tampon[lu_a]; *b = &tampon[lu_b]; ReleaseSRWLockExclusive(&verrou); }

/* ------------------------------------------------------------------ dessin */
#define LMAX 4096
#define NMAX 1400
typedef struct { s64 x, y; int w, h, W, H, aff, base, pas, coul, pal, prio, mode, fx, fy; s16 p[4]; } Sprite;   /* position en 1/65536 de pixel */
static struct { const Image *i; u32 *s; int pas, L, H, large, haut, largeh, marge, coupe, nsp; s64 vx, vy; s32 inc, inch; u16 palz[128][128]; Sprite sp[128]; int ix[LMAX], ixh[LMAX]; int gxs[LMAX]; } D;
static const u8 LW[3][4] = {{8, 16, 32, 64}, {16, 32, 32, 64}, {8, 8, 16, 32}}, LH[3][4] = {{8, 16, 32, 64}, {8, 8, 16, 32}, {16, 32, 32, 64}};
#define P5(v) ((v) & 0x7FFF)

/* une ligne d'un plan ordinaire, colonnes du jeu g0..g0+n */
static void ligne_plan(const Image *i, int n, int l, int g0, int nb, int gy, u16 *o) {
    const u16 *r0 = i->reg[l]; int serre = i->genre && n && !(r0[4 + n] >> 14 & 1); if (i->genre && n && !(r0[4 + n] >> 15)) gy = gy < 0 ? 0 : gy > 159 ? 159 : gy;
    int salle = i->genre == 2 && n >= 2, sombre = i->genre == 2 && n == 1 && !(r0[5] & 3) && r0[0x28] == 0x3C42;   /* sombre : plan d'obscurite des grottes, prevu pour 240 x 160 */
    const u16 *r = i->reg[l], *pal = i->pal[l]; u16 c = r[4 + n]; int t = c >> 14, car = (c >> 2 & 3) * 0x4000, scr = (c >> 8 & 31) * 0x800, m = c & 0x40, mh = m ? (r[0x26] & 15) + 1 : 1, mv = m ? (r[0x26] >> 4 & 15) + 1 : 1;
    int hx = r[8 + n * 2], vy = r[9 + n * 2] + gy - (gy > 0 ? gy % mv : 0); vy &= t & 2 ? 511 : 255; u32 bl = scr + (vy > 255 ? (t == 3 ? 0x1000 : 0x800) : 0) + (vy & 255) / 8 * 64;
    for (int x = 0; x < nb; x++) {
        int g = g0 + x; if (sombre && (g < 0 || g > 239 || gy < 0 || gy > 159)) { o[x] = 0; continue; } if (serre) g = g < 0 ? 0 : g > 239 ? 239 : g; int X = (hx + (g > 0 ? g - g % mh : g)) & (t & 1 ? 511 : 255); u16 e = *(u16 *)(i->vram + ((bl + (X > 255 ? 0x800 : 0) + (X & 255) / 8 * 2) & 0xFFFE)); if (salle && e == 0x7015) { o[x] = 0; continue; }   /* case de vide autour des salles : noir pur */ int px = e & 0x400 ? 7 - (X & 7) : X & 7, py = e & 0x800 ? 7 - (vy & 7) : vy & 7, v;
        if (c & 0x80) { u32 a = car + (e & 0x3FF) * 64 + py * 8 + px; v = a < 0x10000 ? i->vram[a] : 0; o[x] = v ? P5(pal[v]) : 0x8000; }
        else { u32 a = car + (e & 0x3FF) * 32 + py * 4 + px / 2; v = a < 0x10000 ? i->vram[a] >> (px & 1) * 4 & 15 : 0; o[x] = v ? P5(pal[(e >> 12) * 16 + v]) : 0x8000; }
    }
}
/* une ligne du monde continu */
static void ligne_monde(const Image *i, int k, int l, int wx, int nb, int wy, u16 *o) {
    const u16 *pal = i->pal[l]; const Zone *cz = &zones[i->zone]; int c = k ? 1 : 0;
    for (int x = 0; x < nb; x++) {
        int X = wx + x; if (X < 0 || wy < 0 || X >= 4096 || wy >= 4096) { o[x] = k ? 0x8000 : 0; continue; }
        int ici = X >= i->x0 && X < i->x1 && wy >= i->y0 && wy < i->y1, z = (i->tenebres << 6) | (wy >> 9) << 3 | (X >> 9);
        u16 e = ici ? i->viv[c][((wy - i->y0) >> 3) * 128 + ((X - i->x0) >> 3)] : zones[z].carte[c][(wy >> 3 & 63) * 64 + (X >> 3 & 63)];
        int px = e & 0x400 ? 7 - (X & 7) : X & 7, py = e & 0x800 ? 7 - (wy & 7) : wy & 7, t = e & 0x3FF; const u8 *d = i->vram + t * 32;
        if (!ici) { if (t >= 512) { o[x] = 0x8000; continue; } if (zones[z].feuille[t >> 6] != cz->feuille[t >> 6]) d = zones[z].feuille[t >> 6] + (t & 63) * 32; }
        int v = d[py * 4 + px / 2] >> (px & 1) * 4 & 15; if (!v) { o[x] = 0x8000; continue; } v += (e >> 12) * 16; o[x] = ici || v >= 128 ? P5(pal[v]) : D.palz[z][v];
    }
}
static void ligne_affine(const Image *i, int n, int l, int g0, int nb, u16 *o) {
    const u16 *r = i->reg[l]; u16 c = r[4 + n]; int k = n - 2, b = 0x10 + k * 8, ta = 128 << (c >> 14), car = (c >> 2 & 3) * 0x4000, scr = (c >> 8 & 31) * 0x800;
    for (int x = 0; x < nb; x++) { int px = (i->aff[l][k * 2] + (s16)r[b] * (g0 + x)) >> 8, py = (i->aff[l][k * 2 + 1] + (s16)r[b + 2] * (g0 + x)) >> 8;
        if (c & 0x2000) { px &= ta - 1; py &= ta - 1; } else if (px < 0 || py < 0 || px >= ta || py >= ta) { o[x] = 0x8000; continue; }
        int v = i->vram[(car + i->vram[(scr + py / 8 * (ta / 8) + px / 8) & 0xFFFF] * 64 + (py & 7) * 8 + (px & 7)) & 0xFFFF]; o[x] = v ? P5(i->pal[l][v]) : 0x8000; }
}
static void ligne_image(const Image *i, int m, int l, int g0, int nb, u16 *o) {
    const u8 *p = i->vram + (i->reg[l][0] & 0x10 && m != 3 ? 0xA000 : 0);
    for (int x = 0; x < nb; x++) { int g = g0 + x; if (g < 0 || g >= 240) { o[x] = 0x8000; continue; } if (m == 3) o[x] = P5(((u16 *)i->vram)[l * 240 + g]); else if (m == 4) { int v = p[l * 240 + g]; o[x] = v ? P5(i->pal[l][v]) : 0x8000; } else o[x] = g < 160 && l < 128 ? P5(((u16 *)p)[l * 160 + g]) : 0x8000; }
}
static int dans(int v, int a, int b) { return a <= b ? v >= a && v < b : v >= a || v < b; }
static __forceinline u32 rgb(u32 c) { u32 r = c & 31, g = c >> 5 & 31, b = c >> 10 & 31; return (r << 3 | r >> 2) << 16 | (g << 3 | g >> 2) << 8 | (b << 3 | b >> 2) | 0xFF000000; }

/* ombres : chaque tache d'ombre du jeu donne un point au sol ; la silhouette du personnage y est couchee vers la droite */
typedef struct { s64 x, y; int prio; u8 m[48][64]; } Ombre;                   /* m : silhouette, 40 pixels au-dessus du sol et 8 au-dessous */
static Ombre omb[32]; static int nomb; int avec_ombres = 1;
#define PENTE 0.62f
#define TASSE 0.42f
static void preparer_ombres(void) {
    nomb = 0; if (!avec_ombres || !D.i->genre) return; int k2 = 0, sol[128], ns = 0;
    for (int k = 0; k < D.nsp; k++) { Sprite *q = &D.sp[k]; if (q->base == 0xCC && !q->aff && !q->coul && q->h <= 16 && q->w == q->h) sol[ns++] = k; }
    for (int s = 0; s < ns; s++) {
        Sprite *q = &D.sp[sol[s]]; if (q->w < 0) continue; s64 x = q->x + (8 << 16);
        if (q->w == 8) { int paire = 0; for (int u = 0; u < ns; u++) { Sprite *v = &D.sp[sol[u]]; if (u != s && v->w == 8 && v->y == q->y && v->x - q->x == 8 << 16) paire = 1; if (u != s && v->w == 8 && v->y == q->y && q->x - v->x == 8 << 16) paire = -1; } if (paire < 0) continue; if (!paire) x -= 4 << 16; }
        if (nomb == 32) break; Ombre *o = &omb[nomb++]; o->x = x; o->prio = q->prio; o->y = q->y + (4 << 16); memset(o->m, 0, sizeof o->m);
        for (int k = 0; k < D.nsp; k++) { Sprite *c = &D.sp[k]; if (c->base == 0xCC || c->aff || c->mode == 2) continue; int dx = (int)((c->x - o->x) >> 16) + 32, dy = (int)((c->y - o->y) >> 16) + 40; if (abs(dx + c->w / 2 - 32) > 14 || dy + c->h < 12 || dy + c->h > 48 || dy < 0) continue;
            for (int y = 0; y < c->h; y++) for (int x = 0; x < c->w; x++) { int X = dx + x, Y = dy + y; if (X < 0 || Y < 0 || X > 63 || Y > 47) continue; int px = c->fx ? c->w - 1 - x : x, py = c->fy ? c->h - 1 - y : y; u32 t = c->base + py / 8 * c->pas + px / 8; if (D.i->vram[0x10000 + ((t & 0x3FF) * 32) + (py & 7) * 4 + (px & 7) / 2] >> (px & 1) * 4 & 15) o->m[Y][X] = 1; } }
    }
    for (int k = 0; k < D.nsp; k++) { Sprite *q = &D.sp[k]; if (!(q->base == 0xCC && !q->aff && !q->coul && q->h <= 16 && q->w == q->h)) D.sp[k2++] = *q; } D.nsp = k2;
}
static int ligne_ombre(s64 fy, u8 *o, u8 *etage, int L) {                      /* noirceur du sol, 0 a 255 */
    int vu = 0; float pas = D.inc / 65536.f;
    for (int k = 0; k < nomb; k++) {
        Ombre *b = &omb[k]; float dy = (float)(fy - b->y) / 65536.f; if (dy > 5 || dy < -40 * TASSE - 1) continue; if (!vu) { memset(o, 0, L); vu = 1; }
        float x0 = (float)(D.vx - b->x) / 65536.f; int X0 = max(0, (int)((-20 - x0) / pas)), X1 = min(L, (int)((46 - x0) / pas));
        for (int X = X0; X < X1; X++) {
            float x = x0 + X * pas, e = 1 - x * x / 72 - dy * dy / 14, n = e > 0 ? min(1.f, e * 1.6f) * 105 : 0, s = 0;
            static const float ox[5] = {0, .7f, -.7f, 0, 0}, oy[5] = {0, 0, 0, .3f, -.3f};
            for (int q = 0; q < 5; q++) { float h = -(dy + oy[q]) / TASSE; if (h < -4 || h > 40) continue; float g = .5f + h / 26; int mx = (int)floorf(x + ox[q] * g - PENTE * h + 32), my = (int)floorf(40 - h); if (mx >= 0 && mx < 64 && my >= 0 && my < 48 && b->m[my][mx]) s += (1 - h / 70) * 21; }
            if (s > n) n = s; if (n > o[X]) { o[X] = (u8)n; etage[X] = (u8)b->prio; }
        }
    }
    return vu;
}
static __forceinline u16 assombrir(u32 c, int n) { n = 256 - n; return (u16)(((c & 31) * n + 128) >> 8 | (((c >> 5 & 31) * n + 128) >> 8) << 5 | (((c >> 10 & 31) * n + 128) >> 8) << 10); }

typedef struct { u8 omb[LMAX], etage[LMAX]; u16 haut[2][NMAX]; u16 n[4][NMAX], obj[LMAX]; u8 op[LMAX], om[LMAX], ow[LMAX], w[NMAX]; int cle[132], pcle[132]; } Travail;
static void ligne_barre(const Image *i, int sy, u16 *o) {            /* barre du haut et textes, a leur taille d'origine */
    int nb = D.largeh + 3; if (D.coupe && sy < 56) { ligne_plan(i, 0, sy, 0, 122, sy, o); for (int x = 122; x < nb; x++) o[x] = 0x8000; ligne_plan(i, 0, sy, 122, 118, sy, o + D.largeh - 118); return; }
    ligne_plan(i, 0, sy, -D.marge, nb, sy, o); for (int x = 0; x < nb; x++) if (x < D.marge || x >= D.marge + 240) o[x] = 0x8000;
}
static void bande(int Y0, int Y1, Travail *T) {
    const Image *i = D.i; int gx0 = (int)(D.vx >> 16), nb = D.large + 3, dern = -1; memset(T->pcle, 0xFF, sizeof T->pcle);
    for (int Y = Y0; Y < Y1; Y++) {
        u32 *s = D.s + Y * D.pas; s64 fy = D.vy + (s64)Y * D.inc; int wy = (int)(fy >> 16), gy = wy - i->gy, l = gy < 0 ? 0 : gy > 159 ? 159 : gy, sy = (int)((s64)Y * D.inch >> 16); if (sy > 159) sy = 159;
        int hors = i->genre != 1 && (wy < i->y0 || wy >= i->y1);
        /* ligne identique a la precedente : simple copie */
        int nk = 0; T->cle[nk++] = wy; T->cle[nk++] = sy;
        for (int k = 0; k < D.nsp; k++) { Sprite *q = &D.sp[k]; s64 v = fy - q->y; T->cle[nk++] = v >= 0 && v < (s64)q->H << 16 ? (int)(v >> 16) : -1; }
        int sombre = 0; for (int k = 0; k < nomb; k++) { s64 v = fy - omb[k].y; if (v < 6 << 16 && v > -(18 << 16)) sombre = 1; }
        if (sombre) T->cle[1] = -2 - Y;
        if (dern >= 0 && !memcmp(T->cle, T->pcle, nk * 4)) { memcpy(s, D.s + dern * D.pas, D.L * 4); continue; }
        memcpy(T->pcle, T->cle, nk * 4); dern = Y;
        const u16 *r = i->reg[l], *rh = i->reg[sy]; u16 d = r[0]; int m = d & 7, noir = hors; if (d & 0x80) { for (int X = 0; X < D.L; X++) s[X] = i->genre ? 0xFF000000 : 0xFFFFFFFF; if (i->genre) continue; noir = 0; }
        if (noir) { int b = i->genre && d & 0x100; if (b) ligne_barre(i, sy, T->n[0]); for (int X = 0; X < D.L; X++) s[X] = b && T->n[0][D.ixh[X]] != 0x8000 ? rgb(T->n[0][D.ixh[X]]) : 0xFF000000; continue; }
        int act = d >> 8 & 15; if (m == 1) act &= 7; if (m == 2) act &= 12; if (m >= 3) act &= 4; if (d & 0x80) act = 0; int hud = i->genre && act & 1;
        for (int n = 0; n < 4; n++) if (act >> n & 1) {
            if (m >= 3) ligne_image(i, m, l, gx0, nb, T->n[n]);
            else if ((m == 1 && n == 2) || m == 2) ligne_affine(i, n, l, gx0, nb, T->n[n]);
            else if (n == 0 && hud) ligne_barre(i, sy, T->n[0]);
            else if (i->genre == 1 && (n == 1 || n == 2) && abs(s9(r[8 + n * 2] - i->gx)) <= 64 && abs(s9(r[9 + n * 2] - i->gy)) <= 64) ligne_monde(i, n == 1, l, gx0 + s9(r[8 + n * 2] - i->gx), nb, wy + s9(r[9 + n * 2] - i->gy), T->n[n]);
            else ligne_plan(i, n, l, gx0 - i->gx, nb, gy, T->n[n]);
        }
        int om = ligne_ombre(fy, T->omb, T->etage, D.L), cime = 0;
        if (avec_ombres && i->genre == 1 && act & 2 && !m) { cime = 1; for (int q = 0; q < 2; q++) ligne_monde(i, 1, l, gx0 - 3 - 3 * q + s9(r[10] - i->gx), nb, wy - 3 - 3 * q + s9(r[11] - i->gy), T->haut[q]); }
        /* personnages */
        int LL = D.L; for (int X = 0; X < LL; X++) { T->obj[X] = 0x8000; } memset(T->op, 4, LL); memset(T->om, 0, LL); memset(T->ow, 0, LL);
        if (d & 0x1000) for (int k = 0; k < D.nsp; k++) {
            Sprite *q = &D.sp[k]; int v = T->cle[2 + k]; if (v < 0) continue; s64 u = D.vx - q->x; s64 X0 = u < 0 ? (-u + D.inc - 1) / D.inc : 0; u += X0 * D.inc; s64 fin = (s64)q->W << 16;
            for (int X = (int)X0; X < LL && u < fin; X++, u += D.inc) {
                int kx = (int)(u >> 16), px, py; if (q->aff) { int qx = kx - q->W / 2, qy = v - q->H / 2; px = ((q->p[0] * qx + q->p[1] * qy) >> 8) + q->w / 2; py = ((q->p[2] * qx + q->p[3] * qy) >> 8) + q->h / 2; if (px < 0 || py < 0 || px >= q->w || py >= q->h) continue; }
                else { px = q->fx ? q->w - 1 - kx : kx; py = q->fy ? q->h - 1 - v : v; }
                u32 t = q->base + py / 8 * q->pas + (px / 8 << q->coul), ad = 0x10000 + ((t & 0x3FF) * 32) + (py & 7) * (q->coul ? 8 : 4) + (q->coul ? px & 7 : (px & 7) / 2); int c = i->vram[ad]; if (!q->coul) c = c >> (px & 1) * 4 & 15; if (!c) continue;
                if (q->mode == 2) T->ow[X] = 1; else if (q->prio < T->op[X]) { T->op[X] = (u8)q->prio; T->obj[X] = P5(i->pal[l][256 + (q->coul ? c : q->pal * 16 + c)]); T->om[X] = q->mode == 1; }
            }
        }
        /* fenetres, melanges */
        int fen = d >> 13; u16 bc = r[0x28]; int mode = bc >> 6 & 3, ea = r[0x29] & 31, eb = r[0x29] >> 8 & 31, ey = r[0x2A] & 31; if (ea > 16) ea = 16; if (eb > 16) eb = 16; if (ey > 16) ey = 16;
        if (fen) for (int x = 0; x < nb; x++) {
            int g = gx0 + x - i->gx, w = r[0x25]; if (i->genre) g = g < 0 ? 0 : g > 239 ? 239 : g; 
            if (fen & 1 && dans(l, r[0x22] >> 8, r[0x22] & 255) && dans(g, r[0x20] >> 8, r[0x20] & 255)) w = r[0x24]; else if (fen & 2 && dans(l, r[0x23] >> 8, r[0x23] & 255) && dans(g, r[0x21] >> 8, r[0x21] & 255)) w = r[0x24] >> 8; else w |= 0x80; T->w[x] = (u8)w; }
        int pr[4]; for (int n = 0; n < 4; n++) pr[n] = r[4 + n] & 3; int ordre[4], no = 0; for (int p = 0; p < 4; p++) for (int n = 0; n < 4; n++) if (act >> n & 1 && pr[n] == p) ordre[no++] = n;
        u16 fond = P5(i->pal[l][0]); int nf = 5; if (i->genre == 1 && !fond) { fond = P5(i->pal[l][0x28]); nf = 2; }   /* herbe sous les coins vides, meme quand le jeu noircit le fond */
         int bas = i->x0 - gx0, haut = i->x1 - gx0;
        for (int X = 0; X < LL; X++) {
            int xi = D.ix[X]; if (i->genre != 1 && (xi < bas || xi >= haut) && !(hud && T->n[0][D.ixh[X]] != 0x8000)) { s[X] = 0xFF000000; continue; }
            int w = 0x3F; if (fen) { w = T->w[xi]; if (w & 0x80 && fen & 4 && T->ow[X]) w = r[0x25] >> 8; }
            u16 c1 = fond, c2 = fond; int n1 = nf, n2 = nf, k = 0, ob = T->obj[X] != 0x8000 && w & 16;
            for (int q = 0; q < no; q++) { int n = ordre[q]; if (ob && T->op[X] <= pr[n]) { ob = 0; if (!k) { c1 = T->obj[X]; n1 = 4; } else { c2 = T->obj[X]; n2 = 4; } if (++k == 2) break; }
                if (!(w >> n & 1)) continue; u16 c = T->n[n][n == 0 && hud ? D.ixh[X] : xi]; if (c == 0x8000) continue; if (om || cime) { int z = om && pr[n] >= T->etage[X] && (n || !hud) ? T->omb[X] : 0; if (cime && n == 2) { if (T->haut[0][xi] != 0x8000 && z < 80) z = 80; else if (T->haut[1][xi] != 0x8000 && z < 45) z = 45; } if (z) c = assombrir(c, z); } if (!k) { c1 = c; n1 = n; } else { c2 = c; n2 = n; } if (++k == 2) break; }
            if (ob && k < 2) { if (!k) { c1 = T->obj[X]; n1 = 4; } else { c2 = T->obj[X]; n2 = 4; } }
            int semi = n1 == 4 && T->om[X];
            if ((semi || (mode == 1 && bc >> n1 & 1 && w & 32)) && bc >> (8 + n2) & 1 && n1 != n2) { int q = 0; for (int f = 0; f < 15; f += 5) { int v = ((c1 >> f & 31) * ea + (c2 >> f & 31) * eb) >> 4; q |= (v > 31 ? 31 : v) << f; } c1 = (u16)q; }
            else if (mode >= 2 && bc >> n1 & 1 && w & 32) { int q = 0; for (int f = 0; f < 15; f += 5) { int v = c1 >> f & 31; v = mode == 2 ? v + ((31 - v) * ey >> 4) : v - (v * ey >> 4); q |= v << f; } c1 = (u16)q; }
            s[X] = rgb(c1);
        }
    }
}

/* fils de calcul */
static int nfils; static HANDLE sem_go, sem_fin; static volatile LONG suivant; static Travail *trav;
#define BANDE 32
static void travailler(Travail *T) { for (;;) { int b = InterlockedIncrement(&suivant) - 1; if (b * BANDE >= D.H) return; bande(b * BANDE, min(D.H, (b + 1) * BANDE), T); } }
static DWORD WINAPI fil(LPVOID p) { for (;;) { WaitForSingleObject(sem_go, INFINITE); travailler(p); ReleaseSemaphore(sem_fin, 1, 0); } }
void init_rendu(int n) { nfils = n; trav = calloc(n + 1, sizeof(Travail)); sem_go = CreateSemaphoreA(0, 0, 64, 0); sem_fin = CreateSemaphoreA(0, 0, 64, 0); for (int k = 0; k < n; k++) CreateThread(0, 0, fil, &trav[k + 1], 0, 0); }

int vue_haute = 240, lissage = 4;        /* hauteur de decor visible : la console en montrait 160 ; 240 = une fois et demie, 320 = deux fois, 480 = trois fois ; lissage : calculs par point */
int vue_de(const Image *b) { return !b->genre ? 160 : b->genre == 2 ? min(vue_haute, 400) : vue_haute; }      /* une salle fermee ne depasse pas 512 : inutile de reculer plus */
static int borne(int v, int a, int b) { return v < a ? a : v > b ? b : v; }
static void vue(const Image *i, int large, int haut, int *x, int *y) {      /* coin haut gauche de la vue, en pixels du monde */
    int m = (large - 240) / 2, mh = (haut - 160) / 2;
    if (i->genre) { *x = i->cx - m; *y = i->cy - mh; }
    else { *x = -m; *y = 0; }
}
static int sx9(int v) { v &= 511; return v >= 320 ? v - 512 : v; }
static void couleurs_zone(const Image *b, int z);
static void ou(const Image *i, int k, int *x, int *y) { const u16 *o = (const u16 *)(i->oam + k * 8); *x = sx9(o[1]); *y = o[0] & 255; if (*y >= 224) *y -= 256; if (!i->genre) return; if (i->place[k][0] != 0x7FFF) *x = i->place[k][0]; if (i->place[k][1] != 0x7FFF) { *y = i->place[k][1]; return; }
    /* ombre et petits ajouts : hauteur connue a 256 pres seulement, on prend celle la plus proche du corps dessine juste avant */
    if (i->place[k][0] != 0x7FFF) for (int j = k - 1; j >= 0 && j > k - 11; j--) if (i->place[j][1] != 0x7FFF && abs(i->place[j][0] - *x) < 40) { int v = o[0] & 255, r = v; for (int n = -256; n <= 256; n += 256) if (abs(v + n - i->place[j][1]) < abs(r - i->place[j][1])) r = v + n; *y = r; return; } }
static void preparer(const Image *a, const Image *b, float t, int L, int H) {
    D.i = b; D.L = L; D.H = H; D.haut = vue_de(b); D.inc = (s32)((D.haut << 16) / (double)H + 0.5); D.inch = (s32)((160 << 16) / (double)H + 0.5); D.large = borne((int)((s64)L * D.inc >> 16), 240, NMAX - 8) & ~1; D.largeh = borne((int)((s64)L * D.inch >> 16), 240, NMAX - 8) & ~1; D.marge = (D.largeh - 240) / 2;
    int ax, ay, bx, by; vue(a, D.large, D.haut, &ax, &ay); vue(b, D.large, D.haut, &bx, &by); int lie = a != b && a->genre == b->genre && a->genre && a->tenebres == b->tenebres && abs(ax - bx) <= 16 && abs(ay - by) <= 16; if (!lie) t = 1; int f = (int)(t * 65536);
    D.vx = ((s64)ax << 16) * lie + (lie ? (s64)(bx - ax) * f : (s64)bx << 16); D.vy = ((s64)ay << 16) * lie + (lie ? (s64)(by - ay) * f : (s64)by << 16);
    int fr = (int)(D.vx & 0xFFFF); for (int X = 0; X < L; X++) { D.ix[X] = (int)((fr + (s64)X * D.inc) >> 16); D.ixh[X] = (int)((s64)X * D.inch >> 16); if (D.ixh[X] >= D.largeh) D.ixh[X] = D.largeh - 1; }
    /* personnages, dans l'ordre du jeu */
    D.nsp = 0; for (int k = 0; k < 128; k++) {
        const u16 *o = (const u16 *)(b->oam + k * 8); int fo = o[0] >> 14; if (fo == 3 || (o[0] & 0x300) == 0x200 || (o[0] == 0xA0 && !o[1] && !o[2])) continue;   /* 0xA0 : case inutilisee, rangee sous l'ecran par le jeu */ Sprite *q = &D.sp[D.nsp]; int x, y; ou(b, k, &x, &y);
        q->w = LW[fo][o[1] >> 14]; q->h = LH[fo][o[1] >> 14]; q->aff = o[0] >> 8 & 1; int dbl = q->aff && o[0] & 0x200; q->W = q->w << dbl; q->H = q->h << dbl;
        q->coul = o[0] >> 13 & 1; q->base = o[2] & 0x3FF; q->prio = o[2] >> 10 & 3; q->pal = o[2] >> 12; q->mode = o[0] >> 10 & 3; q->fx = !q->aff && o[1] & 0x1000; q->fy = !q->aff && o[1] & 0x2000; q->pas = b->reg[80][0] & 0x40 ? q->w / 8 << q->coul : 32;
        if (q->aff) { const u16 *g = (const u16 *)(b->oam + (o[1] >> 9 & 31) * 32); for (int j = 0; j < 4; j++) q->p[j] = g[3 + 4 * j]; }
        int wx = x + b->gx, wy = y + b->gy; q->x = (s64)wx << 16; q->y = (s64)wy << 16;
        if (lie && f < 65536) { int best = 13 * 13, rx = 0, ry = 0; for (int j = 0; j < 128; j++) { int jj = (k + j) & 127; const u16 *p = (const u16 *)(a->oam + jj * 8); if ((p[0] ^ o[0]) & 0xFF00 || (p[1] ^ o[1]) & 0xC000 || (p[2] ^ o[2]) & 0xF000 || (j && p[2] != o[2])) continue; int xx, yy; ou(a, jj, &xx, &yy); int ex = xx + a->gx - wx, ey = yy + a->gy - wy, di = ex * ex + ey * ey; if (di < best) { best = di; rx = ex; ry = ey; } if (!j && di < 26) break; } q->x += (s64)rx * (65536 - f); q->y += (s64)ry * (65536 - f); }
        D.nsp++;
    }
    preparer_ombres();
    /* barre du haut : coupee en deux et poussee vers les bords, sauf si un texte la traverse */
    D.coupe = 0; if (b->genre && D.largeh > 240 && b->reg[8][0] & 0x100) { D.coupe = 1; for (int y = 0; y < 56 && D.coupe; y += 3) { u16 z[8]; ligne_plan(b, 0, y, 118, 8, y, z); for (int x = 0; x < 8; x++) if (z[x] != 0x8000) D.coupe = 0; } }
}
/* couleurs d'une zone voisine, accordees a la lumiere du moment */
static void couleurs_zone(const Image *b, int z) {
    const u16 *cu = zones[b->zone].pal, *vi = b->pal[80], *zp = zones[z].pal;
    for (int h = 0; h < 128; h += 8) { int e[3] = {0}; for (int j = 1; j < 8; j++) for (int c = 0; c < 3; c++) e[c] += (vi[h + j] >> c * 5 & 31) - (cu[h + j] >> c * 5 & 31);
        for (int j = 0; j < 8; j++) { if (zp[h + j] == cu[h + j]) { D.palz[z][h + j] = P5(vi[h + j]); continue; } int q = 0; for (int c = 0; c < 3; c++) q |= borne((zp[h + j] >> c * 5 & 31) + e[c] / 7, 0, 31) << c * 5; D.palz[z][h + j] = (u16)q; } }
}
#include "trois_d.c"
void rendre(const Image *a, const Image *b, float t, u32 *sortie, int pas, int L, int H) {
    D.s = sortie; D.pas = pas; preparer(a, b, t, L, H);
    if (b->genre == 1) for (int zy = (int)(D.vy >> 25); zy <= (int)((D.vy >> 16) + D.haut) >> 9; zy++) for (int zx = (int)(D.vx >> 25); zx <= (int)((D.vx >> 16) + D.large + 1) >> 9; zx++) if (zx >= 0 && zy >= 0 && zx < 8 && zy < 8) couleurs_zone(b, b->tenebres << 6 | zy << 3 | zx);
    suivant = 0; if (nfils) ReleaseSemaphore(sem_go, nfils, 0); travailler(&trav[0]); for (int k = 0; k < nfils; k++) WaitForSingleObject(sem_fin, INFINITE);
}
s64 vue_x(void) { return D.vx; }

/* essais : image fabriquee depuis la carte seule, pour regarder n'importe quel lieu du monde de la Lumiere en plein jour */
Image *image_du_lieu(int cx, int cy) {
    static Image i; static s64 h = 1; memset(&i, 0, sizeof i); i.heure = h++; i.genre = 1; int zx = borne(cx >> 9, 0, 7), zy = borne(cy >> 9, 0, 7); i.zone = zy * 8 + zx; i.x0 = zx * 512; i.y0 = zy * 512; i.x1 = i.x0 + 512; i.y1 = i.y0 + 512; i.gx = i.cx = cx - 120; i.gy = i.cy = cy - 80; const Zone *z = &zones[i.zone];
    for (int k = 0; k < 2; k++) for (int y = 0; y < 64; y++) for (int x = 0; x < 64; x++) i.viv[k][y * 128 + x] = z->carte[k][y * 64 + x]; for (int s = 0; s < 8; s++) memcpy(i.vram + s * 0x800, z->feuille[s], 0x800);
    for (int l = 0; l < 160; l++) { i.reg[l][0] = 0x0600; memcpy(i.pal[l], z->pal, 256); } for (int k = 0; k < 128; k++) i.oam[k * 8 + 1] = 2, i.place[k][0] = i.place[k][1] = 0x7FFF; return &i;
}
