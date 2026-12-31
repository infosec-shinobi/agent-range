"""H05b1 controlled registry/daemon observation without Docker or model calls."""
from contextlib import closing, redirect_stdout
from datetime import datetime, timezone
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard.backend.bifrost_model_profile import BifrostModelProfile
from dashboard.backend.model_profile import ModelProfile
from dashboard.backend.model_management_store import OwnerSelectionStore
from dashboard.backend.test_model_gateway_contract import GEN, config
from tools import manage_model_deployment as d
from tools import observe_model_deployment as observe
from tools.test_manage_model_binding import _edit
from tools.test_manage_model_deployment import FakeEngine


class ScopedEngine(FakeEngine):
    """Honor the two existing project filters; do not return unrelated containers."""
    def _run(self, *args, **kwargs):
        if args[:2] == ("container", "ls"):
            self.calls.append((args, kwargs))
            field, value = args[args.index("--filter")+1].split("=", 1)
            if field == "label":
                key, label = value.split("=", 1)
                return "\n".join(cid for cid, row in self.containers.items()
                                 if row["Config"]["Labels"].get(key) == label)
            if field == "name":
                return "\n".join(cid for cid, row in self.containers.items() if value in row["Name"])
            raise AssertionError("unexpected filter")
        return super()._run(*args, **kwargs)


