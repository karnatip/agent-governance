from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .scenarios import DemoController


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
WEB_ROOT = PROJECT_ROOT / "web"
STATIC_ROOT = WEB_ROOT / "static"


def create_app() -> FastAPI:
    app = FastAPI(title="Agent Governance Demo")
    controller = DemoController()
    app.state.controller = controller
    app.mount("/static", StaticFiles(directory=STATIC_ROOT), name="static")

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(WEB_ROOT / "index.html")

    @app.get("/api/scenarios")
    async def scenarios() -> dict:
        return {"scenarios": controller.scenario_catalog()}

    @app.get("/api/state")
    async def state() -> dict:
        return await controller.get_state()

    @app.post("/api/reset")
    async def reset() -> dict:
        return await controller.reset()

    @app.post("/api/scenarios/{scenario_id}/start")
    async def start_scenario(scenario_id: str) -> dict:
        known = {item["id"] for item in controller.scenario_catalog()}
        if scenario_id not in known:
            raise HTTPException(status_code=404, detail="Unknown scenario")
        return await controller.start(scenario_id)

    return app


app = create_app()
