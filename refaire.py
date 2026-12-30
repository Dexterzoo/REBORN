# By DexterZoo
"""Rebuilds the whole game from YOUR OWN cartridges: graphics, data, code translated to C, then zelda.exe.

Usage: python refaire.py <minishcap_eu.gba> <alttp_four_swords_eu.gba> <picori repository> <animations.json from SpriteSomething>

The original ROMs are only read. The result goes to jeu/; the save file (jeu.gba.sav) is never touched.
"""
import hashlib, os, shutil, subprocess, sys, time
if len(sys.argv) != 5: sys.exit(__doc__)
ICI = os.path.dirname(os.path.abspath(__file__)); MC, LTTP, PICORI, POSES = map(os.path.abspath, sys.argv[1:]); os.chdir(ICI); t0 = time.time()
sha = lambda p: hashlib.sha1(open(p, "rb").read()).hexdigest()
for p, s, n in ((MC, "cff199b36ff173fb6faf152653d1bccf87c26fb7", "The Minish Cap (Europe)"), (LTTP, "3bb7f97ada7d60d8d334b271084effd1db853b32", "A Link to the Past & Four Swords (Europe)")):
    if sha(p) != s: sys.exit(f"{p}: this is not {n}, expected sha1 {s}")
for d in ("assets", "donnees", "jeu", "port/essais/tr", *(f"essais/essai{i}" for i in (2, 3, 4, 5))): os.makedirs(d, exist_ok=True)
COPIE = os.path.join(ICI, "donnees", "poses_link_spritesomething.json")            # essai3_link.py reads it here
if not (os.path.exists(COPIE) and os.path.samefile(POSES, COPIE)): shutil.copyfile(POSES, COPIE)
E = lambda i: os.path.join(ICI, "essais", f"alttp_minish_essai{i}.gba")


def lancer(*c, dossier=ICI):
    print(f"[{time.time() - t0:4.0f} s]", os.path.basename(c[0]), flush=True)
    return subprocess.Popen([sys.executable, "-I", os.path.join(ICI, c[0]), *c[1:]], cwd=dossier, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")


def finir(*l):
    for p in l:
        s = p.communicate()[0]
        if p.returncode: sys.exit(f"{p.args[2]} failed\n{s[-3000:]}")


finir(lancer("outils/extraire_graphismes.py", MC, PICORI, "assets", "sprites"), lancer("outils/extraire_graphismes.py", MC, PICORI, "assets", "decors"), lancer("outils/extraire_armes.py", MC, PICORI))
finir(lancer("outils/couleurs_armes.py", MC, PICORI))
finir(lancer("outils/injecter_link_fidele.py", LTTP, MC, "assets", POSES, E(2), "essais/essai2"))
finir(lancer("outils/essai3_link.py", LTTP, MC, E(2), E(3), "essais/essai3"))
finir(lancer("outils/essai4_decors.py", LTTP, E(3), E(4), "essais/essai4"))
finir(lancer("outils/essai5_falaises.py", E(4), E(5), "essais/essai5"))
finir(lancer("outils/essai6_retouches.py", E(5), E(6)))
print("data:", sha(E(6)))
finir(lancer("port/traduire.py", E(6), "gen", *open("port/ram.txt").read().split(), dossier=os.path.join(ICI, "port")))
finir(lancer("port/compiler.py", dossier=os.path.join(ICI, "port")))
shutil.copyfile("port/zelda.exe", "jeu/zelda.exe"); shutil.copyfile(E(6), "jeu/jeu.gba")
print(f"done in {time.time() - t0:.0f} s: run jeu/zelda.exe")
