/* By DexterZoo */
/* Declarations internes du moteur (le code traduit n'en depend pas). */
#pragma once
#include "jeu.h"
extern int saute; extern u16 ior[0x200]; extern u32 no_image;
void son_ligne(void); void son_ecrit(u32 r, u16 v); void fifo_ecrit(int n, u32 v); int son_lire(s16 *b, int max); void dma_son(int n);

/* Tout ce qu'il faut pour redessiner une image du jeu, a n'importe quelle taille et n'importe quand. */
typedef struct {
    s64 heure;                       /* instant de publication */
    u16 reg[160][48], pal[160][512]; s32 aff[160][4]; u8 vram[0x18000], oam[0x400]; s16 place[128][2];      /* place : vraie position a l'ecran des personnages, ou 0x7FFF */
    int genre;                       /* 0 : ecran fixe (titre, menus) ; 1 : monde continu ; 2 : lieu ferme */
    int gx, gy;                      /* camera du jeu, en pixels du monde */
    int cx, cy;                      /* notre camera (coin d'une vue de 240 x 160 centree sur Link) */
    int x0, y0, x1, y1;              /* limites du lieu courant */
    int zone, tenebres; u16 viv[2][128 * 128];   /* cases du lieu courant, telles que le jeu les a modifiees */
} Image;
void capturer_ligne(int y); void affine_debut_image(void);
Image *image_capturee(void);         /* termine l'image en cours et la publie */
void rendre(const Image *a, const Image *b, float t, u32 *sortie, int pas, int L, int H);
void images_courantes(const Image **a, const Image **b);  /* reserve les deux dernieres images pour l'affichage */
void init_rendu(int fils); void init_monde(void);
int transition_a_sauter(void);

/* monde exterieur lu dans la ROM */
typedef struct { u16 pal[128]; u8 *feuille[8]; u16 carte[2][64 * 64]; } Zone;
extern Zone zones[128];

/* relief */
extern s16 *rel_sol, *rel_obj, *rel_ter; extern u8 *rel_mur; extern volatile long relief_pret; extern u8 rel_genre[1024];
unsigned long __stdcall relief_construire(void *q); void relief_image(const char *nom, int x0, int y0, int l, int h);
Image *image_du_lieu(int cx, int cy);
