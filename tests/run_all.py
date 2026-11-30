"""Run every test file in this folder:   python tests/run_all.py   (needs only Pillow installed)"""
import glob
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
failed = []
for path in sorted(glob.glob(os.path.join(here, "test_*.py"))):
    name = os.path.basename(path)
    result = subprocess.run([sys.executable, path], capture_output=True, text=True)
    print(("ok   " if result.returncode == 0 else "FAIL ") + name)
    if result.returncode != 0:
        print(result.stdout[-2000:])
        print(result.stderr[-3000:])
        failed.append(name)
print(f"\n{len(failed)} failed" if failed else "\nall tests passed")
sys.exit(1 if failed else 0)
