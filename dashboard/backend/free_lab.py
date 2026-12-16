"""Free Lab catalog and deployment preview. The planner has no execution adapter."""
from collections.abc import Callable, Collection
import errno
from graphlib import TopologicalSorter
import hashlib
import json
import socket
import sqlite3
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from dashboard.backend.local_requests import ORIGINS, is_local_json_action
from tools.validate_manifest import ROOT

CATALOG_PATH = ROOT / "infrastructure" / "free-lab" / "catalog.v1.json"
LOOPBACK = "127.0.0.1"
PORTS = range(18080, 18180)
MAX_REQUEST_BYTES = 8192
NO_STORE = {"Cache-Control": "no-store"}
router = APIRouter(prefix="/api/v1/free-lab", tags=["free-lab"])

Identifier = Annotated[str, Field(max_length=64, pattern=r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")]
Version = Annotated[str, Field(pattern=r"^[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}$")]
Network = Literal["control", "workload", "experiment"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Endpoint(Contract):
    id: Identifier
    container_port: Annotated[int, Field(ge=1, le=65535)]
    scope: Literal["internal", "loopback_optional"]


class Service(Contract):
    id: Identifier
    name: Annotated[str, Field(min_length=1, max_length=80)]
    status: Literal["preview", "dependency", "pending"]
    reason: Annotated[str, Field(min_length=1, max_length=200)]
    adapter_id: Identifier | None = None
    requires: list[Identifier] = Field(default_factory=list, max_length=32)
    conflicts: list[Identifier] = Field(default_factory=list, max_length=32)
    networks: list[Network] = Field(default_factory=list, max_length=2)
    volumes: list[Identifier] = Field(default_factory=list, max_length=16)
    endpoints: list[Endpoint] = Field(default_factory=list, max_length=16)

    @model_validator(mode="after")
    def validate_service(self):
        for items in (self.requires, self.conflicts, self.networks, self.volumes):
            if len(items) != len(set(items)):
                raise ValueError("Duplicate service entry")
        if self.id in self.conflicts or self.id in self.requires:
            raise ValueError("Invalid service reference")
        if self.status != "pending" and (not self.adapter_id or not self.networks):
            raise ValueError("Available service requires an adapter and a network")
        if self.status == "pending" and (self.adapter_id or self.networks or self.volumes or self.endpoints):
            raise ValueError("Pending entries must omit planned resources")
        return self


class Catalog(Contract):
    schema_version: Literal[1]
    catalog_version: Version
    services: list[Service] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def validate_graph(self):
        services = {service.id for service in self.services}
        if len(services) != len(self.services):
            raise ValueError("Duplicate service ID")
        for service in self.services:
            if (set(service.requires) | set(service.conflicts)) - services:
                raise ValueError("Unknown catalog reference")
        for names in ([ep.id for service in self.services for ep in service.endpoints],
                      [volume for service in self.services for volume in service.volumes]):
            if len(names) != len(set(names)):
                raise ValueError("Duplicate endpoint or volume ID")
        # Detect cycles at the catalog boundary, even in inactive entries.
        TopologicalSorter({service.id: service.requires for service in self.services}).prepare()
        return self


class ServiceSelection(Contract):
    service_ids: list[Identifier] = Field(min_length=1, max_length=32)
    publish_endpoint_ids: list[Identifier] = Field(default_factory=list, max_length=64)


class PlanRequest(ServiceSelection):
    catalog_version: Version


class PortableConfiguration(ServiceSelection):
    schema_version: Annotated[int, Field(ge=1, le=1)]


class Binding(Contract):
    endpoint_id: Identifier
    service_id: Identifier
    protocol: Literal["tcp"] = "tcp"
    host_address: Literal["127.0.0.1"] = LOOPBACK
    host_port: int
    container_port: int


class Plan(Contract):
    schema_version: Literal[1] = 1
    catalog_version: Version
    catalog_digest: str
    requested_service_ids: list[Identifier]
    services: list[Service]
    bindings: list[Binding]


class Preview(Plan):
    plan_digest: str


class PlanningError(ValueError):
    def __init__(self, code: str, message: str, *, subject: str | None = None, status: int = 422):
        super().__init__(message)
        self.code = code
        self.subject = subject
        self.status = status

    def detail(self):
        return {"code": self.code, "message": str(self), "subject": self.subject}


def unique_object(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return values


def read_catalog() -> Catalog:
    with CATALOG_PATH.open("rb") as source:
        raw = source.read(65537)
    if len(raw) > 65536:
        raise ValueError("Catalog size limit")
    return Catalog.model_validate(json.loads(raw, object_pairs_hook=unique_object))


def digest(value: BaseModel) -> str:
    data = json.dumps(value.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def port_available(port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            listener.bind((LOOPBACK, port))
    except OSError as exc:
        unavailable = {errno.EADDRINUSE, errno.EACCES,
                       getattr(errno, "WSAEADDRINUSE", 10048), getattr(errno, "WSAEACCES", 10013)}
        if exc.errno in unavailable:
            return False
        raise
    return True


def resolve_plan(catalog: Catalog, request: PlanRequest, *,
                 available: Callable[[int], bool], reserved_ports: Collection[int] = ()) -> Preview:
    if request.catalog_version != catalog.catalog_version:
        raise PlanningError("catalog_changed", "Reload the Free Lab catalog and review the selection.",
                            status=409)
    if len(request.service_ids) != len(set(request.service_ids)):
        raise PlanningError("duplicate_service", "Select each service once.")
    if len(request.publish_endpoint_ids) != len(set(request.publish_endpoint_ids)):
        raise PlanningError("duplicate_endpoint", "Select each published endpoint once.")

    by_id = {service.id: service for service in catalog.services}
    resolved: dict[str, Service] = {}

    def include(service_id: str):
        if service_id in resolved:
            return
        service = by_id.get(service_id)
        if service is None:
            raise PlanningError("unknown_service", "Select a service listed in the Free Lab catalog.",
                                subject=service_id)
        if service.status == "pending":
            raise PlanningError("adapter_pending", service.reason, subject=service_id)
        for dependency_id in sorted(service.requires):
            include(dependency_id)
        resolved[service_id] = service

    selected = sorted(request.service_ids)
    for service_id in selected:
        if service_id in by_id and by_id[service_id].status == "dependency":
            raise PlanningError("dependency_only", "Select the service that requires this dependency.",
                                subject=service_id)
        include(service_id)
    for service in resolved.values():
        conflict = sorted(set(service.conflicts).intersection(resolved))
        if conflict:
            raise PlanningError("service_conflict",
                                f"{service.name} conflicts with {resolved[conflict[0]].name}.",
                                subject=service.id, status=409)

    eligible = {endpoint.id: (service.id, endpoint.container_port)
                for service in resolved.values() for endpoint in service.endpoints
                if endpoint.scope == "loopback_optional"}
    for endpoint_id in sorted(request.publish_endpoint_ids):
        if endpoint_id not in eligible:
            raise PlanningError("endpoint_not_publishable",
                                "Select an approved loopback endpoint from the resolved services.",
                                subject=endpoint_id)

    bindings = []
    if request.publish_endpoint_ids:
        candidates = (port for port in PORTS if port not in reserved_ports and available(port))
        for endpoint_id in sorted(request.publish_endpoint_ids):
            host_port = next(candidates, None)
            if host_port is None:
                raise PlanningError("ports_exhausted", "No Free Lab loopback port remains available.",
                                    subject=endpoint_id, status=409)
            service_id, container_port = eligible[endpoint_id]
            bindings.append(Binding(endpoint_id=endpoint_id, service_id=service_id,
                                    host_port=host_port, container_port=container_port))

    plan = Plan(catalog_version=catalog.catalog_version, catalog_digest=digest(catalog),
                requested_service_ids=selected, services=list(resolved.values()), bindings=bindings)
    return Preview(**plan.model_dump(), plan_digest=digest(plan))


def check_saved_plan(plan: Preview, catalog: Catalog):
    if digest(catalog) == plan.catalog_digest:
        return
    changed = PlanningError("catalog_changed", "Review a plan from the current catalog.", status=409)
    selection = PlanRequest(
        catalog_version=catalog.catalog_version,
        service_ids=plan.requested_service_ids,
        publish_endpoint_ids=[binding.endpoint_id for binding in plan.bindings],
    )
    approved_ports = {binding.host_port for binding in plan.bindings}
    try:
        current = resolve_plan(catalog, selection, available=approved_ports.__contains__)
    except PlanningError:
        raise changed from None
    if current.services != plan.services or current.bindings != plan.bindings:
        raise changed


def catalog_or_unavailable() -> Catalog:
    try:
        return read_catalog()
    except (OSError, ValueError, RecursionError):
        raise HTTPException(503, "Free Lab catalog unavailable", headers=NO_STORE) from None


@router.get("/catalog", response_model=Catalog)
def get_catalog(request: Request, response: Response):
    origin = request.headers.get("origin")
    if origin is not None and origin not in ORIGINS:
        raise HTTPException(403, "Origin rejected", headers=NO_STORE)
    response.headers.update(NO_STORE)
    return catalog_or_unavailable()


async def read_request(request: Request, contract, *, invalid="Invalid Free Lab request"):
    content = bytearray()
    try:
        async for part in request.stream():
            if len(content) + len(part) > MAX_REQUEST_BYTES:
                raise HTTPException(413, "Free Lab request exceeds size limit", headers=NO_STORE)
            content.extend(part)
        return contract.model_validate(json.loads(content, object_pairs_hook=unique_object))
    except (ValueError, RecursionError, ClientDisconnect):
        raise HTTPException(422, invalid, headers=NO_STORE) from None


def preview_plan(selection: PlanRequest | PortableConfiguration) -> Preview:
    from dashboard.backend.free_lab_lifecycle import store

    try:
        catalog = catalog_or_unavailable()
        if isinstance(selection, PortableConfiguration):
            selection = PlanRequest(catalog_version=catalog.catalog_version, service_ids=selection.service_ids,
                                    publish_endpoint_ids=selection.publish_endpoint_ids)
        return resolve_plan(catalog, selection, available=port_available, reserved_ports=store.reserved_ports())
    except PlanningError as exc:
        raise HTTPException(exc.status, exc.detail(), headers=NO_STORE) from None
    except (OSError, ValueError, sqlite3.Error):
        raise HTTPException(503, "Free Lab port availability could not be checked", headers=NO_STORE) from None


@router.post("/preview", response_model=Preview)
async def preview(request: Request, response: Response):
    if not is_local_json_action(request, "preview-free-lab"):
        raise HTTPException(403, "Free Lab preview rejected", headers=NO_STORE)
    response.headers.update(NO_STORE)
    selection = await read_request(request, PlanRequest)
    return await run_in_threadpool(preview_plan, selection)


@router.post("/configurations/preview", response_model=Preview)
async def preview_configuration(request: Request, response: Response):
    if not is_local_json_action(request, "preview-free-lab"):
        raise HTTPException(403, "Free Lab preview rejected", headers=NO_STORE)
    response.headers.update(NO_STORE)
    selection = await read_request(request, PortableConfiguration, invalid="Invalid version 1 Free Lab configuration.")
    return await run_in_threadpool(preview_plan, selection)
