"""Smallest possible kernel payload: prove the kernel runs and see its environment."""
import os, platform, shutil, subprocess

print("python", platform.python_version())
print("disk free /kaggle/working (GB):", shutil.disk_usage("/kaggle/working").free / 1e9)
print(subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True).stdout or "no GPU")
os.makedirs("/kaggle/working/out", exist_ok=True)
open("/kaggle/working/out/hello.txt", "w").write("hello from kaggle\n")
