"""Local Agent Range API with allowlisted execution."""
from typing import Literal
from fastapi import FastAPI
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from dashboard.backend.labs import router
from dashboard.backend.services import router as services_router
from dashboard.backend.observation_api import router as observation_router
from dashboard.backend.control_coverage import router as controls_router
from dashboard.backend.multi_lab_coverage import router as scoped_controls_router
from dashboard.backend.evidence_history import router as evidence_router
from dashboard.backend.multi_lab_history import router as multi_lab_history_router
from dashboard.backend.scenario_facts import router as scenario_facts_router
from dashboard.backend.free_lab import router as free_lab_router
from dashboard.backend.free_lab_lifecycle import router as free_lab_lifecycle_router
from dashboard.backend.runs import router as runs_router
from dashboard.backend.sandbox import router as sandbox_router
from dashboard.backend.settings import router as settings_router
from dashboard.backend.retention import router as retention_router
from dashboard.backend.telemetry import router as telemetry_router

app = FastAPI(title="Agent Range API", version="0.1.0")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])

app.include_router(router)
app.include_router(services_router)
app.include_router(observation_router)
app.include_router(runs_router)
app.include_router(controls_router)
app.include_router(scoped_controls_router)
app.include_router(evidence_router)
app.include_router(multi_lab_history_router)
app.include_router(scenario_facts_router)
app.include_router(sandbox_router)
app.include_router(settings_router)
app.include_router(retention_router)
app.include_router(free_lab_router)
app.include_router(free_lab_lifecycle_router)
app.include_router(telemetry_router)

class Health(BaseModel):
    status: Literal["ok"] = "ok"
    service: Literal["playground-api"] = "playground-api"
    api_version: Literal["v1"] = "v1"

@app.get("/api/v1/health", response_model=Health)
def health():
    return Health()

class Capabilities(BaseModel):
    lab_discovery: bool = True
    service_health: bool = True
    execution: bool = True
    evidence: bool = True
    framework_mapping: bool = False

@app.get("/api/v1/capabilities", response_model=Capabilities)
def capabilities():
    return Capabilities()

from dashboard.backend.static_ui import install_ui
install_ui(app)
