"""Serve only the compiled UI, never repository files."""
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from starlette.staticfiles import StaticFiles
from tools.validate_manifest import ROOT

DIST = ROOT / "dashboard/frontend/dist"

def install_ui(app: FastAPI, dist: Path = DIST):
    dist = dist.resolve()
    @app.get("/", include_in_schema=False)
    def index():
        path = dist / "index.html"
        if not path.is_file() or path.is_symlink():
            raise HTTPException(503, "Frontend not built; run the Agent Range launcher")
        return FileResponse(path, media_type="text/html", headers={
            "Cache-Control":"no-store", "X-Content-Type-Options":"nosniff",
            "Content-Security-Policy":"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
            "Referrer-Policy":"no-referrer"})
    app.mount("/assets", StaticFiles(directory=dist/"assets", check_dir=False), name="ui-assets")
