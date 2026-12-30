# By DexterZoo
"""Lance 8 parties au hasard, trois a la fois en priorite basse, et rassemble les arrets."""
import subprocess, re, concurrent.futures as cf
def partie(s):
    try: return s, subprocess.run(["./zelda.exe", "../essais/alttp_minish_essai6.gba", "--essai", f"essais/h{s}.txt"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=100, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS).stdout
    except subprocess.TimeoutExpired as e: return s, (e.stdout or b"").decode(errors="replace") + "\nBLOQUE"
with cf.ThreadPoolExecutor(3) as ex:
    for s, t in ex.map(partie, range(8)): print(s, re.sub(r"(\d+:\d+ )+", "", t).strip()[-330:], flush=True)
