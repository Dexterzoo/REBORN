# By DexterZoo
"""Lance un script d'essai ; ajoute le code copie en RAM a traduire (ram.txt) et recommence."""
import os, re, subprocess, sys
ROM = "../essais/alttp_minish_essai6.gba"; sc = sys.argv[1]; extra = sys.argv[2:]
for _ in range(12):
    try: r = subprocess.run(["./zelda.exe", ROM, "--essai", sc, *extra], capture_output=True, text=True, timeout=40); s = r.stdout + r.stderr
    except subprocess.TimeoutExpired as e: print("BLOQUE", (e.stdout or b"")[-1500:], (e.stderr or b"")[-1500:]); break
    print(s[-1500:]); m = re.findall(r"parametre (\S+)", s)
    if not m: break
    l = open("ram.txt").read().split() if os.path.exists("ram.txt") else []
    if m[0] in l: print("deja connu"); break
    open("ram.txt", "w").write("\n".join(l + [m[0]]) + "\n")
    for c in (["traduire.py", ROM, "gen", *l, m[0]], ["compiler.py"]):
        q = subprocess.run([sys.executable, "-I", *c], capture_output=True, text=True); 
        if q.returncode: print(q.stdout[-2500:], q.stderr[-2500:]); sys.exit(1)
    print(q.stdout.split("\n")[-2], flush=True)
