# By DexterZoo
"""Compile le jeu. Ne recompile que les fichiers modifies ; moteur et code du jeu en meme temps.
Usage : python compiler.py [--tout]"""
import glob, json, os, subprocess, sys, time
ICI = os.path.dirname(os.path.abspath(__file__)); os.chdir(ICI); os.makedirs("build", exist_ok=True); t0 = time.time()
ENV = "build/env.json"
if not os.path.exists(ENV):
    vs = subprocess.run([os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"), "-latest", "-products", "*", "-property", "installationPath"], capture_output=True, text=True).stdout.strip()
    bat = os.path.join(vs, r"VC\Auxiliary\Build\vcvars64.bat")
    s = subprocess.run(f'"{bat}" >nul 2>&1 && set', shell=True, capture_output=True, text=True, errors="replace").stdout
    json.dump(dict(l.split("=", 1) for l in s.splitlines() if "=" in l), open(ENV, "w"))
env = json.load(open(ENV)); env["PATH"] = env.get("PATH") or env.get("Path"); m = os.path.getmtime
cl = next(p for d in env["PATH"].split(";") if os.path.exists(p := os.path.join(d, "cl.exe"))); lien = os.path.join(os.path.dirname(cl), "link.exe")
gen, src = sorted(glob.glob("gen/*.c")), sorted(c for c in glob.glob("src/*.c") if "trois_d" not in c); obj = lambda c: "build/" + os.path.basename(c)[:-2] + ".obj"
vieux = lambda c: "--tout" in sys.argv or not os.path.exists(obj(c)) or m(obj(c)) < max(m(c), m("src/trois_d.c") if "rendu" in c else 0, m("src/jeu.h"), m("src/moteur.h") if c.startswith("src") else 0)
taches = []
for noms, opt, nb in ((gen, ["/O1", "/w"], 12), (src, ["/O2", "/W3", "/D_CRT_SECURE_NO_WARNINGS"], 4)):
    f = sorted(filter(vieux, noms), key=os.path.getsize, reverse=True)
    if f: print(len(f), "fichiers a compiler", flush=True); taches.append(subprocess.Popen([cl, "/nologo", f"/MP{nb}", "/GS-", "/c", "/Fobuild\\", *opt, *f], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT))
ok = True
for t in taches:
    s = t.communicate()[0].decode("cp850", "replace"); ok &= t.returncode == 0
    print("\n".join([l for l in s.splitlines() if "error" in l or "warning" in l][:30]))
if not ok: sys.exit(1)
r = subprocess.run([lien, "/nologo", "/STACK:67108864", "/SUBSYSTEM:WINDOWS", "/ENTRY:mainCRTStartup", "/OUT:zelda.exe", *map(obj, gen + src), "user32.lib", "gdi32.lib", "winmm.lib", "d3d11.lib", "dxgi.lib", "dxguid.lib", "d3dcompiler.lib"], env=env, capture_output=True)
print(r.stdout.decode("cp850", "replace")[:3000]); print(f"{time.time() - t0:.0f} s"); sys.exit(r.returncode)
