"""Serve the final dashboard and forward its requests through n8n."""
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import httpx

from .knowledge import DIRECTORIES, POLICIES


app = FastAPI(title="Northstar Onboarding Dashboard")
WEB = Path(__file__).resolve().parents[1] / "web"
app.mount("/assets", StaticFiles(directory=WEB), name="assets")
ROUTES = {
    "intake": "POST", "status": "GET", "decision": "POST",
    "questions": "POST", "progress": "POST",
}


@app.get("/")
def dashboard():
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/policies/{filename}")
def policy(filename: str):
    if filename not in DIRECTORIES.values():
        raise HTTPException(404, "Policy not found")
    return FileResponse(POLICIES / filename, media_type="text/plain")


@app.api_route("/api/{route}", methods=["GET", "POST"])
async def forward(route: str, request: Request):
    if ROUTES.get(route) != request.method:
        raise HTTPException(404, "Unknown workspace action.")
    base = os.getenv("WORKFLOW_URL", "http://127.0.0.1:5678/webhook/northstar").rstrip("/")
    headers = {"Content-Type": "application/json"}
    if route == "decision" and "x-hr-key" in request.headers:
        headers["X-HR-Key"] = request.headers["x-hr-key"]
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            result = await client.request(
                request.method, f"{base}/{route}", content=await request.body(),
                params=request.query_params, headers=headers,
            )
    except httpx.RequestError as exc:
        raise HTTPException(502, "The onboarding workflow is unavailable. Retry shortly.") from exc
    return Response(
        content=result.content, status_code=result.status_code,
        media_type=result.headers.get("content-type", "application/json"),
        headers={"Cache-Control": "no-store"},
    )
