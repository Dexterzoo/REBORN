# The Minish Cap (Europe) : notes de rétro-ingénierie

État au 30/12/2026. Les adresses viennent de `outils/analyse_rom.py` (sortie complète : `analyse_rom.txt`).
But (30/12/2026) : mettre les textures de Minish Cap dans A Link to the Past version GBA.
La ROM de Minish Cap est lue sur place. Celle d'ALTTP est copiée dans `alttp-gba/`, l'original n'est jamais modifié.

## Identité

| Champ | Valeur |
|---|---|
| Titre / code / éditeur | `GBAZELDA MC` / `BZMP` / `01` |
| Taille | 16 Mio |
| SHA-1 | `cff199b36ff173fb6faf152653d1bccf87c26fb7` |
| Checksum d'en-tête | `0xCD`, correct |
| Référence | identique à `tmc_eu.gba` dans zeldaret/tmc |

## Démarrage (lu dans les octets, 0x080000C0 à 0x080000FF)

- `0x08000000` saute à `0x080000C0`.
- Pile IRQ `0x03007FA0`, pile principale `0x03007F00`.
- `0x03005D90` est écrit dans `0x03007FFC` : c'est le gestionnaire d'interruptions, exécuté depuis l'IWRAM.
- Appel de `0x08000118` (Thumb), puis de `0x080559E8` (Thumb). Le second est sans doute `AgbMain` (déduit de sa place, pas encore vérifié).

## Plan de la ROM

| Zone | Contenu | Certitude |
|---|---|---|
| `0x08000000` à env. `0x080C0000` | code, surtout Thumb | forte (densité de `push {..., lr}`) |
| env. `0x080AE8F0` à `0x080B07A4` | moteur son MP2k (constantes `Smsh`) | forte |
| `0x08300000` à `0x085FFFFF` | essentiel des blocs LZ77 | moyenne (400 candidats sur 405, faux positifs possibles) |
| env. `0x089B0000` à `0x08B07000` | textes des 5 langues, accents codés comme en Latin-1 | forte (mots repérés, bornes approximatives) |
| `0x08EF32CC` | `EEPROM_V124` : sauvegarde EEPROM | forte |
| `0x08EF333C` à la fin | vide (`0xFF`), 1 100 996 octets libres | forte |

Dans les textes, les octets `0x02 xx` encadrent les mots en couleur (`02 01` Bombe `02 00`).

## Extraction (outils/extraire_graphismes.py)

