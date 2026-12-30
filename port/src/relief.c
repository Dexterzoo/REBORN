/* By DexterZoo */
/* Hauteurs du monde de la Lumiere, deduites des dessins.
   Le jeu dessine en projection oblique : un point de hauteur Z apparait Z pixels plus haut. Une face sud de falaise de n pixels
   vaut donc un mur de n pixels. On relie les sols entre eux (pente douce) et chaque falaise impose son denivele. */
#include "moteur.h"
#include <windows.h>
#include <stdio.h>
#include <math.h>
#define N 512
#define P 4096
s16 *rel_sol, *rel_obj, *rel_ter; u8 *rel_mur;      /* mur : pour les parois, distance au pied et au sommet ; 255 = dessin d'origine, 254 = sol */
 volatile LONG relief_pret; u8 rel_genre[1024];   /* seiziemes de pixel ; genre : 1 arbre, 2 buisson, 3 poteau ou pierre, 4 maison */
enum { SOL, SUD, FLANC, NORD, EAU };
static u8 type[N][N]; static float z[N][N];
static u16 e_(int k, int x, int y) { return zones[(y >> 6) * 8 + (x >> 6)].carte[k][(y & 63) * 64 + (x & 63)]; }
static int pix(int k, int X, int Y) {                          /* couleur 0 a 15 d'un pixel de couche */
    int x = X >> 3, y = Y >> 3; u16 e = e_(k, x, y); int t = e & 0x3FF, a = X & 7, b = Y & 7; if (t >= 512) return 0; if (e & 0x400) a = 7 - a; if (e & 0x800) b = 7 - b;
    return zones[(y >> 6) * 8 + (x >> 6)].feuille[t >> 6][(t & 63) * 32 + b * 4 + a / 2] >> (a & 1) * 4 & 15;
}
static int rang_arbre(int t) { static const int d[9] = {0, 6, 14, 20, 28, 37, 45, 53, 64}; for (int k = 0; k < 8; k++) if (t < d[k + 1]) return k; return 7; }
/* rangee dans l'arbre : quelques cases servent a deux rangees, on suit alors l'avis des voisines */
static int rangee(int k, int x, int y) {
    int v[8] = {0}, b = 0; for (int d = -3; d <= 3; d++) { int u = x + d; if (u < 0 || u >= N) continue; int t = e_(k, u, y) & 0x3FF; if (t >= 0x3C || t == 0x23) { if (d > 0) break; memset(v, 0, sizeof v); continue; } v[rang_arbre(t)] += t == 0x0A ? 1 : 2; }
    for (int i = 1; i < 8; i++) if (v[i] > v[b]) b = i; return b;
}
/* colonne dans l'arbre, 0 a 7 : un arbre fait 6 cases de large, les colonnes 0 et 6 sont la couture entre deux arbres */
static int colonne(int k, int x, int y) {
    if (x < 0 || x >= N) return -1; int t = e_(k, x, y) & 0x3FF; if (t >= 0x3C || t == 0x23) return -1; if (t == 0x24) return 7;
    if (t == 0x0A) { int g = x ? e_(k, x - 1, y) & 0x3FF : 999, d = x < N - 1 ? e_(k, x + 1, y) & 0x3FF : 999; return g == 0x10 || d == 0x0A ? 3 : 4; }
    if (t < 6) return t == 5 ? 6 : t + 1; if (t >= 0x11 && t <= 0x13) return t - 0x0C; static const int d[7] = {6, 14, 20, 28, 37, 45, 52}; int c = t; for (int i = 0; i < 7; i++) if (t >= d[i]) c = t - d[i]; return c;
}
/* hauteur d'un pixel d'arbre : une boule de feuillage vue en oblique (le pixel de hauteur h est h plus au sud), puis le pied */
static float boule(int k, int x, int y, int a, int v, int *u) {
    int c = colonne(k, x, y), s = c * 8 + a - 28; if (c == 0 || c == 6) { int g = colonne(k, x - 1, y) == 5, d = colonne(k, x + 1, y) == 1; int gauche = g && d ? a < 4 : g ? 1 : d ? 0 : c == 6; s = gauche ? 20 + a : a - 28; } *u = s;
    const float RX = 27, RY = 16, RZ = 23, zc = 22, vc = 28; float w = v - vc, q = 1 - (s + .5f) * (s + .5f) / (RX * RX), A = 1 / (RY * RY) + 1 / (RZ * RZ), B = w / (RY * RY), C = w * w / (RY * RY) - max(q, .03f), D = B * B - A * C;
    float h = zc + (-B + (D > 0 ? sqrtf(D) : 0)) / A; if (v >= 54) h = min(h, (63 - v) * .7f); return max(h, 0.f);
}
static int bleue(int x, int y) {                               /* plus de la moitie des pixels bleus ou turquoise : eau */
    static s8 vu[64][8][512]; int zo = (y >> 6) * 8 + (x >> 6); u16 e = e_(0, x, y); int t = e & 0x3FF; s8 *m = &vu[zo][e >> 12 & 7][t];      /* la meme case sert de pave ou d'eau selon sa palette */ if (*m) return *m > 0; int n = 0;
    for (int b = 0; b < 8; b++) for (int a = 0; a < 8; a++) { int v = pix(0, x * 8 + a, y * 8 + b); if (!v) continue; u16 c = zones[zo].pal[((e >> 12) & 7) * 16 + v]; int R = c & 31, B = c >> 10 & 31; if (B > R + 7 && B > 12) n++; } *m = n > 36 ? 1 : -1; return n > 36;
}
static void classer(void) {
    static const u8 sud[] = {0x40,0x41,0x42,0x43,0x50,0x51,0x52,0x53,0x5B,0x5C,0x5D,0x60,0x61,0x62,0x63,0x6B,0x78,0x7B,0x82,0x92,0xA0,0xA1,0xA2,0xA3,0xB0,0xB1,0xB2,0xB3,0x93,0x7D,0x48,0x47,0x98},
        fl[] = {0x44,0x45,0x46,0x54,0x55,0x56,0x64,0x65,0x66,0x68,0x74,0x75,0x76}, no[] = {0x80,0x81,0x4C,0x6A,0x6D,0x90,0x91},
        eau[] = {0xC1,0xC2,0xC3,0xC4,0xC5,0xCD,0xCE,0xCF,0xD0,0xD1,0xD2,0xD3,0xD4,0xE0,0xF2,0xFE};
    static u8 T[512]; for (int i = 0; i < sizeof sud; i++) T[sud[i]] = SUD; for (int i = 0; i < sizeof fl; i++) T[fl[i]] = FLANC; for (int i = 0; i < sizeof no; i++) T[no[i]] = NORD; for (int i = 0; i < sizeof eau; i++) T[256 + eau[i]] = EAU;
    for (int t = 0; t < 0x3C; t++) rel_genre[t] = 1; rel_genre[0x23] = rel_genre[0xB9] = rel_genre[0x180] = rel_genre[0x190] = 2;
    rel_genre[0x188] = rel_genre[0x189] = rel_genre[0x18A] = rel_genre[0x198] = rel_genre[0x199] = rel_genre[0x19A] = rel_genre[0x1A2] = rel_genre[0x1B2] = 3;
    for (int t = 0xC0; t < 0x100; t++) if (t != 0xFD && t != 0xEF) rel_genre[t] = 4;
    for (int y = 0; y < N; y++) for (int x = 0; x < N; x++) { u16 e = e_(0, x, y); int t = e & 0x3FF, r = e >> 12; type[y][x] = t >= 512 ? SOL : t >= 0x100 && bleue(x, y) ? EAU : T[t] == EAU || (r >= 2 && r <= 4) ? T[t] : SOL; }
}
/* bande de paroi la plus proche de la colonne c, sur une rangee : milieu, largeur et hauteurs de chaque cote */
typedef struct { float m, l, g, d; int eau; } Bande;      /* eau : petite berge, le cote bas donne sur l'eau */
static int bande_paroi(int c, int y, Bande *o) {
    if (y < 0 || y >= N) return 0; int x = -1; for (int k = 0; k <= 2 && x < 0; k++) { if (c - k >= 0 && type[y][c - k] == FLANC) x = c - k; else if (c + k < N && type[y][c + k] == FLANC) x = c + k; } if (x < 0) return 0;
    int a = x, b = x; while (a > 0 && type[y][a - 1] == FLANC) a--; while (b < N - 1 && type[y][b + 1] == FLANC) b++; o->g = z[y][max(a - 1, 0)]; o->d = z[y][min(b + 1, N - 1)]; o->l = (b - a + 1) * 8.f; o->m = a * 8 + o->l / 2;
    o->eau = 0; if (fabsf(o->d - o->g) < 34) for (int k = 1; k <= 3; k++) { int u = o->d > o->g ? a - k : b + k; if (u >= 0 && u < N) for (int j = -1; j <= 1; j++) if (y + j >= 0 && y + j < N && type[y + j][u] == EAU) o->eau = 1; } return 1;
}
static float bord_bas(const Bande *a, int gauche) { return gauche ? a->m - a->l / 2 : a->m + a->l / 2; }
static int suite_paroi(const Bande *a, const Bande *b) { int g = a->d > a->g; return fabsf(b->d - b->g) >= 5 && (a->d - a->g) * (b->d - b->g) > 0 && fabsf(bord_bas(a, g) - bord_bas(b, g)) <= 17; }
/* diagonale vue de derriere : en montant d'une rangee, la bande avance vers le cote haut */
static u8 arriere[N][N];                                      /* cases des diagonales vues de derriere, reperees au premier calcul */
static int vue_arriere(const Bande *c, float dh, float db) { return !c->eau && fabsf(c->d - c->g) >= 22 && (c->d - c->g) * (dh - db) > 0 && fabsf(dh - db) >= 6; }
static float decalage(int y, const Bande *c, float *db) {      /* de combien le bord bas se deplace vers la rangee du dessus, et du dessous */
    int g = c->d > c->g, x = (int)(bord_bas(c, g) + (g ? 4 : -4)) >> 3; float e = bord_bas(c, g); Bande h, b; int hh = bande_paroi(x, y - 1, &h) && suite_paroi(c, &h), bb = bande_paroi(x, y + 1, &b) && suite_paroi(c, &b);
    float u = hh ? bord_bas(&h, g) - e : 0, v = bb ? bord_bas(&b, g) - e : 0; *db = bb ? v : -u; return hh ? u : -v;
}
static void remplir(void) {
    /* les cases de paroi prennent la hauteur du sol le plus proche, pour les calculs voisins */
    static u8 ok[N][N]; for (int y = 0; y < N; y++) for (int x = 0; x < N; x++) ok[y][x] = type[y][x] == SOL || type[y][x] == EAU;
    for (int x = 0; x < N; x++) for (int y = N - 2; y >= 0; y--) if (type[y][x] == NORD && ok[y + 1][x]) { z[y][x] = z[y + 1][x]; ok[y][x] = 1; }      /* le rebord est a la hauteur du plateau */
    for (int it = 0; it < 4; it++) for (int y = 0; y < N; y++) for (int x = 1; x < N - 1; x++) if (type[y][x] == NORD && !ok[y][x]) { int a = type[y][x - 1] == NORD && ok[y][x - 1], b = type[y][x + 1] == NORD && ok[y][x + 1]; if (a || b) { z[y][x] = a && b ? max(z[y][x - 1], z[y][x + 1]) : a ? z[y][x - 1] : z[y][x + 1]; ok[y][x] = 1; } }
    for (int it = 0; it < 12; it++) { static u8 o2[N][N]; memcpy(o2, ok, sizeof ok); for (int y = 1; y < N - 1; y++) for (int x = 1; x < N - 1; x++) if (!o2[y][x]) { float s = 0; int n = 0; if (o2[y + 1][x]) s += z[y + 1][x], n++; if (o2[y - 1][x]) s += z[y - 1][x], n++; if (o2[y][x + 1]) s += z[y][x + 1], n++; if (o2[y][x - 1]) s += z[y][x - 1], n++; if (n) z[y][x] = s / n, ok[y][x] = 1; } }
}
static void resoudre(void) {
    typedef struct { int a, b; float h; } Lien; static Lien L[N * N]; int nl = 0; static int prem[N * N + 1]; static struct { int v; float h, p; } *A; static u8 nb[N * N];
    for (int x = 0; x < N; x++) for (int y = 1; y < N; y++) if (type[y][x] == SUD && type[y - 1][x] != SUD) { int f = y; while (f < N && type[f][x] == SUD) f++; if (f < N && type[y - 1][x] == SOL && type[f][x] == SOL && f - y >= 2) L[nl++] = (Lien){(y - 1) * N + x, f * N + x, (f - y) * 8 - 4.f}; }
    for (int tour = 0; tour < 2; tour++) {
    if (tour) {
        for (int x = 0; x < N; x++) for (int y = 1; y < N; y++) if (type[y][x] == NORD && type[y - 1][x] != NORD) { int f = y; while (f < N && type[f][x] == NORD) f++; if (f < N && type[y - 1][x] == SOL && type[f][x] == SOL && nl < N * N) L[nl++] = (Lien){f * N + x, (y - 1) * N + x, f - y >= 3 ? 11.f : 7.f}; }
        for (int y = 1; y < N - 1; y++) for (int x = 1; x < N - 1; x++) if (type[y][x] == FLANC && type[y][x - 1] != FLANC) { Bande c; float db, dh; bande_paroi(x, y, &c); dh = decalage(y, &c, &db); if (!vue_arriere(&c, dh, db)) continue; int b = x; while (b < N - 1 && type[y][b + 1] == FLANC) b++; for (int k = x; k <= b; k++) arriere[y][k] = 1; if (type[y][x - 1] != SOL || b >= N - 1 || type[y][b + 1] != SOL || nl >= N * N) continue; float h = b - x >= 2 ? 11.f : 7.f; L[nl++] = c.d > c.g ? (Lien){y * N + b + 1, y * N + x - 1, h} : (Lien){y * N + x - 1, y * N + b + 1, h}; }
        free(A);
    }
    memset(nb, 0, sizeof nb); prem[0] = 0;
    for (int i = 0; i < nl; i++) nb[L[i].a]++, nb[L[i].b]++; for (int i = 0; i < N * N; i++) prem[i + 1] = prem[i] + nb[i]; A = calloc(prem[N * N] + 1, sizeof *A); memset(nb, 0, sizeof nb);
    for (int i = 0; i < nl; i++) { int a = L[i].a, b = L[i].b; A[prem[a] + nb[a]].v = b; A[prem[a] + nb[a]++].h = L[i].h; A[prem[b] + nb[b]].v = a; A[prem[b] + nb[b]++].h = -L[i].h; }
    float *Z = &z[0][0]; u8 *ty = &type[0][0];
    for (int it = 0; it < (tour ? 1300 : 900); it++) for (int c = 0; c < 2; c++) for (int y = 0; y < N; y++) for (int x = (y + c) & 1; x < N; x += 2) {
        int i = y * N + x, t = ty[i]; if (t != SOL && t != EAU) continue; float s = 0, w = 1e-5f; static const int dx[4] = {1, -1, 0, 0}, dy[4] = {0, 0, 1, -1};
        for (int q = 0; q < 4; q++) { int u = x + dx[q], v = y + dy[q]; if (u < 0 || v < 0 || u >= N || v >= N) continue; int t2 = type[v][u]; if (t2 == t) { s += z[v][u]; w += 1; } else if (t == EAU && t2 != EAU) { s += (z[v][u] - 14) * .3f; w += .3f; } else if (t2 == EAU && t == SOL) { s += (z[v][u] + 14) * .3f; w += .3f; } }
        for (int k = prem[i]; k < prem[i + 1]; k++) { s += (Z[A[k].v] + A[k].h) * 5; w += 5; }
        Z[i] += 1.85f * (s / w - Z[i]);
    }
    remplir();
    }
    free(A);
}
static float hauteur(int X, int Y) {
    int x = X >> 3, y = Y >> 3, t = type[y][x];
    if (t == SUD) { int a = y, b = y; while (a > 0 && type[a - 1][x] == SUD) a--; while (b < N - 1 && type[b + 1][x] == SUD) b++; float h = z[max(a - 1, 0)][x], g = z[min(b + 1, N - 1)][x]; int d = a * 8 + 4, f = b * 8 + 8; if (h < g) h = g; return Y <= d ? h : g + (h - g) * (f - Y) / (f - d); }
    if (t == FLANC) {
        Bande c; bande_paroi(x, y, &c); float g = c.g, d = c.d, l = c.l;
        { int gg = d > g, k = (Y & 7) < 4 ? -1 : 1, u = (int)(bord_bas(&c, gg) + (gg ? 4 : -4)) >> 3; float q = fabsf((Y & 7) - 3.5f) / 8; Bande n; if (bande_paroi(u, y + k, &n) && (fabsf(d - g) < 5 || suite_paroi(&c, &n)) && fabsf(n.g - g) < 9 && fabsf(n.d - d) < 9) { g += (n.g - g) * q; d += (n.d - d) * q; } }      /* hauteurs progressives d'une rangee a l'autre */
        float dz = fabsf(d - g); if (dz < 4) { float f = (X + .5f - (c.m - l / 2)) / l; return g + (d - g) * f; }
        /* milieu de la paroi interpole d'une rangee a l'autre : une diagonale devient une ligne droite */
        float db, dh = decalage(y, &c, &db), v = ((Y & 7) - 3.5f) / 8, m = c.m + (v < 0 ? -v * dh : v * db);
        /* s : distance depuis le cote bas. Une seule chute, a la meme place sur les bords droits et en biais */
        float bas = min(g, d), haut = max(g, d), s = d > g ? X + .5f - (m - l / 2) : (m + l / 2) - (X + .5f);
        if (arriere[y][x] && dz >= 4) return bas + (haut - bas) * min(1.f, max(0.f, (s - 5.6f) / 1.8f));      /* le rebord dessine reste sur le plateau, la chute est juste derriere */
        float w = c.eau ? 8.f : 3.f, f = min(1.f, max(0.f, (s - (c.eau ? l / 2 : 6.f)) / w + .5f));      /* mur presque droit, aligne sur la chute des rebords */
        return bas + (haut - bas) * f;
    }
    if (t == NORD) { int b = y; while (b < N - 1 && type[b + 1][x] == NORD) b++; return z[min(b + 1, N - 1)][x]; }
    float fx = (X - 3.5f) / 8, fy = (Y - 3.5f) / 8; int x0 = (int)floorf(fx), y0 = (int)floorf(fy); fx -= x0; fy -= y0; float s = 0, c = z[y][x];
    for (int j = 0; j < 2; j++) for (int i = 0; i < 2; i++) { int u = min(max(x0 + i, 0), N - 1), v = min(max(y0 + j, 0), N - 1); float h = type[v][u] == t && fabsf(z[v][u] - c) < 7 ? z[v][u] : c; s += h * (i ? fx : 1 - fx) * (j ? fy : 1 - fy); }
    return s;
}
static DWORD WINAPI colonnes(LPVOID q) {
    int k = (int)(intptr_t)q; for (int Y = k * 512; Y < (k + 1) * 512; Y++) for (int X = 0; X < P; X++) rel_ter[Y * P + X] = (s16)(hauteur(X, Y) * 16); return 0;
}
/* adoucit les parois en biais, dessinees case par case */
static void adoucir(void) {
    s16 *o = malloc(P * P * 2); for (int passe = 0; passe < 0; passe++) { memcpy(o, rel_ter, P * P * 2);
        for (int y = 1; y < N - 1; y++) for (int x = 1; x < N - 1; x++) { if (type[y][x] != FLANC) continue; for (int b = 0; b < 8; b++) for (int a = 0; a < 8; a++) { int X = x * 8 + a, Y = y * 8 + b, s = 0, n = 0; for (int j = -4; j <= 4; j += 2) for (int i = -4; i <= 4; i += 2) { s += o[(Y + j) * P + X + i]; n++; } rel_ter[Y * P + X] = (s16)(s / n); } } }
    for (int passe = 0; passe < 2; passe++) { memcpy(o, rel_ter, P * P * 2);      /* faces sud en biais : raccord progressif entre colonnes */
        for (int y = 1; y < N - 1; y++) for (int x = 1; x < N - 1; x++) { if (type[y][x] != SUD) continue; for (int b = 0; b < 8; b++) for (int a = 0; a < 8; a++) { int i = (y * 8 + b) * P + x * 8 + a, s = 0, n = 0; for (int c = -6; c <= 6; c++) if (abs(o[i + c] - o[i]) < 20 * 16) { s += o[i + c]; n++; } rel_ter[i] = (s16)(s / n); } } }
    free(o);
}
static DWORD WINAPI murs(LPVOID q) {                          /* parois de cote : distance au pied et au sommet, pour y poser la roche */
    int k0 = (int)(intptr_t)q;
    for (int Y = k0 * 512; Y < (k0 + 1) * 512; Y++) for (int X = 0; X < P; X++) {
        int i = Y * P + X, x = X >> 3, y = Y >> 3; rel_mur[2 * i] = rel_mur[2 * i + 1] = 255;
        if (type[y][x] == NORD) { int a = y, b = y; while (a > 0 && type[a - 1][x] == NORD) a--; while (b < N - 1 && type[b + 1][x] == NORD) b++; if (z[min(b + 1, N - 1)][x] - z[max(a - 1, 0)][x] > 5 || type[max(a - 1, 0)][x] == FLANC) rel_mur[2 * i] = 253; continue; }   /* rebord vu de derriere : redevient du sol, le bord est dessine par le rendu */
        if (type[y][x] != FLANC || x < 2 || x > N - 3 || y < 1 || y > N - 2) continue;
        float lo = 1e9f, hi = -1e9f, propre = 0; for (int k = -1; k <= 1; k++) { if (type[y + k][x] != FLANC) continue; int a = x, b = x; while (a > 0 && type[y + k][a - 1] == FLANC) a--; while (b < N - 1 && type[y + k][b + 1] == FLANC) b++; float g = z[y + k][max(a - 1, 0)], d = z[y + k][min(b + 1, N - 1)]; if (!k) propre = fabsf(d - g); lo = min(lo, min(g, d)); hi = max(hi, max(g, d)); }
        { Bande c; bande_paroi(x, y, &c); if (propre >= 5 && c.eau) continue; }
        if (propre < 5) { int eau = 0; for (int j = -2; j <= 2; j++) for (int c = -3; c <= 3; c++) { int u = x + c, v = y + j; if (u >= 0 && v >= 0 && u < N && v < N && type[v][u] == EAU) eau = 1; } Bande c; bande_paroi(x, y, &c); if (min(c.g, c.d) - lo > 8) rel_mur[2 * i] = 253; else if (!eau && hi - lo > 8) rel_mur[2 * i] = 254; continue; }      /* raccord pose sur le plateau : le rebord dessine continue */
        { Bande c; float db, dh; bande_paroi(x, y, &c); dh = decalage(y, &c, &db); if (arriere[y][x] && propre >= 4) {
            /* rebord double : entre les deux rangees de roche, des strates paralleles au bord */
            float v = ((Y & 7) - 3.5f) / 8, m = c.m + (v < 0 ? -v * dh : v * db), s = c.d > c.g ? X + .5f - (m - c.l / 2) : (m + c.l / 2) - (X + .5f); rel_mur[2 * i] = 252; rel_mur[2 * i + 1] = c.l >= 24 && s > 7.4f && s < c.l - 5 ? (u8)(100 + s) : s < 8.6f ? 1 : 0; continue; } }
        int bas = (int)(lo * 16), haut = (int)(hi * 16); if (haut - bas < 5 * 16) continue; int h = rel_ter[i], b = (h - bas) >> 4, s = (haut - h) >> 4, pente = abs(rel_ter[i + 1] - rel_ter[i - 1]) + abs(rel_ter[i + P] - rel_ter[i - P]);
        if (pente < 14) rel_mur[2 * i] = 254; else { rel_mur[2 * i] = (u8)min(max(b, 0), 250); rel_mur[2 * i + 1] = (u8)min(max(s, 0), 250); }
    }
    return 0;
}
static int genre4(int k, int x, int y) { int t = y < 0 || y >= N ? 999 : e_(k, x, y) & 0x3FF; return t < 512 && rel_genre[t] == 4; }
static int maison(int x, int y) { if (genre4(1, x, y)) return 1; if (!genre4(0, x, y)) return 0; for (int k = 1; k <= 4; k++) { if (genre4(1, x, y - k)) return 1; if (!genre4(0, x, y - k)) return 0; } return 0; }
static s16 bati[N * N][2]; static int num[N][N];              /* par batiment : derniere rangee, rangees de mur */
static void batiments(void) {
    int nb = 0; static int pile[N * N]; for (int y = 0; y < N; y++) for (int x = 0; x < N; x++) {
        if (num[y][x] || !maison(x, y)) continue; int n = 0, h[8] = {0}, bas = 0; nb++; pile[n++] = y * N + x; num[y][x] = nb;
        while (n) { int c = pile[--n], u = c % N, v = c / N; if (v > bas) bas = v; if (genre4(1, u, v) && !genre4(1, u, v + 1)) { int m = 0; while (m < 5 && maison(u, v + 1 + m) && !genre4(1, u, v + 1 + m)) m++; h[m]++; }
            static const int dx[4] = {1, -1, 0, 0}, dy[4] = {0, 0, 1, -1}; for (int k = 0; k < 4; k++) { int a = u + dx[k], b = v + dy[k]; if (a >= 0 && b >= 0 && a < N && b < N && !num[b][a] && maison(a, b)) { num[b][a] = nb; pile[n++] = b * N + a; } } }
        int m = 1; for (int k = 2; k < 6; k++) if (h[k] > h[m]) m = k; bati[nb][0] = (s16)bas; bati[nb][1] = (s16)m;
    }
}
static DWORD WINAPI objets(LPVOID q) {
    int k0 = (int)(intptr_t)q;
    for (int Y = k0 * 512; Y < (k0 + 1) * 512; Y++) for (int X = 0; X < P; X++) {
        int i = Y * P + X, x = X >> 3, y = Y >> 3; rel_sol[i] = rel_ter[i]; rel_obj[i] = -32768;
        for (int k = 1; k >= 0; k--) { int t = e_(k, x, y) & 0x3FF; if (t >= 512 || !rel_genre[t] || rel_genre[t] == 4 || !pix(k, X, Y)) continue;
            int g = rel_genre[t], m = g == 1 ? 63 - (rangee(k, x, y) * 8 + (Y & 7)) : 15 - (((t >= 0x190 || t == 0xB9) && t != 0x1A2 ? 8 : 0) + (Y & 7)); int b = min(Y + m, P - 1); if (g == 1) { int u; float h = boule(k, x, y, X & 7, 63 - m, &u); rel_obj[i] = (s16)(rel_ter[b * P + min(max(X - u, 0), P - 1)] + h * 16); } else rel_obj[i] = (s16)(rel_ter[b * P + X] + m * 12.8f); break; }
if (num[y][x]) { int b = bati[num[y][x]][0], m = b * 8 + 7 - Y, hm = bati[num[y][x]][1] * 8 + 5; float h = m <= hm ? (float)m : hm + min((m - hm) * .55f, 15.f); rel_sol[i] = (s16)(rel_ter[min(b * 8 + 8, P - 1) * P + X] + h * 16); }
    }
    return 0;
}
/* cases ou aucune ombre ne peut tomber : rien d'assez haut du cote du soleil. Note 0 dans le second octet de rel_mur (sol ordinaire). Vaut pour soleil = (-.62, .45, 1), portee 51 */
static s16 hmax[N][N], hmin[N][N];
static DWORD WINAPI bornes(LPVOID q) {
    int k0 = (int)(intptr_t)q; for (int y = k0 * 64; y < (k0 + 1) * 64; y++) for (int x = 0; x < N; x++) { int a = -32768, b = 32767; for (int j = 0; j < 8; j++) for (int i = 0; i < 8; i++) { int o = (y * 8 + j) * P + x * 8 + i; a = max(a, max(rel_sol[o], rel_obj[o])); b = min(b, rel_sol[o]); } hmax[y][x] = (s16)a; hmin[y][x] = (s16)b; } return 0;
}
static DWORD WINAPI clairs(LPVOID q) {
    int k0 = (int)(intptr_t)q; for (int y = k0 * 64; y < (k0 + 1) * 64; y++) for (int x = 0; x < N; x++) { int libre = 1;
        for (int j = 0; j <= 5 && libre; j++) for (int i = 0; i <= 5; i++) { int u = x - i, v = y - j; if (u < 0 || v < 0) continue; float s = max(max(0, i * 8 - 8) / .62f, max(0, j * 8 - 8) / .55f); if (s > 52) continue; if ((hmax[v][u] - hmin[y][x]) / 16.f > max(s, 1.5f) + .6f) { libre = 0; break; } }
        if (libre) for (int j = 0; j < 8; j++) for (int i = 0; i < 8; i++) { int o = 2 * ((y * 8 + j) * P + x * 8 + i); if (rel_mur[o] >= 253) rel_mur[o + 1] = 0; } } return 0;
}
static void en_parallele(LPTHREAD_START_ROUTINE f) { HANDLE h[8]; for (int k = 0; k < 8; k++) h[k] = CreateThread(0, 0, f, (LPVOID)(intptr_t)k, 0, 0); WaitForMultipleObjects(8, h, TRUE, INFINITE); for (int k = 0; k < 8; k++) CloseHandle(h[k]); }
DWORD WINAPI relief_construire(LPVOID q) {
    (void)q; rel_sol = malloc(P * P * 2); rel_obj = malloc(P * P * 2); rel_ter = malloc(P * P * 2); rel_mur = malloc(P * P * 2); classer(); resoudre(); en_parallele(colonnes); adoucir(); en_parallele(murs); batiments(); en_parallele(objets); en_parallele(bornes); en_parallele(clairs); InterlockedExchange(&relief_pret, 1); return 0;
}
void relief_image(const char *nom, int x0, int y0, int l, int h) {      /* controle : hauteurs en gris */
    float a = 1e9f, b = -1e9f; for (int y = y0; y < y0 + h; y++) for (int x = x0; x < x0 + l; x++) { int i = y * P + x; float v = max(rel_sol[i], rel_obj[i]) / 16.f; if (v < a) a = v; if (v > b) b = v; }
    FILE *f = fopen(nom, "wb"); u8 e[54] = "BM"; *(u32 *)(e + 10) = 54; *(u32 *)(e + 14) = 40; *(s32 *)(e + 18) = l; *(s32 *)(e + 22) = -h; *(u16 *)(e + 26) = 1; *(u16 *)(e + 28) = 32; fwrite(e, 1, 54, f);
    for (int y = y0; y < y0 + h; y++) for (int x = x0; x < x0 + l; x++) { int i = y * P + x; u32 g = (u32)((max(rel_sol[i], rel_obj[i]) / 16.f - a) / (b - a) * 255); u32 c = g * 0x10101; if (rel_obj[i] != -32768) c = g << 8; fwrite(&c, 4, 1, f); } fclose(f); printf("relief de %.0f a %.0f\n", a, b);
}

