"""Launch the Agent Range dashboard on the local host."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "dashboard/frontend"

def run(args, cwd=ROOT):
    subprocess.run(args, cwd=cwd, check=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", action="store_true", help="Install pinned dependencies and compile UI")
    args=parser.parse_args()
    # This launcher also supports direct script invocation from dashboard/.
    if sys.version_info[:2] < (3, 13):
        parser.error("Agent Range requires Python 3.13 or newer; recreate the virtual environment.")
    if args.setup:
        npm=shutil.which("npm.cmd" if os.name=="nt" else "npm")
        if not npm:
            parser.error("Node.js and npm required for setup")
        run([sys.executable,"-m","pip","install","-r","dashboard/backend/requirements-lock.txt"])
        run([sys.executable,"-m","pip","check"])
        run([npm,"ci"], FRONTEND)
        run([npm,"run","build"], FRONTEND)
    if not (FRONTEND/"dist/index.html").is_file():
        parser.error("Compiled frontend missing; use --setup")
    if not shutil.which("docker"):
        parser.error("Docker CLI required")
    run([sys.executable,"-m","uvicorn","dashboard.backend.main:app","--host","127.0.0.1","--port","8090","--workers","1"])

if __name__=="__main__":
    main()
