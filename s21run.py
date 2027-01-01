# with shooting luck
import os,sys,subprocess,shutil,tarfile
os.chdir("m");subprocess.run(["tar","xJf","../b/s21.tar.xz"],check=True)
r=subprocess.run([sys.executable,"update/run.py","--skip-fetch"],capture_output=True,text=True);print(r.returncode,r.stdout[-6000:],r.stderr[-3000:])
t=tarfile.open("../o21.tar.xz","w:xz")
for f in("dist/index.html","dist/model_stats.json","dist/update.json","load/luck3_rates.csv","load/solo.csv","load/def_share.csv"):
    if os.path.exists(f): t.add(f)
t.close()