void relief_cases(int x0, int y0, int nx, int ny) { for (int y = y0; y < y0 + ny; y++) { for (int x = x0; x < x0 + nx; x++) printf("%03X%c%c%-4d", e_(0, x, y) & 0x3FF, e_(0, x, y) & 0x400 ? '<' : ' ', ".SFNE"[type[y][x]], (int)z[y][x]); printf("  |"); for (int x = x0; x < x0 + nx; x++) printf("%4d", rel_mur[2 * ((y * 8 + 4) * P + x * 8 + 4)]); printf("\n"); } }

void relief_pixels(int X0, int Y0, int nx, int ny) { for (int Y = Y0; Y < Y0 + ny; Y++) { for (int X = X0; X < X0 + nx; X++) { int m = rel_mur[2 * (Y * P + X)]; putchar(m == 255 ? '.' : m == 254 ? '_' : m == 253 ? '=' : '0' + min(9, rel_mur[2 * (Y * P + X) + 1] / 5)); if ((X & 7) == 7) putchar(' '); } printf("   "); for (int X = X0; X < X0 + nx; X++) { putchar("0123456789ABCDEF"[pix(0, X, Y)]); if ((X & 7) == 7) putchar(' '); } printf("  %d\n", rel_ter[Y * P + X0 + nx / 2] / 16); if ((Y & 7) == 7) putchar(10); } }

void relief_z(int X0, int Y0, int nx, int ny) { for (int Y = Y0; Y < Y0 + ny; Y++) { for (int X = X0; X < X0 + nx; X++) printf("%4d%s", rel_sol[Y * P + X] / 16, (X & 7) == 7 ? "|" : ""); printf("\n"); if ((Y & 7) == 7) printf("--\n"); } }

void relief_cartes(const char *nom) {      /* controle : cases des deux couches, puis couleurs 15 bits du monde a plat */
    FILE *f = fopen(nom, "wb"); for (int k = 0; k < 2; k++) for (int y = 0; y < N; y++) for (int x = 0; x < N; x++) { u16 e = e_(k, x, y); fwrite(&e, 2, 1, f); }
    static u16 l[P]; for (int Y = 0; Y < P; Y++) { for (int X = 0; X < P; X++) { int k = 1, v = pix(1, X, Y); if (!v) k = 0, v = pix(0, X, Y); u16 e = e_(k, X >> 3, Y >> 3); l[X] = v ? zones[(Y >> 9) * 8 + (X >> 9)].pal[(e >> 12 & 7) * 16 + v] : 0x7FFF; } fwrite(l, 2, P, f); } fclose(f);
}
