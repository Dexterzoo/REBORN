/* By DexterZoo */
/* Fenetre Windows, commandes, son, sauvegarde, et mode d'essai sans fenetre. */
#include "moteur.h"
#define COBJMACROS
#include <windows.h>
#include <dwmapi.h>
#pragma comment(lib, "dwmapi.lib")
#include <d3d11.h>
#include <dxgi1_5.h>
#include <mmsystem.h>
#include <stdio.h>
#include <setjmp.h>
extern int en_relief; int init_3d(ID3D11Device *, ID3D11DeviceContext *), relief_possible(const Image *), dessiner_3d(ID3D11Texture2D *, const Image *, const Image *, float, int, int);
int ecran_relief(ID3D11Texture2D *, const Image *, const Image *, float, int, int), ecran_plat(ID3D11Texture2D *, const u32 *, int, int, int, int);
extern int vue_haute, lissage;
static void dezoomer(int d, int tour) { static const int v[3] = {240, 320, 480}; int k = vue_haute == 240 ? 0 : vue_haute == 320 ? 1 : 2; k += d; vue_haute = v[tour ? (k + 3) % 3 : k < 0 ? 0 : k > 2 ? 2 : k]; }      /* decor x1,5 au demarrage, x2, x3 */
/* reglages gardes d'une partie a l'autre, a cote du jeu */
static char nom_reglages[MAX_PATH];
static void garder_reglages(void) { FILE *f = *nom_reglages ? fopen(nom_reglages, "w") : 0; if (f) { fprintf(f, "lissage %d\n", lissage); fclose(f); } }
static void lire_reglages(const char *rom_nom) { snprintf(nom_reglages, sizeof nom_reglages, "%s.cfg", rom_nom); FILE *f = fopen(nom_reglages, "r"); if (!f) return; char n[20]; int l; while (fscanf(f, "%19s %d", n, &l) == 2) if (!strcmp(n, "lissage") && (l == 1 || l == 4 || l == 8)) lissage = l; fclose(f); }
static int essai_large = 284, essai_ech = 1; static volatile LONG64 heure_image; static volatile LONG ips; static int libre, demo; static LONG reserve[8], nb_jetes, joue, attendu, nb_trous, nb_affiche, nb_recul, nb_saut;
void init_appels(void); u8 *zone_sauvegarde(void); extern int sauvegarde_modifiee, ligne; extern u16 touches; void f_08000000(void);
static jmp_buf depart; static HWND fen; static int fini, essai, plein, vite; static char nom_sauvegarde[MAX_PATH]; static FILE *script; static int attente; static u16 ts = 0x3FF;
static HWAVEOUT hw;

