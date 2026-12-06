import subprocess, sys
g = lambda *a: subprocess.run(["git", *a], check=False)
g("config", "user.name", "kevaughn"); g("config", "user.email", "65196658+JoyconL2@users.noreply.github.com")
g("add", "-A", "hist60/raw")
if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0: print("nothing to commit"); sys.exit(0)
g("commit", "-m", "hist60: raw NBA.com season totals"); sys.exit(subprocess.run(["git", "push"]).returncode)