- `assets/sprites` : 539 planches PNG à fond transparent, avec un JSON (taille de case, origine, animations). 55 ont des tuiles manquantes, 29 sont vides, 1 erreur (voir `bilan.txt`).
- `assets/decors` : 597 salles en PNG, cartes `.tmx` pour Tiled, jeux de tuiles 16x16. Les tuiles chargées en cours de jeu manquent (bords et eau du bourg d'Hyrule par exemple).
- La palette 0x16 est celle de Link en tunique verte.

## A Link to the Past & Four Swords (Europe, AZLP)

SHA-1 `3bb7f97ada7d60d8d334b271084effd1db853b32`, 8 Mio, sauvegarde `EEPROM_V122`.

| Adresse | Contenu |
|---|---|
| `0x2A7F9C` à `0x2AFF9C` | feuille de Link, 32 Ko, 4bpp GBA non compressé, cases 16x16 (têtes et corps séparés) |
| `0x4395A8` | palettes de Link : verte, bleue, rouge, puis lapin (32 octets chacune) |
| `0x2B04B4` et suivantes | environ 300 feuilles LZ77 de 0x800 octets (64 tuiles) : ennemis, objets, décors |
| `0x2A6A44` et suivantes | table de pointeurs vers ces feuilles |
| `0x4CE000` à env. `0x55F000` | graphismes non compressés, au moins en partie de Four Swords |
| `0x6DA958` à la fin | vide, 1 201 832 octets libres |

Essai 1 (`outils/injecter_link.py`) : têtes de face, de profil et de dos remplacées, cheveux blonds. Contrôlé dans les données, pas encore vu en jeu.

Essai 2 (`outils/injecter_link_fidele.py`, 30/12/2026) : fidélité à Minish Cap choisie pour le projet.

- Palette d'origine de Minish Cap, tuniques bleue (charme de Nayru) et rouge (charme de Din) comprises. Couleur 13 réservée aux manches : sur SNES, les gants la remplacent (à confirmer sur GBA).
- 138 poses entières posées sur l'assemblage d'ALTTP (`donnees/poses_link_spritesomething.json`, projet public SpriteSomething, tables de la version SNES).
- Limite : têtes de 16 pixels de large, Minish Cap en fait 18, donc le bout des oreilles perd un pixel de chaque côté.
- Restent seulement recoloriées : prière, réveil au lit, roulade d'arbre, eau, squelette, etc. (liste affichée par le script). Lapin inchangé. Épée et bouclier : autres feuilles, pas touchées.

## Essai 3 : code du jeu modifié (30/12/2026, `outils/essai3_link.py`)

Méthode retenue : rétro-ingénierie, pas d'émulateur. Outils : `outils/desass.py` (désassembleur Thumb), `outils/asm_thumb.py`, `outils/poses_alttp.py`.
La routine de Link est un portage de la version SNES, documentée par snesrev/zelda3 (`LinkOam_Main`).

| Adresse (ALTTP EU) | Rôle |
|---|---|
| `0x03002230` | bloc d'état du jeu ; `+0x964` rang de pose, `+0x173C` numéro d'image x 2, `+0x960/0x961` x et y de Link |
| `0x03002780` | liste des 128 sprites, effacée à chaque image par `0x08069EA0` |
| `0x080A52AC` | dessin de Link : annexes `080A53B4`, épée `080A57A0`, bouclier `080A5C08`, ombre `080A5E60`, corps `080A6160` |
| `0x080A50FC` | conversion des attributs SNES vers GBA |
| `0x080A7758` | envoi des tuiles de Link et des armes en mémoire vidéo |
| `0x0816AF6C`, `0x0816A94C` | rang de pose vers image (511), puis image vers position et miroirs (303 x 3 octets) |
| `0x082A629C`, `0x082A6506` | source de la tête et du corps pour chaque image |
| `0x081346F8`, `0x082A75D6` | éclaircissement des couleurs selon le réglage de luminosité |
| `0x082CFA58`, `0x082CFD7C` | feuilles LZ77 des épées et des boucliers (non modifiées) |
| `0x0200233D`, `0x0200233E` | niveau de l'épée et du bouclier |

Crochets : `0x080A6398` (placement en un objet 32x32, armes, couleurs), `0x080A7990` (envoi vidéo en `0x06016000`), `0x0813213C` (palettes de Link sans éclaircissement).
Données et code ajoutés de `0x6DB000` à `0x6F9A90`.
Armes : épées Smith, verte, rouge, Four Sword pour les niveaux 1 à 4 ; petit bouclier pour les niveaux 1 et 2, bouclier miroir pour le 3. Palettes de sprites 14 et 15.
À surveiller en jeu : tuiles de sprites `0x300` et plus supposées libres (aucune adresse directe trouvée dans le code d'ALTTP), position de la main par rapport à l'épée. Lapin et autres objets inchangés.

## Essai 4 : décors du monde de la Lumière (30/12/2026, `outils/essai4_decors.py`, lecture par `outils/monde_alttp.py`)

| Adresse (ALTTP EU) | Contenu |
|---|---|
| `0x0815148C`, `0x0815170C` | cartes LZ77 des zones (64x64 tuiles, format GBA, 4 écrans de 32x32), couche du bas et du haut ; 0 à 63 Lumière, 64 à 127 Ténèbres, 128 et plus : spéciales |
| `0x081513FC` | zone parente des grandes zones (thème et couleurs) |
| `0x082A68C0` | pointeurs des feuilles de tuiles de décor (64 tuiles 4bpp chacune) |
| `0x082A6C6C`, `0x082A6FD4`, `0x0814E034` | 8 feuilles par thème (Lumière 0x20, Ténèbres 0x21), 4 feuilles propres, choix par zone |
| `0x0814E0B4`, `0x082A748C` | jeu de couleurs par zone ; couleurs source en `0x08439448` (blocs 0xC00, 0xD00, 0xE00) |
| `0x0815731A` | table des 3752 blocs 16x16, utilisée pour les blocs modifiés en jeu et les collisions : **ne pas changer les numéros de tuiles** |

- Feuilles 58 (arbres), 59, 60, 62 : seulement dans la Lumière. Rangées de couleurs 0 et 1 : affichage tête haute, ne pas toucher.
- Fait : 718 arbres exacts (59 tuiles), buissons, hautes herbes, touffes, chemin ; couleurs de Minish Cap pour herbe, chemin, falaises, eau, clôtures, sable.
- Approché : quelques nuances du buisson et des hautes herbes (7 couleurs par demi-rangée).
- Restent des dessins d'ALTTP : falaises, eau, maisons, château, clôtures, pierres, fleurs, souches. Ténèbres et donjons pas commencés.
- Arbres posés 8 pixels plus haut que les racines d'origine : collisions inchangées, donc léger décalage possible.
- Code : suite du crochet `0x0813213C` (couleurs brutes) et crochet `0x081346F8` (bit 15 = couleur à ne pas éclaircir, pour le fond d'herbe).

## Essai 5 : falaises, clôtures, couleurs des maisons (30/12/2026, `outils/essai5_falaises.py`, à lancer après `essai4_decors.py`)

- Texture de Minish Cap posée dans le contour des falaises d'ALTTP : face sud colonne par colonne (32 px, milieu répété si plus haut), murs et diagonales ligne par ligne, bord nord. Tuiles 0x40 à 0xB3, feuilles 59 et 60.
- Murs de côté de Minish Cap : 16 px contre environ 24 dans ALTTP, donc une fine bande solide peut paraître vide du côté haut.
- Restent d'ALTTP : bords de falaise au contact de l'eau (feuille 91), certains hauts de la montagne, entrées de grottes, escaliers.
- Maisons : dessin d'ALTTP, couleurs de Minish Cap (toits rouges et bleus, bois, pierre). Une maison de Minish Cap demande 78 à 88 tuiles et plusieurs palettes ; la feuille 61 n'en a que 64, partagées. Il faut d'abord trouver ou libérer de la mémoire vidéo.
- Place libre dans la ROM à partir de `0x74A5C4` (environ 730 Ko).

## Programme natif (30/12/2026, dossier `port/`, jeu prêt dans `jeu/`)

Changement de cap décidé : plus de ROM modifiée comme produit final, mais tout le code traduit en C, avec notre fenêtre et notre rendu. `jeu.gba` (= essai 5) reste lu au démarrage pour les données.

- `traduire.py <rom> gen $(cat ram.txt)` : ARM/Thumb vers C (8 802 fonctions, 578 338 instructions). `ram.txt` = code copié en RAM, `source:destination:entrée`. Pièges réglés : saut sans retour (`suite`), `bl` utilisé comme saut long interne (`interne()`), `bx pc`.
- `compiler.py` : incrémental (tout est refait si `src/jeu.h` change). `src/moteur.h` ne recompile que le moteur.
- `src/machine.c` mémoire, DMA, minuteries, interruptions, BIOS, EEPROM ; `son.c` ; `monde.c` cartes des 128 zones ; `rendu.c` image recomposée à la taille de la fenêtre ; `fenetre.c` D3D11, commandes, scripts d'essai.
- Mémoire : caméra `03002B80`/`03002B86`, Link x `030038F4` y `030038F0`, module `03002BDC`, sous-module `03002BDD`, intérieur `03002BE2`, salle `03002C0A`, entrée `03002C4C`, salle entière x/y `03002C10`/`03002C11`, limites dehors `03002DA4` (y min, y max, x min, x max) ; dedans y en `DA4`, x en `DAC` (quart min, entier min, quart max, entier max), zone `030030A2`.
- Plans : BG0 barre et textes, BG1 carte couche 1, BG2 carte couche 0, BG3 pluie et effets. Dehors, sous-modules 1 à 7 du module 9 = glissement d'écran, escamoté (musique suspendue par le crochet sur `081359BC`).
- Vide des salles : case `7015`, dessinée en noir. Tache d'ombre des personnages : tuile `CC`, remplacée par nos ombres.
- Fond noir pendant l'orage du début : on prend la couleur 0x28 de la palette.
- Essais : `zelda.exe rom --essai script [sauvegarde]` ; `hasard.py` (8 parties au hasard), `entrees.py` (les 133 entrées), `planche.py` (captures en PNG).
- Limites connues : couleurs des zones voisines approchées dans le monde des Ténèbres ; ennemis des zones voisines absents tant qu'on n'y est pas ; Four Swords jamais lancé ; pas de partie jouée du début à la fin.

### Son, affichage et relief 3D (30/12/2026, plus tard)

- Crépitement régulier : le moteur de son du jeu attend exactement 11 envois de 16 échantillons par image (176 à 10,5 kHz, minuterie 0xF9C4). Le découpage grossier du temps en donnait 12 puis 10 toutes les 8 images. `son.c` avance maintenant les voies au cycle près (`avancer`). Contrôle : commande `tracedma 1`.
- Réserve de son d'environ 4 images, tenue par un étirement inférieur à 0,5 %. Crochets `0812B7E0` et `0812B7EC` : le son attend pendant un passage de zone escamoté.
- Traits horizontaux : affichage sans coupure d'image par défaut (F10 pour l'affichage libre), heure de l'image publiée en même temps qu'elle.
- `src/relief.c` : hauteurs du monde de la Lumière déduites des dessins (face sud de n pixels = mur de n pixels, sols reliés par résolution itérative, au démarrage en tâche de fond). `src/trois_d.c` : rendu D3D11, un carré par pixel du décor, caméra à 41°, ombres calculées dans le champ de hauteurs, personnages debout. F7 l'active ou non.
- Limites du relief : seulement dehors dans le monde de la Lumière ; portes et intérieurs en vue plate ; côtés des maisons étirés ; bâtiments spéciaux (château, sanctuaire) non vérifiés.
- Essais : `photo3 fichier L H`, `relief x y l h fichier`, `--demo script` (vraie fenêtre, mesures dans `essais/demo.txt` ; ne pas laisser la fenêtre au premier plan, sinon pas d'accéléré).
- En vue très large, le jeu ne place les ennemis que jusqu'à environ 60 pixels hors de l'écran d'origine : ils peuvent apparaître sur les côtés.

### Textures refaites pour le relief (essai 6, 30/12/2026)

- `outils/essai6_retouches.py <essai5> <essai6>` : pieds d'arbre (tuiles 0x35 et 0x2D, 144 cases 0x0C retirées des cartes), roche à la place de la trame en zigzag (0x45 0x55 0x65 0x75). `jeu.gba` = essai 6. Libre à partir de `0x759A6C`.
- `relief.c` : parois de côté presque verticales avec distance au pied et au sommet (`rel_mur`), falaises en biais lissées, eau reconnue à sa couleur, une hauteur unique par bâtiment (toit doublé sur la couche 1, 4 rangées de mur au plus).
- `trois_d.c` : fonction `roche` = falaise de Minish Cap posée debout sur les parois et les arrières ; côtés des maisons en planches ; vue plate si le plan du dessus défile à part (montagne, brume).
- Caméra libre pour les essais : `lieu fichier x y` (coordonnées du monde en pixels) ; `essais/visite0..3.txt` photographie les 64 zones. Les zones blanches ou vertes de la montagne y sont normales (ciel absent).
- Restent : château, sanctuaire et statues presque à plat ; quelques arbres mal découpés dans les Bois Perdus ; petites pointes au bout des murets.

### Arrière des falaises (30/12/2026)

- Sommets de la grille : sur un saut de hauteur vers le sud (> 3 px), le sol bas se prolonge à plat sous le plateau au lieu de monter en pente (`vs_sol`, `zb`). Le mur arrière n'est jamais dessiné, il est toujours caché.
- Rebords vus de derrière (tuiles 0x80 0x81 0x4C 0x6A 0x6D 0x90 0x91, `rel_mur` = 253, et diagonales nord, 252) : le dessin de Minish Cap reste sur le bord du plateau et la chute est placée juste derrière. Un simple liseré ne se lisait pas.
- Caméra à 46° (`trois_d.c`, `an`) : en dessous de 45°, le bord coupe les jambes de Link collé derrière une falaise. Toujours vérifier avec `essais/derriere.txt`, pas seulement avec la caméra libre.
- Falaises à deux étages : une seule chute, à 4,5 px du bord bas, comme les bords droits ; murs de côté presque verticaux au même endroit (sinon rien ne se raccorde dans l'angle). Les deux rangées de rebord restent sur le plateau. Mur visible de biais = `roche`.
- Étangs : la butte autour de l'eau (0x84 à 0x87, 0x94 à 0x97, 0xA4, 0xA5, 0xB4, 0xB5) est un dessin au sol, pas une paroi. Berges de moins de 34 px donnant sur l'eau (`Bande.eau`) : dessin d'origine. Prolongement du sol seulement au-delà de 4,5 px de saut, sinon l'eau est recopiée sur la rive.
- Tuile 0x68 (angle des bords doubles) refaite dans l'essai 6 (sha1 `9b0b33f8`).
- Diagonales : milieu de la paroi interpolé entre rangées (`bande_paroi`, `suite_paroi`). Tuile 0x69 = simple ombre d'herbe, pas une paroi. Berges de moins de 20 px : dessin d'origine.
- Contrôle : `cases x y nx ny` et `pixels X Y nx ny` après `relief` ; `essais/dos_ap.txt`, `essais/coins.txt`.
- Restent (visite des 64 zones) : grandes falaises à trois étages et plus à l'est (rivière de l'est, bord du monde), quelques diagonales en damier tournées vers le sud-est.
- Attention aux planches : si un essai échoue, `planche.py` s'arrête et l'ancienne image reste. Toujours effacer les captures avant.

### Trous dans le décor (30/12/2026)

- Contrôle : commande `rose` (fond rose vif), scripts `essais/trous0..3.txt` (256 vues des 64 zones), puis `python -I compte_trous.py`. Avant : 46 vues trouées sur 144 à l'intérieur du monde, 4 367 pixels. Après : 0. À relancer après tout changement de `vs_sol` ou de `relief.c`.
- Cause : le sol prolongé derrière un plateau était détaché du bord. `vs_dos` ajoute la face verticale manquante avec les mêmes sommets, donc le décor est fermé par construction.
- Raccord entre rebord droit et diagonale : une bande de paroi sans dénivelé mais posée sur le plateau garde son dessin (`rel_mur` = 253).

### Plateaux en pente vers l'arrière (30/12/2026)

- Capture en jeu : pans roses des diagonales et creux vert entre eux, derrière les plateaux. Cause géométrique : en projection oblique, un plateau de hauteur H laisse H pixels de sol caché derrière lui, que la perspective montre.
- Solution dans `resoudre` : deux calculs. Le premier donne le sens des diagonales (`arriere`), le second impose une marche de 7 px derrière les plateaux (11 px pour les rebords doubles) ; le plateau descend en pente douce de l'avant vers l'arrière. Faces sud inchangées.
- Hauteurs des murs de côté interpolées d'une rangée à l'autre (sinon barreaux tous les 8 px).
- Trous recomptés : 0.
- Restent : grandes falaises de l'est et de la rivière (pans triangulaires), toits de quelques bâtiments bosselés.

### Diagonales : dents et damier (30/12/2026)

- Dents de scie (capture en jeu) : la chute avançait en escalier, un pixel par rangée. `hauteur` fait maintenant une pente de 1,8 px à partir de 5,6 px du bord bas (en dessous, la pente déborde des cases et ondule tous les 8 px). Couleur unie sombre, sinon effet de peigne.
- Damier : les cases pleines 0x45 et 0x55 sont dessinées par `ps_sol` en strates parallèles au bord (motif des tuiles 0x90 et 0x91, `rel_mur` = 252 et second octet 100 + distance).
- `coupe.py` : agrandir un détail. Toujours vérifier à l'échelle des captures en jeu, les vues d'ensemble cachent ce genre de défaut.
- Bords droits : le sol prolongé juste derrière un rebord (`mur` = 252 ou 253 à la rangée suivante) est peint en roche sombre comme les diagonales, au lieu d'une ombre verdâtre ; les pixels d'herbe des 4 premières rangées du rebord aussi (`nuit` dans `ps_sol`). Contour continu partout.
- Angles intérieurs : 109 cases d'herbe 0x4D entre la frange (0x4C, 0x6A) et la diagonale remplacées par la suite de la frange (essai 6, sha1 `d8bc4ed0`, libre à partir de `0x7653E4`). Collisions inchangées.
- `rel_mur` = 252 : second octet 1 = pente du bord, 0 = dessin, 100 et plus = strates. La règle « pente = roche sombre » ne vaut que pour 1.
- Écran brouillé : Windows peut passer la fenêtre agrandie en calque direct, et l'image s'y brouille ; une capture force la composition, donc le défaut n'y apparaît jamais. Plus de chaîne d'images : dessin dans une texture GDI puis `BitBlt` (`copier_toile`), rythme `DwmFlush`. `ZELDA_DIRECT=1` rend l'ancien chemin, `ZELDA_MODE=fichier` écrit le mode, `ZELDA_COULEUR=1` sert au test de coupure. F10 retiré.
- `hasard.py` se lance seul : avec d'autres tests en même temps, des parties dépassent le délai.
- Arbres : `boule` (ellipsoïde vu en oblique) et `colonne` (6 cases par arbre, coutures en 0 et 6) dans `relief.c`. `vs_obj` : hauteurs moyennées aux coins et débord de 8 %, plus de fentes (« traits »). `ps_obj` : lumière selon la pente, ombres portées entre arbres. Sol sombre seulement à l'intérieur des forêts (`feu`).
- Sommets d'arbres coupés : 390 cases posées sur la couche 1 par `essai6_retouches.py` (sha1 `141022be`, libre à partir de `0x76D8A0`).
- Pont du château : la case 0x10F est pavé ou eau selon sa palette ; `bleue` garde maintenant un avis par palette.
- `monde_plat.py` et la commande `cartes fichier` : monde à plat, pour voir le dessin d'origine.
- Reste : arbres du Bois Perdu coupés en haut (autres cases), petits morceaux isolés rares, falaises de l'est.
- Lissage : entrées `sample` dans les shaders (chaque point calculé 4 ou 8 fois), F6. À plat : rendu à un nombre entier de points par pixel puis réduction (`montrer_plat`, `ps_reduit`). Réglages gardés dans `jeu.gba.cfg`.
- Dézoom F9 : `vue_haute` 214, 267 (défaut), 320, 400, 160.
- `clairs` (relief.c) : cases où aucune ombre ne peut tomber, second octet de `rel_mur` = 0 ; image identique au point près, 25 % plus rapide.
- Personnages : `080C7144` remplace y par 192 au-delà de -64..191. Crochets `note_place` (traduire.py) : vraie place gardée dans `Image.place`. Ombres (y sur 8 bits) recalées sur le corps voisin dans `ou`.
- Essais : `photop`, `oam`, `lissage n`.
- Dézoom, choix retenu (30/12) : décor x1,5 à chaque démarrage (`vue_haute` 240), x2 (320), x3 (480), F9 ou molette ; pas plus loin. Seul le lissage est gardé dans `jeu.gba.cfg`. Salles fermées limitées à 400 (`vue_de`).
- Le plan de pluie est recalculé aussi quand la vue change, et garde une taille visible au-delà de 400.
