import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from dashboard.backend import free_lab, free_lab_lifecycle
from dashboard.backend.main import app

BASE = "/api/v1/free-lab"
HEADERS = {"Origin": "http://127.0.0.1:8090", "X-EAS-Action": "preview-free-lab"}
REQUEST = {"catalog_version": "1.1.0", "service_ids": ["gateway"]}


class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.catalog = free_lab.read_catalog()

    def resolve(self, *, services=None, publish=None, available=None, reserved=()):
        selection = free_lab.PlanRequest(
            catalog_version=self.catalog.catalog_version,
            service_ids=services if services is not None else ["gateway"],
            publish_endpoint_ids=publish if publish is not None else [],
        )
        return free_lab.resolve_plan(self.catalog, selection, available=available or (lambda port: True),
                                     reserved_ports=reserved)

    def assert_plan_error(self, code, **kwargs):
        with self.assertRaises(free_lab.PlanningError) as raised:
            self.resolve(**kwargs)
        self.assertEqual(raised.exception.code, code)
        return raised.exception

    def test_dependencies_and_digest_are_deterministic(self):
        hosted = ["gateway-tool-api"]
        left = self.resolve(services=["gateway", "registry"], publish=hosted)
        right = self.resolve(services=["registry", "gateway"], publish=hosted)
        self.assertEqual(left, right)
        self.assertEqual([service.id for service in left.services], ["keycloak", "opa", "registry", "gateway"])
        self.assertEqual(left.requested_service_ids, ["gateway", "registry"])
        self.assertEqual([volume for service in left.services for volume in service.volumes],
                         ["keycloak-data", "registry-data"])
        self.assertEqual(left.bindings[0].host_port, 18080)
        self.assertEqual(left.bindings[0].host_address, "127.0.0.1")
        self.assertEqual(left.bindings[0].protocol, "tcp")
        self.assertEqual(len(left.plan_digest), 64)
        altered = self.resolve(services=["gateway", "registry"], publish=hosted, reserved={18080})
        self.assertNotEqual(altered.plan_digest, left.plan_digest)

    def test_internal_only_plan_does_not_check_ports(self):
        preview = self.resolve(services=["opa"], available=lambda _: self.fail("unexpected port probe"))
        self.assertEqual(preview.bindings, [])
        self.assertEqual([service.id for service in preview.services], ["opa"])

    def test_port_conflict_and_exhaustion(self):
        checked = []
        def available(port):
            checked.append(port)
            return port != 18081

        preview = self.resolve(publish=["gateway-tool-api"], available=available, reserved={18080})
        self.assertEqual(checked, [18081, 18082])
        self.assertEqual(preview.bindings[0].host_port, 18082)
        exc = self.assert_plan_error("ports_exhausted", publish=["gateway-tool-api"], reserved=set(free_lab.PORTS))
        self.assertEqual(exc.status, 409)

    def test_unavailable_service_duplicate_and_disallowed_publication(self):
        for code, options in (
            ("unknown_service", {"services": ["unlisted"]}),
            ("adapter_pending", {"services": ["spire-agent"]}),
            ("adapter_pending", {"services": ["openbao"]}),
            ("duplicate_service", {"services": ["gateway", "gateway"]}),
            ("dependency_only", {"services": ["experiment-access"]}),
            ("duplicate_endpoint", {"publish": ["gateway-tool-api", "gateway-tool-api"]}),
            ("endpoint_not_publishable", {"publish": ["registry-api"]}),
            ("endpoint_not_publishable", {"services": ["opa"], "publish": ["gateway-tool-api"]}),
            ("endpoint_not_publishable", {"services": ["experiment"], "publish": ["experiment-read-api"]}),
        ):
            with self.subTest(code=code, options=options):
                self.assert_plan_error(code, **options)

    def test_catalog_graph_rejects_cycles_dangling_dependencies_and_duplicate_endpoints(self):
        catalog = self.catalog.model_dump()
        gateway, keycloak = catalog["services"][:2]
        keycloak["requires"] = ["gateway"]
        with self.assertRaises(ValidationError):
            free_lab.Catalog.model_validate(catalog)
        keycloak["requires"] = ["not-declared"]
        with self.assertRaisesRegex(ValidationError, "Unknown catalog reference"):
            free_lab.Catalog.model_validate(catalog)
        keycloak["requires"] = []
        keycloak["endpoints"] = gateway["endpoints"]
        with self.assertRaisesRegex(ValidationError, "Duplicate endpoint"):
            free_lab.Catalog.model_validate(catalog)

    def test_service_conflicts_and_ineligible_dependencies(self):
        catalog = self.catalog.model_dump()
        registry = next(row for row in catalog["services"] if row["id"] == "registry")
        registry["conflicts"] = ["opa"]
        self.catalog = free_lab.Catalog.model_validate(catalog)
        self.assert_plan_error("service_conflict", services=["gateway"])

        registry["conflicts"] = []
        registry["requires"] = ["openbao"]
        self.catalog = free_lab.Catalog.model_validate(catalog)
        exc = self.assert_plan_error("adapter_pending", services=["gateway"])
        self.assertEqual(exc.subject, "openbao")

    def test_experiment_is_optional_and_includes_its_relay(self):
        self.assertEqual([service.id for service in self.resolve(services=["registry"]).services], ["registry"])
        plan = self.resolve(services=["registry", "experiment"])
        self.assertEqual([service.id for service in plan.services], ["experiment-access", "experiment", "registry"])
        self.assertEqual(plan.requested_service_ids, ["experiment", "registry"])
        self.assertEqual(plan.bindings, [])

    def test_pre_upgrade_saved_plan_can_apply_when_its_scope_matches(self):
        catalog = self.catalog
        legacy = catalog.model_copy(update={
            "catalog_version": "1.0.0",
            "services": [row for row in catalog.services if not row.id.startswith("experiment")],
        })
        selection = free_lab.PlanRequest(catalog_version=legacy.catalog_version, service_ids=["gateway"],
                                         publish_endpoint_ids=["gateway-tool-api"])
        plan = free_lab.resolve_plan(legacy, selection, available=lambda port: port == 18082)
        free_lab.check_saved_plan(plan, catalog)
        self.assertEqual(plan.catalog_version, "1.0.0")
        self.assertEqual(plan.bindings[0].host_port, 18082)
        edited = catalog.model_dump()
        edited["services"][0]["networks"] = ["control"]
        with self.assertRaisesRegex(free_lab.PlanningError, "current catalog"):
            free_lab.check_saved_plan(plan, free_lab.Catalog.model_validate(edited))


class CatalogApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_catalog_and_preview_are_read_only(self):
        catalog = self.client.get(BASE + "/catalog")
        self.assertEqual(catalog.status_code, 200)
        self.assertEqual(catalog.headers["cache-control"], "no-store")
        self.assertEqual(len(catalog.json()["services"]), 11)
        self.assertEqual(sum(row["status"] == "pending" for row in catalog.json()["services"]), 5)
        with patch("subprocess.Popen", side_effect=AssertionError("unexpected subprocess")):
            response = self.client.post(BASE + "/preview", json=REQUEST, headers=HEADERS)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json()["bindings"], [])
        self.assertEqual(self.client.post(BASE + "/apply", json=REQUEST, headers=HEADERS).status_code, 404)

    def test_local_origin_host_and_content_type(self):
        endpoint = BASE + "/preview"
        foreign = {"Origin": "https://untrusted.example", "X-EAS-Action": "preview-free-lab"}
        self.assertEqual(self.client.get(BASE + "/catalog", headers=foreign).status_code, 403)
        self.assertEqual(self.client.post(endpoint, json=REQUEST, headers=foreign).status_code, 403)
        self.assertEqual(self.client.post(endpoint, json=REQUEST).status_code, 403)
        self.assertEqual(self.client.post(endpoint, json=REQUEST, headers={**HEADERS, "Host": "evil.test"}).status_code,
                         400)
        self.assertEqual(self.client.post(endpoint, content=json.dumps(REQUEST), headers=HEADERS).status_code, 403)

    def test_rejects_extra_fields_malformed_json_and_overlarge_body(self):
        endpoint = BASE + "/preview"
        for fields in ({"image": "an-image"}, {"publish_endpoint_ids": [8001]}, {"service_ids": ["http://example.com"]},
                       {"service_ids": []}, {"catalog_version": 1}, {"host_port": 18100}, {"mounts": []}):
            with self.subTest(fields=fields):
                response = self.client.post(endpoint, json={**REQUEST, **fields}, headers=HEADERS)
                self.assertEqual(response.status_code, 422)
        json_headers = {**HEADERS, "Content-Type": "application/json"}
        duplicate = '{"catalog_version":"1.1.0","service_ids":["registry"],"service_ids":["opa"]}'
        self.assertEqual(self.client.post(endpoint, content=duplicate, headers=json_headers).status_code, 422)
        self.assertEqual(self.client.post(endpoint, content=" " * (free_lab.MAX_REQUEST_BYTES + 1),
                                          headers=json_headers).status_code, 413)

    def test_version_mismatch_and_diagnostics(self):
        endpoint = BASE + "/preview"
        for edits, status, code in (
            ({"catalog_version": "0.0.0"}, 409, "catalog_changed"),
            ({"service_ids": ["bifrost"]}, 422, "adapter_pending"),
            ({"service_ids": ["mystery"]}, 422, "unknown_service"),
            ({"publish_endpoint_ids": ["opa-policy-api"]}, 422, "endpoint_not_publishable"),
        ):
            with self.subTest(code=code):
                response = self.client.post(endpoint, json={**REQUEST, **edits}, headers=HEADERS)
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.json()["detail"]["code"], code)

    def test_invalid_catalog_fails_closed(self):
        with patch.object(free_lab, "read_catalog", side_effect=ValueError("internal catalog diagnostics")):
            response = self.client.post(BASE + "/preview", json=REQUEST, headers=HEADERS)
            catalog = self.client.get(BASE + "/catalog")
        for result in (response, catalog):
            self.assertEqual(result.status_code, 503)
            self.assertEqual(result.json(), {"detail": "Free Lab catalog unavailable"})

    def test_preview_skips_a_real_bound_port(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as held:
            for port in free_lab.PORTS:
                try:
                    held.bind((free_lab.LOOPBACK, port))
                    break
                except OSError:
                    continue
            else:
                self.skipTest("No available fixture port")
            self.assertFalse(free_lab.port_available(port))
            response = self.client.post(BASE + "/preview", headers=HEADERS,
                                        json={**REQUEST, "publish_endpoint_ids": ["gateway-tool-api"]})
            self.assertEqual(response.status_code, 200)
            binding = response.json()["bindings"][0]
            self.assertNotEqual(binding["host_port"], port)
            self.assertIn(binding["host_port"], free_lab.PORTS)


class PortableConfigurationTests(unittest.TestCase):
    endpoint = BASE + "/configurations/preview"
    configuration = {"schema_version": 1, "service_ids": ["gateway"],
                     "publish_endpoint_ids": ["gateway-tool-api"]}

    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_import_resolves_current_services_and_reallocates_ports_without_saving(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder) / "data"
            store = free_lab_lifecycle.Store(data)
            with (patch.object(free_lab_lifecycle, "store", store),
                  patch.object(store, "reserved_ports", return_value={18080}),
                  patch.object(free_lab, "port_available", return_value=True),
                  patch("subprocess.Popen", side_effect=AssertionError("unexpected subprocess"))):
                response = self.client.post(self.endpoint, headers=HEADERS, json=self.configuration)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.headers["cache-control"], "no-store")
                preview = response.json()
                self.assertEqual(preview["catalog_version"], free_lab.read_catalog().catalog_version)
                self.assertEqual(preview["requested_service_ids"], ["gateway"])
                self.assertEqual([row["id"] for row in preview["services"]], ["keycloak", "opa", "registry", "gateway"])
                self.assertEqual(preview["bindings"][0]["host_port"], 18081)
                self.assertEqual(preview["bindings"][0]["host_address"], "127.0.0.1")
            self.assertFalse(data.exists())

    def test_import_rejects_unsafe_fields_versions_unavailable_services_and_duplicates(self):
        for edits in (
            {"schema_version": 2}, {"schema_version": True}, {"image": "unapproved"},
            {"mounts": ["/workspace"]}, {"catalog_version": "1.0.0"},
            {"command": ["sh"]}, {"credentials": "fixture-secret"}, {"host_port": 18080},
            {"service_ids": ["registry", "registry"]}, {"service_ids": ["unknown"]},
            {"service_ids": ["spire-agent"]}, {"service_ids": ["experiment-access"]},
            {"publish_endpoint_ids": ["registry-api"]},
        ):
            with self.subTest(edits=edits):
                response = self.client.post(self.endpoint, headers=HEADERS, json={**self.configuration, **edits})
                self.assertEqual(response.status_code, 422, response.text)
                self.assertNotIn("fixture-secret", response.text)
        raw = '{"schema_version":1,"service_ids":["registry"],"service_ids":["gateway"]}'
        headers = {**HEADERS, "Content-Type": "application/json"}
        self.assertEqual(self.client.post(self.endpoint, headers=headers, content=raw).status_code, 422)
        self.assertEqual(self.client.post(self.endpoint, headers=headers, content="{").status_code, 422)
        self.assertEqual(self.client.post(self.endpoint, headers=headers,
                                          content=" " * (free_lab.MAX_REQUEST_BYTES + 1)).status_code, 413)

    def test_import_uses_the_local_write_boundary(self):
        for headers in ({}, {**HEADERS, "Origin": "https://example.test"},
                        {**HEADERS, "X-EAS-Action": "manage-free-lab"}):
            with self.subTest(headers=headers):
                result = self.client.post(self.endpoint, headers=headers, json=self.configuration)
                self.assertEqual(result.status_code, 403)
