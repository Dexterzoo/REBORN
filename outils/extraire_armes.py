# By DexterZoo
"""Extrait les epees (sprites 14 a 16) et le bouclier (17) de Link dans assets/sprites/armes.
Usage : python -I extraire_armes.py <minishcap_eu.gba> <depot picori>
A lancer avant couleurs_armes.py et essai3_link.py. Reutilise l'extracteur general."""
import os, sys
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2], os.path.join(ICI, "assets", "sprites", "armes")]; os.makedirs(sys.argv[3], exist_ok=True)
src = open(os.path.join(ICI, "outils", "extraire_graphismes.py"), encoding="utf-8").read().split('if QUOI in ("tout", "sprites"): sprites()')[0]
exec(compile(src, "extraire", "exec")); st = commun()
for sprite, palettes in ((14, (1,)), (15, (2, 0)), (16, (4,)), (17, (1,))):
    for p in palettes: planche(st, os.path.join(OUT, f"{sprite}_{p}"), sprite, p, "echange", 0)