static void sauver(void) { FILE *f = fopen(nom_sauvegarde, "wb"); if (f) { fwrite(zone_sauvegarde(), 1, 0x2000, f); fclose(f); } }
static void photo(const char *n, float t) {                /* capture a l'echelle choisie, avec notre rendu */
    const Image *a, *b; images_courantes(&a, &b); int L = essai_large * essai_ech, H = 160 * essai_ech; u32 *p = malloc(L * H * 4); rendre(a, b, t, p, L, L, H);
    FILE *f = fopen(n, "wb"); if (!f) return; u8 e[54] = "BM"; *(u32 *)(e + 2) = 54 + L * H * 4; *(u32 *)(e + 10) = 54; *(u32 *)(e + 14) = 40; *(s32 *)(e + 18) = L; *(s32 *)(e + 22) = -H; *(u16 *)(e + 26) = 1; *(u16 *)(e + 28) = 32;
    fwrite(e, 1, 54, f); fwrite(p, 4, L * H, f); fclose(f); free(p);
}
void arret(const char *m) {
    if (!strcmp(m, "redemarrage")) longjmp(depart, 1);
    fprintf(stderr, "ARRET image %u ligne %d : %s\n", no_image, ligne, m); fflush(stderr); FILE *f = fopen("journal.txt", "a"); if (f) { fprintf(f, "image %u : %s\n", no_image, m); fclose(f); }
    if (essai) { photo("arret.bmp", 1); exit(2); } MessageBoxA(fen, m, "Le jeu s'est arrete", MB_ICONERROR); if (sauvegarde_modifiee) sauver(); exit(2);
}
static ID3D11Device *dev; static ID3D11DeviceContext *ctx;
static volatile int en_photo; static u32 *pixels;
/* vue a plat : calcul a un nombre entier de points par pixel du jeu, puis reduction adoucie, pour que tous les pixels aient la meme taille */
static int montrer_plat(ID3D11Texture2D *x, const Image *a, const Image *b, float t, int L, int H) {
    extern int vue_de(const Image *); int hv = vue_de(b), hu = min(H, L * 160 / 240), l = L, h = H; if (x && lissage > 1 && hu % hv) { int k = hu / hv + 1, hh = hv * k; if ((s64)L * hh / hu <= 4090) { l = (int)((s64)L * hh / hu); h = (int)((s64)H * hh / hu); hu = min(hh, h); } }
    static size_t place; if ((size_t)l * h > place) { free(pixels); place = (size_t)l * h; pixels = malloc(place * 4); }
    int y0 = (h - hu) / 2; memset(pixels, 0, (size_t)l * y0 * 4); memset(pixels + (size_t)l * (y0 + hu), 0, (size_t)l * (h - y0 - hu) * 4); rendre(a, b, t, pixels + (size_t)l * y0, l, l, hu);
    return x && ecran_plat(x, pixels, l, h, L, H);
}
static int plat3; static const Image *lieu3; static void photo3_(const char *n, float t, int L, int H);
static void photo3(const char *n, float t, int L, int H) { en_photo = 1; photo3_(n, t, L, H); en_photo = 0; }
static void photo3_(const char *n, float t, int L, int H) {     /* essais : vue en relief sans fenetre */
    if (!dev) { D3D11CreateDevice(0, D3D_DRIVER_TYPE_HARDWARE, 0, 0, 0, 0, D3D11_SDK_VERSION, &dev, 0, &ctx); if (!init_3d(dev, ctx)) return; if (!relief_pret) relief_construire(0); }
    const Image *a, *b; images_courantes(&a, &b); if (lieu3) a = b = lieu3; if (!plat3 && !relief_possible(b)) { printf("%s : vue plate\n", n); return; } ID3D11Texture2D *d, *l; D3D11_TEXTURE2D_DESC e = {L, H, 1, 1, DXGI_FORMAT_B8G8R8A8_UNORM, {1, 0}, D3D11_USAGE_DEFAULT, D3D11_BIND_RENDER_TARGET}; ID3D11Device_CreateTexture2D(dev, &e, 0, &d); e.Usage = D3D11_USAGE_STAGING; e.BindFlags = 0; e.CPUAccessFlags = D3D11_CPU_ACCESS_READ; ID3D11Device_CreateTexture2D(dev, &e, 0, &l);
    LARGE_INTEGER f, q, w; QueryPerformanceFrequency(&f); D3D11_MAPPED_SUBRESOURCE m; if (plat3) montrer_plat(d, a, b, t, L, H); else dessiner_3d(d, a, b, t, L, H); ID3D11DeviceContext_CopyResource(ctx, (ID3D11Resource *)l, (ID3D11Resource *)d); ID3D11DeviceContext_Map(ctx, (ID3D11Resource *)l, 0, D3D11_MAP_READ, 0, &m); ID3D11DeviceContext_Unmap(ctx, (ID3D11Resource *)l, 0);
    QueryPerformanceCounter(&q); for (int i = 0; i < 50; i++) if (plat3) montrer_plat(d, a, b, t, L, H); else dessiner_3d(d, a, b, t, L, H); ID3D11DeviceContext_CopyResource(ctx, (ID3D11Resource *)l, (ID3D11Resource *)d); if (FAILED(ID3D11DeviceContext_Map(ctx, (ID3D11Resource *)l, 0, D3D11_MAP_READ, 0, &m))) return; QueryPerformanceCounter(&w); printf("%s : %.2f ms par image en %dx%d\n", n, (w.QuadPart - q.QuadPart) * 20.0 / f.QuadPart, L, H);
    FILE *o = fopen(n, "wb"); u8 h[54] = "BM"; *(u32 *)(h + 10) = 54; *(u32 *)(h + 14) = 40; *(s32 *)(h + 18) = L; *(s32 *)(h + 22) = -H; *(u16 *)(h + 26) = 1; *(u16 *)(h + 28) = 32; fwrite(h, 1, 54, o); for (int y = 0; y < H; y++) fwrite((u8 *)m.pData + y * m.RowPitch, 4, L, o); fclose(o); ID3D11DeviceContext_Unmap(ctx, (ID3D11Resource *)l, 0); ID3D11Texture2D_Release(l); ID3D11Texture2D_Release(d);
}
/* script d'essai : "touches <liste> <images>", "photo <fichier>", "mem <adresse> <taille> <fichier>", "ecrire <adresse> <octet>" */
extern int vue_haute, avec_ombres, lissage; static u32 fo_a, fo_v, fo_n; static int sans_saut; static FILE *fson; static int histo[64], reste_hasard; static u32 graine;
static void suite_script(void) {
    if (fo_a) { int m = r8(0x3002BDC); if (m == 15 || m == 6) { if (fo_n == 2) w16(fo_a, fo_v); else w8(fo_a, fo_v); } }
    const Image *ia, *ib; images_courantes(&ia, &ib); if (ib->genre == 1) for (int k = 0; k < 128; k++) { const u16 *o = (const u16 *)(ib->oam + k * 8); if ((o[0] & 0x300) == 0x200) continue; histo[(o[0] & 255) >> 3]++; }
    if (reste_hasard > 0 && attente <= 0) {              /* joueur au hasard : directions tenues, epee, actions, menus de temps en temps */
        static const u8 dir[8] = {0x10, 0x20, 0x40, 0x80, 0x50, 0x60, 0x90, 0xA0}; graine = graine * 1103515245 + 12345; u32 x = graine >> 8; ts = 0x3FF & ~dir[x & 7]; int a = x >> 3 & 31;
        if (a < 9) ts &= ~2; else if (a < 15) ts &= ~1; else if (a == 15) ts = 0x3FF & ~4; else if (a == 16) ts = 0x3FF & ~8; else if (a == 17) ts &= ~0x100; else if (a == 18) ts &= ~0x200;
        attente = 3 + (x >> 8 & 31) + ((x >> 13 & 3) == 0 ? 40 : 0); reste_hasard -= attente + 1; return; }
    char l[300]; if (attente > 0) { attente--; return; }
    while (fgets(l, sizeof l, script)) {
        char a[200], b[200] = "", c[200] = ""; int n = 0; if (sscanf(l, "%199s", a) != 1 || a[0] == '#') continue;
        if (!strcmp(a, "touches")) { static const char *N[10] = {"A", "B", "SELECT", "START", "DROITE", "GAUCHE", "HAUT", "BAS", "R", "L"}; sscanf(l, "%*s %199s %d", b, &n); ts = 0x3FF; for (char *p = strtok(b, "+"); p; p = strtok(NULL, "+")) for (int i = 0; i < 10; i++) if (!strcmp(p, N[i])) ts &= ~(1 << i); attente = n - 1; return; }
        if (!strcmp(a, "photo")) { float q = 1; sscanf(l, "%*s %199s %f", b, &q); photo(b, q); }
        if (!strcmp(a, "taille")) sscanf(l, "%*s %d %d", &essai_large, &essai_ech);
        if (!strcmp(a, "chrono")) { const Image *x, *y; images_courantes(&x, &y); int L, H; sscanf(l, "%*s %d %d", &L, &H); u32 *p = malloc(L * H * 4); LARGE_INTEGER f, d, e; QueryPerformanceFrequency(&f); QueryPerformanceCounter(&d); for (int i = 0; i < 100; i++) rendre(x, y, i / 100.f, p, L, L, H); QueryPerformanceCounter(&e); printf("%dx%d : %.2f ms par image\n", L, H, (e.QuadPart - d.QuadPart) * 10.0 / f.QuadPart); free(p); }
        if (!strcmp(a, "mem")) { u32 ad, t; sscanf(l, "%*s %x %x %199s", &ad, &t, c); FILE *f = fopen(c, "wb"); for (u32 i = 0; i < t; i++) fputc(r8(ad + i), f); fclose(f); }
        if (!strcmp(a, "ecrire")) { u32 ad, v; sscanf(l, "%*s %x %x", &ad, &v); w8(ad, v); }
        if (!strcmp(a, "hasard")) { sscanf(l, "%*s %u %d", &graine, &reste_hasard); return; }
        if (!strcmp(a, "force")) sscanf(l, "%*s %x %x %x", &fo_a, &fo_v, &fo_n);
        if (!strcmp(a, "sanssaut")) sans_saut = 1;
        if (!strcmp(a, "etat")) printf("ETAT module %d.%d Link %d %d camera %d %d\n", r8(0x3002BDC), r8(0x3002BDD), r16(0x30038F4), r16(0x30038F0), r16(0x3002B80), r16(0x3002B86));
        if (!strcmp(a, "oam")) { const Image *ia, *ib; images_courantes(&ia, &ib); for (int k = 0; k < 128; k++) { const u16 *o = (const u16 *)(ib->oam + k * 8); if (o[0] == 0xA0 && !o[1] && !o[2]) continue; printf("oam %d x %d y %d taille %d%d tuile %X pal %d brut %04X %04X %04X place %d %d\n", k, o[1] & 511, o[0] & 255, o[0] >> 14, o[1] >> 14, o[2] & 0x3FF, o[2] >> 12, o[0], o[1], o[2], ib->place[k][0], ib->place[k][1]); extern long places_larges; printf("larges %ld\n", places_larges); } }
        if (!strcmp(a, "photop")) { int L = 1920, H = 1080; sscanf(l, "%*s %199s %d %d", b, &L, &H); plat3 = 1; photo3(b, 1, L, H); plat3 = 0; }
        if (!strcmp(a, "lissage")) sscanf(l, "%*s %d", &lissage);
        if (!strcmp(a, "vue")) sscanf(l, "%*s %d", &vue_haute);
        if (!strcmp(a, "copiesauv")) { sscanf(l, "%*s %199s", b); FILE *f = fopen(b, "wb"); fwrite(zone_sauvegarde(), 1, 0x2000, f); fclose(f); }
        if (!strcmp(a, "vitesse")) { extern int instr_ligne; sscanf(l, "%*s %d", &instr_ligne); }
        if (!strcmp(a, "son")) { sscanf(l, "%*s %199s", b); fson = fopen(b, "wb"); }
        if (!strcmp(a, "tracedma")) { extern int trace_dma; sscanf(l, "%*s %d", &trace_dma); }
        if (!strcmp(a, "relief")) { int x, y, L, H; sscanf(l, "%*s %d %d %d %d %199s", &x, &y, &L, &H, b); LARGE_INTEGER f, d, e; QueryPerformanceFrequency(&f); QueryPerformanceCounter(&d); if (!relief_pret) relief_construire(0); QueryPerformanceCounter(&e); printf("calcul du relief : %.1f s\n", (double)(e.QuadPart - d.QuadPart) / f.QuadPart); relief_image(b, x, y, L, H); }
        if (!strcmp(a, "photo3")) { int L = 1280, H = 720; float q = 1; sscanf(l, "%*s %199s %d %d %f", b, &L, &H, &q); photo3(b, q, L, H); }
        if (!strcmp(a, "cartes")) { extern void relief_cartes(const char *); sscanf(l, "%*s %199s", b); relief_cartes(b); }
        if (!strcmp(a, "rose")) { extern int fond_rose; fond_rose = 1; }
        if (!strcmp(a, "lieug")) { int x, y; sscanf(l, "%*s %199s %d %d", b, &x, &y); lieu3 = image_du_lieu(x, y); photo3(b, 1, 1720, 720); lieu3 = 0; }
        if (!strcmp(a, "lieu")) { int x, y; sscanf(l, "%*s %199s %d %d", b, &x, &y); lieu3 = image_du_lieu(x, y); photo3(b, 1, 960, 540); lieu3 = 0; }
        if (!strcmp(a, "cases")) { extern void relief_cases(int, int, int, int); int x, y, n, m; sscanf(l, "%*s %d %d %d %d", &x, &y, &n, &m); relief_cases(x, y, n, m); }
        if (!strcmp(a, "pixels")) { extern void relief_pixels(int, int, int, int); int x, y, n, m; sscanf(l, "%*s %d %d %d %d", &x, &y, &n, &m); relief_pixels(x, y, n, m); }
        if (!strcmp(a, "hauteurs")) { extern void relief_z(int, int, int, int); int x, y, n, m; sscanf(l, "%*s %d %d %d %d", &x, &y, &n, &m); relief_z(x, y, n, m); }
        if (!strcmp(a, "salle")) printf("SALLE %x module %d\n", r16(0x3002C0A), r8(0x3002BDC));
        if (!strcmp(a, "histo")) { for (int k = 0; k < 64; k++) printf("%d:%d ", k * 8, histo[k]); printf("\n"); }
        if (!strcmp(a, "reg")) printf("DISPCNT %04X BG %04X %04X %04X %04X BLD %04X %04X %04X WIN %04X %04X\n", ior[0], ior[4], ior[5], ior[6], ior[7], ior[0x28], ior[0x29], ior[0x2A], ior[0x24], ior[0x25]);
    }
    if (demo) { FILE *f = fopen("essais/demo.txt", "w"); fprintf(f, "images affichees %ld, reculs de camera %ld, sauts de plus de 2 pixels %ld, trous dans le son %ld\n", nb_affiche, nb_recul, nb_saut, nb_trous); fprintf(f, "   carte son %s, reserve (images d'avance 0..7) : ", hw ? "ouverte" : "ABSENTE"); for (int i = 0; i < 8; i++) fprintf(f, "%ld ", reserve[i]); fprintf(f, ", morceaux jetes %ld\n", nb_jetes); fclose(f); ExitProcess(0); }
    printf("fin du script, image %u\n", no_image); exit(0);
}
/* ------------------------------------------------------------------ affichage : Direct3D 11, GDI en secours */
static IDXGISwapChain1 *chaine; static int pL, pH;
static void init_d3d(void) {
    IDXGIFactory2 *fa = 0; if (FAILED(D3D11CreateDevice(0, D3D_DRIVER_TYPE_HARDWARE, 0, 0, 0, 0, D3D11_SDK_VERSION, &dev, 0, &ctx))) { dev = 0; return; }
    init_3d(dev, ctx); CreateThread(0, 0, relief_construire, 0, 0, 0);
    if (FAILED(CreateDXGIFactory1(&IID_IDXGIFactory2, &fa))) { dev = 0; return; }
    DXGI_SWAP_CHAIN_DESC1 d = {0}; d.Format = DXGI_FORMAT_B8G8R8A8_UNORM; d.SampleDesc.Count = 1; d.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT; d.BufferCount = 3; d.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
    /* pas de chaine d'images : Windows pourrait la passer en affichage direct (meme l'ancien modele, reglage SwapEffectUpgradeEnable), et l'image s'y brouille.
       On dessine dans une texture, copiee dans la fenetre par BitBlt : toujours composee. ZELDA_DIRECT=1 garde l'ancien chemin pour comparer. */
    if (!getenv("ZELDA_DIRECT")) { IDXGIFactory2_Release(fa); return; }
    if (FAILED(IDXGIFactory2_CreateSwapChainForHwnd(fa, (IUnknown *)dev, fen, &d, 0, 0, &chaine))) { chaine = 0; dev = 0; return; } IDXGIFactory2_MakeWindowAssociation(fa, fen, DXGI_MWA_NO_ALT_ENTER);
}
static ID3D11Texture2D *toile; static int tL, tH;
static ID3D11Texture2D *prendre_toile(int L, int H) {
    if (!dev) return 0; if (toile && (tL != L || tH != H)) { ID3D11Texture2D_Release(toile); toile = 0; }
    if (!toile) { D3D11_TEXTURE2D_DESC d = {L, H, 1, 1, DXGI_FORMAT_B8G8R8A8_UNORM, {1, 0}, D3D11_USAGE_DEFAULT, D3D11_BIND_RENDER_TARGET, 0, D3D11_RESOURCE_MISC_GDI_COMPATIBLE}; if (FAILED(ID3D11Device_CreateTexture2D(dev, &d, 0, &toile))) { toile = 0; return 0; } tL = L; tH = H; }
    ID3D11Texture2D_AddRef(toile); return toile;
}
static int copier_toile(ID3D11Texture2D *x, int L, int H) {
    IDXGISurface1 *s = 0; HDC src; int ok = 0; if (FAILED(ID3D11Texture2D_QueryInterface(x, &IID_IDXGISurface1, (void **)&s))) return 0;
    if (SUCCEEDED(IDXGISurface1_GetDC(s, FALSE, &src))) { HDC d = GetDC(fen); ok = BitBlt(d, 0, 0, L, H, src, 0, 0, SRCCOPY); ReleaseDC(fen, d); IDXGISurface1_ReleaseDC(s, 0); } IDXGISurface1_Release(s); return ok;
}
static void afficher(void) {
    RECT q; GetClientRect(fen, &q); int L = q.right, H = q.bottom; if (L < 16 || H < 16 || L > 4096 || !heure_image) { Sleep(10); return; }
    if (L != pL || H != pH) { pL = L; pH = H; if (chaine) IDXGISwapChain1_ResizeBuffers(chaine, 0, L, H, DXGI_FORMAT_UNKNOWN, 0); }
    const Image *a, *b; LARGE_INTEGER f, n; QueryPerformanceFrequency(&f); images_courantes(&a, &b); QueryPerformanceCounter(&n); double t = (n.QuadPart - b->heure) * 59.7275 / f.QuadPart; if (t < 0) t = 0; if (t > 1) t = 1;
    ID3D11Texture2D *x = 0; if (chaine) IDXGISwapChain1_GetBuffer(chaine, 0, &IID_ID3D11Texture2D, (void **)&x); else x = prendre_toile(L, H);
    if (!(x && relief_possible(b) && ecran_relief(x, a, b, (float)t, L, H))) {
        if (montrer_plat(x, a, b, (float)t, L, H)) ; else { HDC d = GetDC(fen); BITMAPINFO m = {{sizeof(BITMAPINFOHEADER), L, -H, 1, 32}}; SetDIBitsToDevice(d, 0, 0, L, H, 0, 0, 0, H, pixels, &m, DIB_RGB_COLORS); ReleaseDC(fen, d); }
    }
    if (getenv("ZELDA_COULEUR") && x) { static int n; ID3D11RenderTargetView *v = 0; float c[2][4] = {{1, 0, 0, 1}, {0, 0, 1, 1}}; if (SUCCEEDED(ID3D11Device_CreateRenderTargetView(dev, (ID3D11Resource *)x, 0, &v))) { ID3D11DeviceContext_ClearRenderTargetView(ctx, v, c[n++ & 1]); ID3D11RenderTargetView_Release(v); } }
    if (x && !chaine && !copier_toile(x, L, H)) { static int dit; if (!dit++) OutputDebugStringA("copie vers la fenetre refusee"); }
    if (x) ID3D11Texture2D_Release(x); if (chaine) IDXGISwapChain1_Present(chaine, 0, 0); else DwmFlush();
    ips++;
    if (demo && b->genre == 1) { extern s64 vue_x(void); static s64 av; s64 v = vue_x(); if (av && llabs(v - av) < 40 << 16) { nb_affiche++; if (v > av + 6000) nb_recul++; if (llabs(v - av) > 2 << 16) nb_saut++; } av = v; }
}
static LRESULT CALLBACK message(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_CLOSE: fini = 1; return 0;
    case WM_PAINT: ValidateRect(h, 0); return 0;
    case WM_ERASEBKGND: return 1;
    case WM_MOUSEWHEEL: dezoomer((short)HIWORD(w) > 0 ? -1 : 1, 0); return 0;      /* molette : approcher, reculer */
    case WM_SYSKEYDOWN: if (w != VK_RETURN) break; /* Alt+Entree : plein ecran */
    case WM_KEYDOWN: if (w == VK_F11 || m == WM_SYSKEYDOWN) { static WINDOWPLACEMENT pl = {sizeof pl}; plein = !plein; if (plein) { MONITORINFO i = {sizeof i}; GetWindowPlacement(h, &pl); GetMonitorInfoA(MonitorFromWindow(h, MONITOR_DEFAULTTONEAREST), &i); SetWindowLongPtrA(h, GWL_STYLE, WS_POPUP | WS_VISIBLE); SetWindowPos(h, HWND_TOP, i.rcMonitor.left, i.rcMonitor.top, i.rcMonitor.right - i.rcMonitor.left, i.rcMonitor.bottom - i.rcMonitor.top, SWP_FRAMECHANGED); } else { SetWindowLongPtrA(h, GWL_STYLE, WS_OVERLAPPEDWINDOW | WS_VISIBLE); SetWindowPlacement(h, &pl); SetWindowPos(h, 0, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED); } return 0; }
        if (w == VK_F12) { char n[60]; sprintf(n, "capture_%u.bmp", no_image); essai_ech = 4; photo(n, 1); return 0; }
        if (w == VK_F7) { en_relief = !en_relief; return 0; }
        if (w == VK_F6) { lissage = lissage == 8 ? 1 : lissage == 4 ? 8 : 4; garder_reglages(); return 0; }
        if (w == VK_F8) { avec_ombres = !avec_ombres; return 0; }
        if (w == VK_F9) { dezoomer(1, 1); return 0; }
        break;
    }
    return DefWindowProcA(h, m, w, l);
}
typedef struct { DWORD p; struct { WORD b; BYTE lt, rt; SHORT lx, ly, rx, ry; } g; } Manette; typedef DWORD(WINAPI *LireManette)(DWORD, Manette *);
static void commandes(void) {
    static LireManette xi; static int cherche; if (!cherche) { cherche = 1; HMODULE m = LoadLibraryA("xinput1_4.dll"); if (m) xi = (LireManette)GetProcAddress(m, "XInputGetState"); }
    static const int K[10] = {'X', 'C', VK_BACK, VK_RETURN, VK_RIGHT, VK_LEFT, VK_UP, VK_DOWN, 'S', 'Q'}; u16 t = 0x3FF; vite = demo == 1 && no_image < 12600;
    if (GetForegroundWindow() == fen) { if (!(GetAsyncKeyState(VK_MENU) & 0x8000)) for (int i = 0; i < 10; i++) if (GetAsyncKeyState(K[i]) & 0x8000) t &= ~(1 << i); vite |= GetAsyncKeyState(VK_TAB) >> 15 & 1;
        Manette m; if (xi && !xi(0, &m)) { static const WORD G[10] = {0x1000, 0x4000, 0x20, 0x10, 8, 4, 1, 2, 0x200, 0x100}; for (int i = 0; i < 10; i++) if (m.g.b & G[i]) t &= ~(1 << i); if (m.g.b & 0x2000) t &= ~2; if (m.g.lx > 12000) t &= ~16; if (m.g.lx < -12000) t &= ~32; if (m.g.ly > 12000) t &= ~64; if (m.g.ly < -12000) t &= ~128; } }
    touches = t;
}
/* une image de son par tampon ; reserve d'environ 4 images, tenue en etirant le son de moins de 0,5 % */
#define NB_TAMPONS 16
static WAVEHDR wh[NB_TAMPONS]; static s16 wb[NB_TAMPONS][1400 * 2];
static void envoyer_son(const s16 *s, int n) {
    for (int i = 0; i < NB_TAMPONS; i++) if (!wh[i].dwFlags || wh[i].dwFlags & WHDR_DONE) { if (wh[i].dwFlags) waveOutUnprepareHeader(hw, &wh[i], sizeof wh[i]); if (s) memcpy(wb[i], s, n * 4); else memset(wb[i], 0, n * 4); wh[i] = (WAVEHDR){(LPSTR)wb[i], n * 4}; waveOutPrepareHeader(hw, &wh[i], sizeof wh[i]); waveOutWrite(hw, &wh[i], sizeof wh[i]); return; }
}
static void jouer_son(void) {
    static s16 e[4097][2]; static s16 o[1400][2]; static double pos; if (!hw) return; int n = son_lire(&e[1][0], 4096); if (!n) return;
    int att = 0; for (int i = 0; i < NB_TAMPONS; i++) if (wh[i].dwFlags && !(wh[i].dwFlags & WHDR_DONE)) att += wh[i].dwBufferLength / 4;
    if (!vite) reserve[min(att / 549, 7)]++;
    if (!att) { static int parti; if (parti && !vite) nb_trous++; parti = 1; for (int i = 0; i < 4; i++) envoyer_son(0, 549); att = 4 * 549; }
    if (att > (vite ? 5 : 9) * 549) { if (!vite) nb_jetes++; e[0][0] = e[n][0]; e[0][1] = e[n][1]; pos = 0; return; }
    double pas = 1 + (att - 4 * 549) / 549. * .001; if (pas < .995) pas = .995; if (pas > 1.005) pas = 1.005; int k = 0;
    for (; pos < n && k < 1400; pos += pas, k++) { int q = (int)pos; double f = pos - q; for (int c = 0; c < 2; c++) o[k][c] = (s16)(e[q][c] + (e[q + 1][c] - e[q][c]) * f); }
    pos -= n; if (pos < 0) pos = 0; e[0][0] = e[n][0]; e[0][1] = e[n][1]; envoyer_son(&o[0][0], k);
}
void image_finie(void) {                                    /* fil du jeu, a la fin de chaque image */
    static int sautees; if (essai && sautees == 239) { printf("passage de zone trop long : image %u sous-etape %d camera %d %d Link %d %d limites %d %d %d %d zone %02X\n", no_image, r8(0x3002BDD), r16(0x3002B80), r16(0x3002B86), r16(0x30038F4), r16(0x30038F0), r16(0x3002DA4), r16(0x3002DA6), r16(0x3002DA8), r16(0x3002DAA), r8(0x30030A2)); fflush(stdout); }
    if (transition_a_sauter() && !sans_saut && sautees < 240) { sautees++; saute = 1; touches = essai ? ts : touches; return; } if (sautees) { sautees = 0; saute = 0; }
    image_capturee();
    if (sauvegarde_modifiee && !--sauvegarde_modifiee && !essai) sauver();
    if (essai) { suite_script(); touches = ts; s16 b[2048]; int n = son_lire(b, 1024); if (fson) fwrite(b, 4, n, fson); return; }
    commandes(); if (demo) { suite_script(); touches = ts; } jouer_son();
    static LARGE_INTEGER f, p; LARGE_INTEGER n; if (!f.QuadPart) { QueryPerformanceFrequency(&f); QueryPerformanceCounter(&p); }
    QueryPerformanceCounter(&n); heure_image = n.QuadPart; p.QuadPart += (s64)(f.QuadPart / 59.7275); if (vite || n.QuadPart - p.QuadPart > f.QuadPart / 5) p = n;
    while (n.QuadPart < p.QuadPart) { s64 ms = (p.QuadPart - n.QuadPart) * 1000 / f.QuadPart; if (ms > 1) Sleep((DWORD)ms - 1); QueryPerformanceCounter(&n); }
}
static int lancer(void) {
    if (setjmp(depart)) { memset(iwram, 0, sizeof iwram); memset(ior, 0, sizeof(u16) * 0x200); }
    ior[0x80 / 2] = 0; ior[0x44] = 0x200; ior[0x10] = ior[0x13] = ior[0x18] = ior[0x1B] = 0x100; memset(R, 0, sizeof R); suite = 0; R[13] = 0x03007F00; R[14] = 0xFFFFFFFC; ligne = 0; budget = 0; f_08000000(); arret("fin du programme"); return 0;
}
static ID3D11Device *dev; static DWORD WINAPI garde(LPVOID p) {                       /* essais : signale un jeu fige */
    u32 v = ~0u; (void)p; for (;; v = no_image) { Sleep(10000); extern int fond_rose; if (v != no_image || en_photo || (dev && !relief_pret) || fond_rose) continue; printf("FIGE image %u ligne %d budget %d suite %08X R:", no_image, ligne, budget, suite); for (int i = 0; i < 16; i++) printf(" %08X", R[i]); printf("\n pile :"); for (int i = 0; i < 60; i++) { u32 x = r32((R[13] & ~3u) + 4 * i); if (x >> 24 == 8) printf(" %08X", x); } printf("\n"); fflush(stdout); exit(3); }
}
static DWORD WINAPI fil(LPVOID p) { (void)p; return lancer(); }
int main(int argc, char **argv) {
    const char *nr = argc > 1 ? argv[1] : "jeu.gba"; FILE *f = fopen(nr, "rb"); if (!f) { MessageBoxA(0, "Fichier jeu.gba introuvable a cote du programme.", "Zelda", MB_ICONERROR); return 1; }
    rom = calloc(1, 0x2000000); taille_rom = (u32)fread(rom, 1, 0x2000000, f); fclose(f); init_appels(); init_monde(); SYSTEM_INFO si; GetSystemInfo(&si); init_rendu(max(0, min(7, (int)si.dwNumberOfProcessors / 2 - 1))); snprintf(nom_sauvegarde, sizeof nom_sauvegarde, "%s.sav", nr); memset(zone_sauvegarde(), 0xFF, 0x2000);
    if (argc > 3 && !strcmp(argv[2], "--essai")) { essai = 1; script = fopen(argv[3], "r"); if (argc > 4 && (f = fopen(argv[4], "rb"))) { fread(zone_sauvegarde(), 1, 0x2000, f); fclose(f); } }
    else {
        if (argc > 3 && !strcmp(argv[2], "--demo")) { demo = strstr(argv[3], "lent") ? 2 : 1; script = fopen(argv[3], "r"); }
        lire_reglages(nr); if ((f = fopen(nom_sauvegarde, "rb"))) { fread(zone_sauvegarde(), 1, 0x2000, f); fclose(f); }
        SetProcessDPIAware(); WNDCLASSA c = {0}; c.lpfnWndProc = message; c.hInstance = GetModuleHandleA(0); c.lpszClassName = "zelda"; c.hCursor = LoadCursorA(0, IDC_ARROW); RegisterClassA(&c); RECT r = {0, 0, 1280, 720}; AdjustWindowRect(&r, WS_OVERLAPPEDWINDOW, 0);
        fen = CreateWindowA("zelda", "Zelda Project Remake", WS_OVERLAPPEDWINDOW | WS_VISIBLE, CW_USEDEFAULT, CW_USEDEFAULT, r.right - r.left, r.bottom - r.top, 0, 0, c.hInstance, 0); timeBeginPeriod(1);
        WAVEFORMATEX w = {WAVE_FORMAT_PCM, 2, 32768, 32768 * 4, 4, 16}; if (waveOutOpen(&hw, WAVE_MAPPER, &w, 0, 0, 0)) hw = 0;
    }
    if (essai) { CreateThread(0, 0, garde, 0, 0, 0); return lancer(); }
    init_d3d(); SetThreadPriority(CreateThread(0, 64 << 20, fil, 0, STACK_SIZE_PARAM_IS_A_RESERVATION, 0), THREAD_PRIORITY_HIGHEST);   /* le jeu et le son passent avant l'affichage */ DWORD der = GetTickCount();
    for (;;) { MSG m; while (PeekMessageA(&m, 0, 0, 0, PM_REMOVE)) { TranslateMessage(&m); DispatchMessageA(&m); } if (fini) { sauver(); ExitProcess(0); }
        if (IsIconic(fen)) { Sleep(20); continue; } afficher();
        if (getenv("ZELDA_MODE") && GetTickCount() - der >= 1000 && chaine) { IDXGISwapChainMedia *sm; if (SUCCEEDED(IDXGISwapChain1_QueryInterface(chaine, &IID_IDXGISwapChainMedia, (void **)&sm))) { DXGI_FRAME_STATISTICS_MEDIA st = {0}; HRESULT hr = IDXGISwapChainMedia_GetFrameStatisticsMedia(sm, &st); FILE *o = fopen(getenv("ZELDA_MODE"), "a"); RECT q; GetClientRect(fen, &q); if (o) { fprintf(o, "%ldx%ld resultat %08lX mode %d (0 compose, 1 calque direct, 2 aucun) ips %ld\n", q.right, q.bottom, hr, (int)st.CompositionMode, ips); fclose(o); } IDXGISwapChainMedia_Release(sm); } }
        if (GetTickCount() - der >= 1000) { char s[160]; char mode[60]; sprintf(mode, " - decor x%s - lissage %s", vue_haute == 240 ? "1,5" : vue_haute == 320 ? "2" : "3", lissage == 8 ? "x8" : lissage == 4 ? "x4" : "non"); if (demo) sprintf(s, "demo, image %u, %ld ips, attente script %d, son %d", no_image, ips, attente, vite); else sprintf(s, "Zelda Project Remake - %ld images par seconde%s", ips, mode); SetWindowTextA(fen, s); ips = 0; der = GetTickCount(); } }
}
