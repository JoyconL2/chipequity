"""Offline: the current season's fits with two versions of the box model's defense part."""
import os, sys, shutil, subprocess, json, pandas as pd
R = os.path.abspath("m"); OUT = os.path.abspath("o27"); os.makedirs(OUT, exist_ok=True); sys.path.insert(0, os.path.abspath("b"))
from dvar import patch
os.chdir(R); CUR = "2026-27"
for v in ("now", "donly"):
    if v == "donly":
        for n in ("box_prior", "box_prior1"): x = patch(open(f"cepm/{n}.py").read()); assert "def dfit(" in x; open(f"cepm/{n}.py", "w").write(x)
    r = subprocess.run([sys.executable, "update/run.py", "--skip-fetch"], env=dict(os.environ, D_VAR=v), capture_output=True, text=True); print(v, r.returncode, r.stdout[-1500:], r.stderr[-3000:], flush=True)
    o = f"{OUT}/{v}"; os.makedirs(o, exist_ok=True)
    for f in ("cepm/disp1.csv", "cepm/disp3.csv"): x = pd.read_csv(f); x[x.window_end == CUR].to_csv(f"{o}/{os.path.basename(f)}", index=False)
    x = pd.read_csv("load/luck3.csv", dtype={"w": str}); x[x.window_end == CUR].to_csv(f"{o}/luck3.csv", index=False)
    for n in ("margin_attr_od", "po_lead", "tm_sums", "comp_share", "def_share", "po_def"): x = pd.read_csv(f"load/{n}.csv"); x[x.season == CUR].to_csv(f"{o}/{n}.csv", index=False)
    shutil.copy("site/data.json", f"{o}/data.json")
    if v == "now": shutil.copy(f"stints/stints_{CUR}_rs.csv", OUT)
