import json
import unittest
from unittest.mock import patch

from dashboard.backend.model_management_contract import (
    DesiredSelection, MAX_REVISION, MAX_SELECTION_BYTES, SelectionEdit,
    SelectionError, offline_selection, parse_edit, selection_summary,
)


class ModelManagementContractTests(unittest.TestCase):
    def document(self, **changes):
        return json.dumps({
            "schema_version": 1, "scope_id": "alpha", "expected_revision": 0,
            "gateway": "none", "upstream": None, "opt_in": False,
        } | changes).encode()

    def parse(self, **changes):
        return parse_edit(self.document(**changes), expected_scope="alpha")

    def test_default_is_disabled_intent_not_observed_absence(self):
        desired = offline_selection("alpha")
        self.assertEqual(self.parse().desired, desired)
        self.assertEqual(selection_summary(desired), {
            "schema_version": 1, "gateway": "none", "upstream": None,
            "opt_in": False, "state_kind": "desired_only",
            "runtime_qualification": "not_assessed",
        })

    def test_explicit_synthetic_choices_are_independent_and_inert(self):
        with patch("socket.socket") as network, patch("subprocess.Popen") as process, \
                patch("sqlite3.connect") as storage:
            for gateway in ("litellm", "bifrost"):
                with self.subTest(gateway=gateway):
                    edit = self.parse(gateway=gateway, upstream="synthetic", opt_in=True)
                    self.assertEqual(edit.desired.gateway, gateway)
                    self.assertEqual(selection_summary(edit.desired)["runtime_qualification"],
                                     "not_assessed")
            for effect in (network, process, storage):
                effect.assert_not_called()

    def test_no_implicit_enablement_or_contradictory_choices(self):
        for changes in (
            dict(gateway="litellm"), dict(gateway="bifrost", upstream="synthetic"),
            dict(opt_in=True), dict(upstream="synthetic"),
            dict(gateway="litellm", upstream="synthetic", opt_in=1),
            dict(gateway="bifrost", upstream=None, opt_in=True),
            dict(gateway="unknown", upstream="synthetic", opt_in=True),
            dict(gateway=["litellm"], upstream="synthetic", opt_in=True),
        ):
            with self.subTest(changes=changes), self.assertRaises(SelectionError):
                self.parse(**changes)

    def test_real_profiles_and_arbitrary_fields_denied(self):
        for gateway in ("litellm", "bifrost"):
            for upstream in ("commercial", "self_hosted", "commercial_cohere_canary",
                             "general_diy_vllm", "offline_synthetic"):
                with self.subTest(gateway=gateway, upstream=upstream), self.assertRaises(SelectionError):
                    self.parse(gateway=gateway, upstream=upstream, opt_in=True)
        for field in ("endpoint", "credential_ref", "api_key", "routes", "generation",
                      "root", "daemon", "command", "compose", "runtime_qualification"):
            with self.subTest(field=field), self.assertRaisesRegex(
                    SelectionError, "^invalid_selection_document$"):
                self.parse(**{field: "PRIVATE-SENTINEL"})

    def test_scope_is_independently_bound(self):
        with self.assertRaisesRegex(SelectionError, "^scope_conflict$"):
            parse_edit(self.document(), expected_scope="beta")
        other = parse_edit(self.document(scope_id="beta"), expected_scope="beta")
        self.assertNotEqual(other.desired, self.parse().desired)
        for scope in (None, "", "../alpha", "Alpha", "a"*65, "a\n"):
            with self.subTest(scope=scope), self.assertRaises(SelectionError):
                parse_edit(self.document(), expected_scope=scope)
            with self.assertRaises(SelectionError):
                offline_selection(scope)

    def test_revision_is_strict_bounded_precondition(self):
        for revision in (0, MAX_REVISION):
            self.assertEqual(self.parse(expected_revision=revision).expected_revision, revision)
        for revision in (True, -1, MAX_REVISION+1, 1.0, "1", None, []):
            with self.subTest(revision=revision), self.assertRaises(SelectionError):
                self.parse(expected_revision=revision)

    def test_closed_json_and_size(self):
        valid = self.document()
        for raw in (b"", b"[]", b"null", b"\xff", valid + b" trailing",
                    b" " * (MAX_SELECTION_BYTES+1),
                    valid.replace(b'"schema_version": 1', b'"schema_version": true'),
                    valid.replace(b'"schema_version": 1', b'"schema_version": 2'),
                    valid.replace(b'"schema_version": 1', b'"schema_version": 1, "schema_version": 1'),
                    valid.replace(b'"expected_revision": 0', b'"expected_revision": NaN'),
                    valid.replace(b', "opt_in": false', b''),
                    b"[" * 1100 + b"]" * 1100, valid.decode()):
            with self.subTest(raw_type=type(raw)), self.assertRaisesRegex(
                    SelectionError, "^invalid_selection_document$"):
                parse_edit(raw, expected_scope="alpha")

    def test_direct_construction_validates_and_projection_excludes_scope(self):
        with self.assertRaises(SelectionError):
            DesiredSelection("alpha", "none", "synthetic", False)
        with self.assertRaises(SelectionError):
            SelectionEdit(True, offline_selection("alpha"))
        with self.assertRaises(SelectionError):
            selection_summary({"gateway": "none"})
        edit = parse_edit(self.document(scope_id="private-sentinel"),
                          expected_scope="private-sentinel")
        for output in (repr(edit), repr(edit.desired), json.dumps(selection_summary(edit.desired))):
            self.assertNotIn("private-sentinel", output)
        with self.assertRaises(SelectionError) as ctx:
            parse_edit(self.document(gateway="PRIVATE-SENTINEL"), expected_scope="alpha")
        self.assertNotIn("PRIVATE-SENTINEL", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
