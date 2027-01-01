import os,sys,subprocess,shutil
v=sys.argv[1];subprocess.run(["tar","xJf","b/rv.tar.xz"],check=True);os.chdir("m");subprocess.run(["tar","xJf","../b/s21.tar.xz"],check=True)
for n in("def_share","po_def"): shutil.copy(f"../v/{v}/{n}.csv.xz","base/")
for n in("def_credit","chip_build"): shutil.copy(f"../v/code/{n}.py","load/")
r=subprocess.run([sys.executable,"update/run.py","--skip-fetch"],env=dict(os.environ,CE_SHARE=v),capture_output=True,text=True);print(r.returncode,r.stdout[-3000:],r.stderr[-3000:])
os.makedirs(f"../out/{v}");shutil.copy("dist/model_stats.json",f"../out/{v}/");subprocess.run(["xz","-9","-k","-c","site/data.json"],stdout=open(f"../out/{v}/data.json.xz","wb"),check=True)