class PlatformTests(unittest.TestCase):
    def test_unsupported_platform_no_registry_or_engine(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/"registry"
            with patch("tools.manage_model_deployment.os.name", "nt"):
                result = observe.capture(root, scope="lab-one",
                                         engine_factory=lambda: self.fail("engine called")).summary()
            self.assertEqual(result["registration"], "unavailable")
            self.assertFalse(root.exists())


@unittest.skipUnless(os.name == "posix" and getattr(os, "getuid", lambda: 0)() != 0
                     and getattr(os, "getgid", lambda: 0)() != 0,
                     "private nonroot POSIX deployment required")
class ObservationTests(unittest.TestCase):
    def setUp(self):
        self.parent = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.registry = d.Registry(self.parent/"registry")
        self.registry.initialize()
        self.engine = ScopedEngine()

    def register(self, provider="litellm", scope="lab-one"):
        cls = ModelProfile if provider == "litellm" else BifrostModelProfile
        profile = cls.initialize(self.parent/scope, scope)
        cfg = profile.stage_sealed(json.dumps(config(provider) | {"scope_id":scope}).encode())
        profile.approve(scope, GEN)
        self.registry.register(self.engine, profile._root, scope, GEN, provider=provider)
        return profile, cfg

    def sample(self, scope="lab-one", **kwargs):
        return observe.capture(self.registry.path, scope=scope,
                               engine_factory=lambda: self.engine, **kwargs)

    def start(self, provider="litellm", scope="lab-one"):
        self.registry.start(self.engine, scope, GEN, provider=provider)

    def role(self, role):
        return next(x for x in self.engine.containers.values() if x["Config"]["Labels"][d.SERVICE] == role)

    def row(self, scope="lab-one"):
        with self.registry.locked() as db:
            return self.registry._row(db, scope)

    def assert_unknown(self, result):
        self.assertTrue(all(x == {"deployment":"unknown", "container_health":"unknown"}
                            for x in result["inventory"]["services"].values()))
        self.assertTrue(all(x == "unknown" for x in result["inventory"]["networks"].values()))

    def test_unregistered_unavailable_and_invalid_scope_no_engine(self):
        def denied():
            self.fail("unexpected daemon query")
        empty = observe.capture(self.registry.path, scope="lab-one", engine_factory=denied).summary()
        self.assertEqual((empty["registration"], empty["inventory"]["result"]),
                         ("unregistered", "not_registered"))
        self.assert_unknown(empty)
        missing = observe.capture(self.parent/"missing", scope="lab-one", engine_factory=denied).summary()
        self.assertEqual((missing["registration"], missing["inventory"]["result"]),
                         ("unavailable", "unavailable"))
        self.assert_unknown(missing)
        self.registry.db.write_bytes(b"not sqlite")
        bad = observe.capture(self.registry.path, scope="lab-one", engine_factory=denied).summary()
        self.assertEqual(bad["registration"], "unavailable")
        with self.assertRaises(ValueError):
            observe.capture(self.registry.path, scope="../escape", engine_factory=denied)

    def test_both_providers_empty_then_running_closed_projection(self):
        for provider, scope in (("litellm", "lab-one"), ("bifrost", "lab-two")):
            profile, _ = self.register(provider, scope)
            empty = self.sample(scope).summary()
            self.assertEqual((empty["registration"],empty["lease"],empty["inventory"]["coverage"]),
                             ("registered","unreserved","empty"))
            self.assertTrue(all(x["deployment"] == "absent" for x in empty["inventory"]["services"].values()))
            self.start(provider, scope)
            private = self.row(scope)
            paths = [self.registry.db, profile._authority/"model-approvals.sqlite",
                     *[p for p in profile._bundles.rglob("*") if p.is_file()]]
            before = {p:p.read_bytes() for p in paths}
            calls = len(self.engine.calls)
            with patch("socket.socket", side_effect=AssertionError("network forbidden")), \
                    patch("subprocess.Popen", side_effect=AssertionError("process forbidden")):
                snap = self.sample(scope)
                result = snap.summary()
            self.assertEqual(snap.identity.generation, GEN)
            self.assertEqual(snap.identity.lease, private["lease"])
            self.assertEqual(set(dict(snap.container_ids).values()), set(self.engine.containers))
            self.assertEqual(set(dict(snap.network_ids).values()), set(self.engine.networks))
            self.assertEqual(result["gateway"], provider)
            self.assertEqual(result["lease"], "reserved")
            self.assertEqual(result["inventory"]["coverage"], "complete")
            self.assertEqual(result["inventory"]["result"], "observed")
            self.assertEqual(set(result), {"schema_version","state_kind","registration","gateway",
                                            "lease","inventory","runtime_qualification","control_effectiveness"})
            self.assertEqual(result["runtime_qualification"], "not_assessed")
            self.assertEqual(result["control_effectiveness"], "not_assessed")
            self.assertTrue(all(x == {"deployment":"running","container_health":"healthy"}
                                for x in result["inventory"]["services"].values()))
            text = json.dumps(result) + repr(snap) + repr(snap.identity)
            for secret in (scope, GEN, private["root"], private["daemon"], private["project"],
                           private["binding"], private["lease"], *self.engine.containers,
                           *self.engine.networks,
                           (profile._path(scope, GEN)/"gateway/gateway.key").read_text()):
                self.assertNotIn(secret, text)
            self.assertEqual(before, {p:p.read_bytes() for p in paths})
            self.assertTrue(all(a[0]=="info" or a[:2] in (("container","ls"),("network","ls"),
                                                          ("container","inspect"),("network","inspect"))
                                for a,_ in self.engine.calls[calls:]))
            self.registry.stop(self.engine,scope,GEN,provider=provider)

    def test_disabled_revoked_and_missing_authority_dont_hide_runtime(self):
        profile, cfg = self.register()
        selection = OwnerSelectionStore.initialize(self.parent/"desired", expected_scope="lab-one")
        selection.edit(_edit("lab-one", 0, "litellm"))
        self.start()
        selection.edit(_edit("lab-one", 1, "none"))
        profile.revoke_config(cfg)
        self.assertEqual(self.sample().summary()["inventory"]["coverage"], "complete")
        shutil.rmtree(profile._root)
        self.assertEqual(self.sample().summary()["inventory"]["services"]["model-gateway"],
                         {"deployment":"running","container_health":"healthy"})
        self.assertEqual(selection.read().desired.gateway, "none")

    def test_partial_stopped_unhealthy_and_network_only(self):
        self.register()
        self.start()
        self.role("model-gateway")["State"]["Health"]["Status"] = "unhealthy"
        self.role("model-ingress")["State"].update(Running=False, Status="exited")
        self.role("model-workload")["State"]["Health"]["Status"] = "starting"
        upstream = self.role("model-upstream")["Id"]
        del self.engine.containers[upstream]
        for net in self.engine.networks.values():
            net["Containers"].pop(upstream, None)
        result = self.sample().summary()["inventory"]
        self.assertEqual(result["coverage"], "partial")
        self.assertEqual(result["services"]["model-gateway"], {"deployment":"running","container_health":"unhealthy"})
        self.assertEqual(result["services"]["model-ingress"], {"deployment":"stopped","container_health":"unknown"})
        self.assertEqual(result["services"]["model-workload"]["container_health"], "starting")
        self.assertEqual(result["services"]["model-upstream"]["deployment"], "absent")
        self.engine.containers.clear()
        for net in self.engine.networks.values():
            net["Containers"].clear()
        result = self.sample().summary()
        self.assertEqual((result["lease"],result["inventory"]["coverage"]), ("reserved","partial"))
        self.engine.networks.clear()
        result = self.sample().summary()
        self.assertEqual((result["lease"],result["inventory"]["coverage"]), ("reserved","empty"))
        self.assertIsNotNone(self.row()["lease"])

    def test_daemon_label_mount_and_network_conflict_never_partial(self):
        self.register("bifrost")
        self.start("bifrost")
        changed = ScopedEngine()
        changed.identity.server_id = "foreign"
        result = observe.capture(self.registry.path,scope="lab-one",engine_factory=lambda: changed).summary()
        self.assertEqual(result["inventory"]["result"], "conflict")
        self.assert_unknown(result)
        gateway = self.role("model-gateway")
        for key, replacement in ((d.GEN,"b"*32), (d.LEASE,"c"*32), (d.PROVIDER,"litellm")):
            labels = gateway["Config"]["Labels"]
            original = labels[key]
            labels[key] = replacement
            result = self.sample().summary()
            self.assertEqual(result["inventory"]["result"], "conflict")
            self.assert_unknown(result)
            labels[key] = original
        original_mount = gateway["Mounts"][0]["Source"]
        gateway["Mounts"][0]["Source"] = "/private/foreign"
        result = self.sample().summary()
        self.assertEqual(result["inventory"]["result"], "conflict")
        self.assert_unknown(result)
        self.assertNotIn("/private/foreign",json.dumps(result))
        gateway["Mounts"][0]["Source"] = original_mount
        net = next(iter(self.engine.networks.values()))
        net["Containers"]["f"*64] = {}
        result = self.sample().summary()
        self.assertEqual(result["inventory"]["result"], "conflict")
        self.assert_unknown(result)

    def test_unavailable_bad_state_and_busy_registry(self):
        self.register()
        self.start()
        with patch.object(self.engine, "_run", side_effect=OSError("secret daemon error")):
            result = self.sample().summary()
            self.assertEqual(result["inventory"]["result"], "unavailable")
            self.assert_unknown(result)
            self.assertNotIn("secret",json.dumps(result))
        self.role("model-ingress")["State"]["Running"] = "true"
        result = self.sample().summary()
        self.assertEqual(result["inventory"]["result"], "unavailable")
        self.assert_unknown(result)
        with self.registry.locked():
            with patch.object(self.engine, "_run", side_effect=AssertionError("engine forbidden")):
                result = self.sample().summary()
        self.assertEqual(result["registration"], "unavailable")

    def test_same_daemon_neighbor_is_not_attributed(self):
        self.register(scope="lab-one")
        self.register("bifrost","lab-two")
        self.start()
        neighbor = self.sample("lab-two").summary()
        self.assertEqual(neighbor["gateway"], "bifrost")
        self.assertEqual(neighbor["inventory"]["coverage"], "empty")
        self.assertEqual(self.sample().summary()["inventory"]["coverage"], "complete")
        # A same-project name collision with wrong labels is not absence.
        item = self.role("model-ingress")
        item["Name"] = f'/{self.row("lab-two")["project"]}-model-ingress-1'
        neighbor = self.sample("lab-two").summary()
        self.assertEqual(neighbor["inventory"]["result"],"conflict")
        self.assert_unknown(neighbor)

    def test_freshness_covers_collection_duration_and_rereads(self):
        self.register()
        self.start()
        tick = [100.]
        wall = datetime(2026,12,30,21,tzinfo=timezone.utc)
        snap = self.sample(wall=lambda:wall, monotonic=lambda:tick[0])
        tick[0] = 129.9
        result = snap.summary(monotonic=lambda:tick[0])
        self.assertEqual(result["inventory"]["freshness"],"fresh")
        tick[0] = 130.
        stale = snap.summary(monotonic=lambda:tick[0])
        self.assertEqual(stale["inventory"]["result"],"stale")
        self.assertEqual(stale["inventory"]["checked_at"],wall.isoformat())
        self.assert_unknown(stale)
        # A slow capture has no fresh interval after completion.
        with patch.object(self.engine, "check_identity", side_effect=lambda: tick.__setitem__(0, tick[0]+16)):
            slow = self.sample(wall=lambda:wall,monotonic=lambda:tick[0])
        self.assertEqual(slow.summary(monotonic=lambda:tick[0])["inventory"]["result"],"stale")

    def test_cli_closed_and_explicit_engine_only_after_registered(self):
        args = ["--registry",str(self.registry.path),"--scope","lab-one"]
        with patch.object(observe,"_engine", side_effect=AssertionError("engine forbidden")), redirect_stdout(StringIO()) as out:
            self.assertEqual(observe.main(args),0)
        self.assertEqual(json.loads(out.getvalue())["registration"],"unregistered")
        self.register()
        self.start()
        with patch.object(observe,"_engine",return_value=self.engine), redirect_stdout(StringIO()) as out:
            self.assertEqual(observe.main(args),0)
        self.assertEqual(json.loads(out.getvalue())["inventory"]["coverage"],"complete")
        self.assertNotIn(str(self.parent),out.getvalue())
