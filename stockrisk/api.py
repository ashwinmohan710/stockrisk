"""Serve the stockroom."""

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from stockrisk import ROOT

app = FastAPI(title="StockRisk")


@app.get("/api/store")
def store() -> FileResponse:
    return FileResponse(ROOT / "data" / "store.json", media_type="application/json")


if (ROOT / "web" / "dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "web" / "dist", html=True))
