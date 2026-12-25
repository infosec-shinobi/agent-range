"""Local read-only scoped service inventory; B03 routes remain independent."""
from fastapi import APIRouter, HTTPException, Response
from dashboard.backend.observation_registry import Registry, RegistryError, ObservationInventory
from dashboard.backend.service_observation import ObservationError
from tools.validate_manifest import ROOT

router = APIRouter(prefix="/api/v1/service-observations", tags=["scoped service observations"])
_inventory = ObservationInventory(Registry(ROOT/"data"/"observations"))


def get_inventory():
    return _inventory


def _fail(error):
    code = str(error)
    if isinstance(error, ObservationError) or code == "scope_unknown":
        raise HTTPException(404, "scope_unknown", headers={"Cache-Control": "no-store"}) from None
    if code == "generation_conflict":
        raise HTTPException(409, "generation_conflict", headers={"Cache-Control": "no-store"}) from None
    raise HTTPException(503, "registry_unavailable", headers={"Cache-Control": "no-store"}) from None


@router.get("")
def scopes(response: Response):
    response.headers["Cache-Control"] = "no-store"
    try:
        return {"schema_version": 1, "scopes": get_inventory().list()}
    except (RegistryError, ObservationError) as error:
        _fail(error)


@router.get("/{scope_id}")
def observations(scope_id: str, response: Response):
    response.headers["Cache-Control"] = "no-store"
    try:
        return get_inventory().read(scope_id)
    except (RegistryError, ObservationError) as error:
        _fail(error)
