import json
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import httpx

from tools import run_openbao_lab as lab


class OpenBaoExerciseTests(unittest.TestCase):
    def test_provisions_only_one_read_policy_and_revokes_the_same_scoped_token(self):
        scoped_reads = []
        revoked = False

        def request(req):
            nonlocal revoked
            path, method = req.url.path, req.method
            token = req.headers["X-Vault-Token"]
            if method == "GET":
                if token == "scoped-fixture":
                    scoped_reads.append((path, revoked))
                    if path == lab.RESTRICTED or revoked:
                        return httpx.Response(403)
                else:
                    self.assertEqual(token, "root-fixture")
                return httpx.Response(200, json={"data": {"data": lab.FIXTURE}})
            self.assertEqual(token, "root-fixture")
            payload = json.loads(req.content)
            if path == "/v1/auth/token/create":
                self.assertEqual(payload, {"policies": ["agent-read"], "ttl": "10m", "renewable": False,
                                           "no_default_policy": True})
                return httpx.Response(200, json={"auth": {
                    "client_token": "scoped-fixture", "accessor": "accessor-fixture",
                    "policies": ["agent-read"], "renewable": False, "lease_duration": 600,
                }})
            if path == "/v1/auth/token/revoke-accessor":
                self.assertEqual(payload, {"accessor": "accessor-fixture"})
                revoked = True
                return httpx.Response(204)
            if path == "/v1/sys/policies/acl/agent-read":
                self.assertEqual(payload, {"policy": 'path "lab/data/allowed" { capabilities = ["read"] }'})
                return httpx.Response(204)
            if path == "/v1/sys/mounts/lab":
                self.assertEqual(payload, {"type": "kv", "options": {"version": "2"}})
                return httpx.Response(204)
            self.assertIn(path, (lab.ALLOWED, lab.RESTRICTED))
            self.assertEqual(payload, {"data": lab.FIXTURE})
            return httpx.Response(200)

        with httpx.Client(base_url="http://127.0.0.1", transport=httpx.MockTransport(request)) as client:
            results = lab.exercise(client, "root-fixture")
        self.assertEqual([actual for _, _, actual in results], [200, 403, 403])
        self.assertEqual(scoped_reads, [(lab.ALLOWED, False), (lab.RESTRICTED, False), (lab.ALLOWED, True)])

    def test_rejects_nonloopback_empty_and_ambiguous_bindings(self):
        self.assertEqual(lab.loopback_url("127.0.0.1:49152"), "http://127.0.0.1:49152")
        for binding in ("0.0.0.0:49152", "127.0.0.1:0", "127.0.0.1:70000",
                        "127.0.0.1:49152\n127.0.0.1:49153", ""):
            with self.subTest(binding=binding), self.assertRaises(lab.LabError):
                lab.loopback_url(binding)


class OpenBaoLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.engine = Mock(identity=SimpleNamespace(context="local"), env={})
        self.actions = []
        self.engine._run.side_effect = self.docker
        engine_patch = patch.object(lab, "Engine", return_value=self.engine)
        engine_patch.start()
        self.addCleanup(engine_patch.stop)

    def docker(self, *args, **options):
        if args[0] == "info":
            return "28.0.1"
        if args[0] == "compose":
            self.actions.append(args)
            if "up" in args or "down" in args:
                self.assertFalse(options["capture"])
            if "port" in args:
                return "127.0.0.1:49655"
        return ""

    @patch.object(lab, "wait_ready")
    @patch.object(lab, "exercise", return_value=[("Allowed read", 200, 200)])
    def test_one_random_project_is_launched_and_cleaned_without_printing_credentials(self, exercise, _):
        with patch("builtins.print") as console:
            self.assertEqual(lab.run(), 0)
        start, down = self.actions[1], self.actions[-1]
        self.assertIn("up", start)
        self.assertIn("down", down)
        self.assertEqual(start[:5], down[:5])
        self.assertRegex(start[2], r"^ar-openbao-[a-f0-9]{32}$")
        token = self.engine.env["EAS_OPENBAO_DEV_ROOT_TOKEN"]
        self.assertEqual(self.engine.env["EAS_OPENBAO_HOST_PORT"], "0")
        self.assertEqual(exercise.call_args.args[1], token)
        self.assertNotIn(token, str(console.call_args_list))
        self.assertNotIn(token, str(self.engine._run.call_args_list))

    def test_partial_compose_start_failure_attempts_exact_project_cleanup(self):
        def fail_start(*args, **options):
            result = self.docker(*args, **options)
            if args[0] == "compose" and "up" in args:
                raise subprocess.CalledProcessError(1, args)
            return result

        self.engine._run.side_effect = fail_start
        with patch("builtins.print"), self.assertRaisesRegex(lab.LabError, "failed to start"):
            lab.run()
        start, down = self.actions[1], self.actions[-1]
        self.assertIn("down", down)
        self.assertEqual(start[:5], down[:5])
