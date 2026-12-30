# By DexterZoo
"""Ecrit assets/sprites/armes/couleurs.json : palettes communes 0, 1, 2 et 4 de Minish Cap. Usage : python -I couleurs_armes.py <rom> <picori>"""
import json, sys, os
ici = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2], os.path.join(ici, "assets")]
src = open(os.path.join(ici, "outils", "extraire_graphismes.py"), encoding="utf-8").read().split('if QUOI in ("tout", "sprites"): sprites()')[0]
exec(compile(src, "extraire", "exec")); st = commun()
json.dump({str(p): st.pal[(16 + p) * 16:(17 + p) * 16] for p in (0, 1, 2, 4)}, open(os.path.join(ici, "assets", "sprites", "armes", "couleurs.json"), "w"))
