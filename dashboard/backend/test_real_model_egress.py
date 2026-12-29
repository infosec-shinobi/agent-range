"""Actual protected SQLite review effects; native tokenizer doubles, no model/peer."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock, patch

from dashboard.backend import real_model_preflight as pf, real_model_vllm as vllm
from dashboard.backend import real_model_egress as eg
from dashboard.backend.model_approval import ApprovalError, ApprovalStore
from dashboard.backend.real_model_authority import RealApprovalStore, CommittedReservation, TrustedUsage
from dashboard.backend.real_model_commercial import CommercialAccountStore
from dashboard.backend.real_model_contract import TrustedInputBound, plan_reservation
from dashboard.backend.real_model_credentials import RealCredentialStore, CredentialError
from dashboard.backend.real_model_deployment import PrivateDeploymentStore
from dashboard.backend.real_model_destination import RealDestinationStore, DestinationError
from dashboard.backend.real_model_execution import ControlledRealModelExecutor
from dashboard.backend.real_model_meter import reviewed_meter_report
from dashboard.backend.real_model_protocol import MeterReport, ProtocolError, prepare_request, parse_response
from dashboard.backend.model_gateway_contract import TrustedAgent, RoutePolicyDecision
from dashboard.backend.test_real_model_commercial import TEST_CA
from dashboard.backend.test_real_model_contract import envelope, parse, payload
from dashboard.backend.test_real_model_destination import review_for
from dashboard.backend.test_real_model_preflight import intent, ARTIFACTS, CONFIG, TOKENIZER
from dashboard.backend.test_real_model_vllm import vendor_response, vllm_intent


class GeneralEgressTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.dbdir, self.secrets = self.root / "authority", self.root / "secrets"
        self.dbdir.mkdir(mode=0o700)
        self.secrets.mkdir(mode=0o700)
        ApprovalStore.initialize(self.dbdir)
        self.authority = RealApprovalStore(self.dbdir)
        self.authority.upgrade()
        self.authority.upgrade_reservations()
        self.authority.upgrade_reconciliation()
        self.credentials = RealCredentialStore(self.authority, self.secrets)
        self.credentials.upgrade()
        self.destinations = RealDestinationStore(self.authority)
        self.destinations.upgrade()
        self.executor = ControlledRealModelExecutor(self.authority, self.secrets)
        self.executor.upgrade()
        PrivateDeploymentStore(self.authority).upgrade()
        self.commercial = CommercialAccountStore(self.authority)
        self.commercial.upgrade()
        self.commercial.upgrade_execution()
        self.store = eg.GeneralEgressStore(self.authority)
        self.intent = intent()
        self.raw = payload(prompt="Owner-reviewed synthetic test А😀")
        self.auth = self.activate(self.intent)
        # Independently controlled native library/template doubles; hash checks
        # on exact fixture bytes still execute. No pinned actual native assets.
        self.ids = [23, 42, 71]
        tokenizer = Mock(truncation=None, padding=None)
        tokenizer.get_vocab_size.return_value = vllm.VOCAB_SIZE
        tokenizer.encode.side_effect = lambda text, *, add_special_tokens: Mock(
            ids=list(vllm.PRIVATE_CANARY_IDS) if text == "Hello" else self.ids)
        loader = Mock()
        loader.from_str.return_value = tokenizer
        env = Mock()
        env.return_value.from_string.return_value.render.side_effect = (
            lambda *, messages, add_generation_prompt, **kw: messages[0]["content"])
        self.runtime = patch.object(pf, "_runtime", return_value=(loader, object(), env))
        self.addCleanup(self.runtime.stop)
        self.runtime.start()
        self.artifacts = patch.object(vllm, "MODEL_ARTIFACTS", ARTIFACTS)
        self.artifacts.start()
        self.addCleanup(self.artifacts.stop)
        socket_patch = patch("socket.socket", side_effect=AssertionError("unexpected network"))
        self.sockets = socket_patch.start()
        self.addCleanup(socket_patch.stop)
        dns_patch = patch("socket.getaddrinfo", side_effect=AssertionError("unexpected DNS"))
        self.dns = dns_patch.start()
        self.addCleanup(dns_patch.stop)
        self.destination, self.deployment, self.consent = self.review_for(self.intent)

    def activate(self, selected, previous=None):
        self.authority.approve(selected, previous=previous)
        token = self.authority.issue(selected, "agent-one")
        self.authority.transition(selected, "agent-one", "draft", "active")
        self.authority.policy(selected, "agent-one", "chat", True)
        return "Bearer " + token

    def review_for(self, selected, *, raw=None, address="127.0.0.1", consent="c"*64,
                   classification="synthetic"):
        raw = raw if raw is not None else self.raw
        destination = review_for(selected, address, TEST_CA)
        prepared = prepare_request(selected, raw)
        report = pf.preflight(selected, raw, tokenizer_json=TOKENIZER, tokenizer_config=CONFIG).report
        now = int(time.time())
        deployment = eg.GeneralDeploymentReview(
            approval_binding=selected.binding, route_id="chat", destination_binding=destination.binding,
            leaf_der_sha256="1"*64, source_revision=vllm.VLLM_REVISION,
            model_revision=vllm.TINYLLAMA_REVISION, source_artifacts=vllm.SOURCE_ARTIFACTS,
            model_artifacts=vllm.MODEL_ARTIFACTS, config_review_sha256=vllm.GENERAL_DEPLOYMENT_CONFIG_REVIEW,
            runtime_artifact_sha256="2"*64, weights_inventory_sha256="3"*64,
            local_preflight_runtime_review_sha256="4"*64, provenance_review_sha256="5"*64,
            advisory_review_sha256="6"*64, effects_review_sha256="7"*64,
            credential_scope_review_sha256="8"*64, reviewed_at=now, expires_at=now+7200,
            owner_operated_zero_api_fee=True, allow_general_data=True,
            no_prompt_logging_or_retention=True, no_unapproved_egress=True)
        review = eg.GeneralEgressReview(
            approval_binding=selected.binding, route_id="chat", agent_id="agent-one",
            deployment_binding=deployment.binding, destination_binding=destination.binding,
            request_sha256=prepared.request_sha256, body_sha256=prepared.body_sha256,
            preflight_binding=eg.native_preflight_binding(report), classification=classification,
            classification_review_sha256="9"*64, data_owner_review_sha256="a"*64,
            consent_review_sha256=consent, wire_ceiling_bytes=16384,
            reviewed_at=now, expires_at=now+1800, no_sensitive_data=True, allow_one_request=True)
        return destination, deployment, review

    def register(self, **overrides):
        args = dict(intent=self.intent, destination=self.destination, raw=self.raw,
                    deployment=self.deployment, consent=self.consent, ca_pem=TEST_CA,
                    tokenizer_json=TOKENIZER, tokenizer_config=CONFIG)
        self.store.register(**(args | overrides))

    def rows(self, query, params=()):
        with closing(sqlite3.connect(self.dbdir / "model-approvals.sqlite")) as db:
            return db.execute(query, params).fetchall()

    def change(self, sql, params=()):
        with closing(sqlite3.connect(self.dbdir / "model-approvals.sqlite")) as db, db:
            db.execute(sql, params)

    def assert_empty(self):
        for name in ("real_general_egress_reviews", "real_destinations", "real_reservations"):
            self.assertEqual(self.rows("SELECT count(*) FROM "+name), [(0,)])
        self.assertEqual(list(self.secrets.iterdir()), [])
        self.sockets.assert_not_called()
        self.dns.assert_not_called()

    def test_explicit_migration_preserves_authority_and_prior_upgrades(self):
        self.assertEqual(self.rows("SELECT schema_version FROM version"), [(10,)])
        before = self.rows("SELECT * FROM approvals"), self.rows("SELECT * FROM identities")
        with self.assertRaisesRegex(ApprovalError, "authority_unavailable"):
            self.register()
        self.store.upgrade()
        self.store.upgrade()
        self.commercial.upgrade_execution()
        self.assertEqual(self.rows("SELECT schema_version FROM version"), [(11,)])
        self.assertEqual((self.rows("SELECT * FROM approvals"), self.rows("SELECT * FROM identities")), before)
        self.assert_empty()

    def test_atomic_review_real_ca_and_exact_private_binding_no_effect(self):
        self.store.upgrade()
        self.assertEqual(self.store.observe(self.intent, "chat").outcome, "review_not_confirmed")
        self.register()
        self.register()
        self.assertEqual(self.rows("SELECT binding FROM real_destinations"), [(self.destination.binding,)])
        self.assertEqual(self.rows("SELECT binding,approval_binding,deployment_binding,destination_binding,"
            "leaf_der_sha256,agent,request_sha256,body_sha256,preflight_binding,input_tokens,output_tokens,"
            "classification,wire_ceiling_bytes,consent_digest,active FROM real_general_egress_reviews"),
            [(self.consent.binding,self.intent.binding,self.deployment.binding,self.destination.binding,
              self.deployment.leaf_der_sha256,"agent-one",self.consent.request_sha256,self.consent.body_sha256,
              self.consent.preflight_binding,3,7,"synthetic",16384,self.consent.consent_review_sha256,1)])
        obs = self.store.observe(self.intent, "chat")
        self.assertEqual(eg.egress_evidence(obs), {"schema_version":1,"event":"general_diy_egress_review",
            "outcome":"review_active","budget_state":"not_assessed","dispatch_state":"not_assessed",
            "qualification":"not_assessed"})
        for marker in ("Owner-reviewed", self.consent.binding, self.deployment.binding, self.consent.body_sha256,
                       "127.0.0.1", self.consent.classification, self.auth):
            self.assertNotIn(marker, repr(obs)+json.dumps(eg.egress_evidence(obs)))
        self.assertEqual(self.rows("SELECT count(*) FROM real_reservations"), [(0,)])
        self.sockets.assert_not_called()
        self.dns.assert_not_called()

    def test_classification_missing_owner_or_explicit_no_sensitive_denied(self):
        self.store.upgrade()
        for c in (replace(self.consent, classification=x) for x in
                  ("secret", "confidential", "personal", "regulated", "unknown", "", None, True)):
            with self.subTest(c=c), self.assertRaises(eg.EgressReviewError):
                self.register(consent=c)
        for update in ({"no_sensitive_data":False}, {"allow_one_request":1},
                       {"data_owner_review_sha256":"0"*64}, {"classification_review_sha256":""},
                       {"consent_review_sha256":"x"*64}):
            with self.subTest(update=update), self.assertRaises(eg.EgressReviewError):
                self.register(consent=replace(self.consent, **update))
        self.assert_empty()

    def test_explicit_non_sensitive_internal_or_public_allowed_only_exact_request(self):
        self.store.upgrade()
        self.register(consent=replace(self.consent, classification="internal_non_sensitive"))
        self.assertEqual(self.rows("SELECT classification FROM real_general_egress_reviews"), [("internal_non_sensitive",)])
        with self.assertRaises(eg.EgressReviewError):
            self.register(consent=replace(self.consent, classification="public"))

    def test_native_artifact_recompute_rejects_forged_equal_count_or_wrong_raw(self):
        self.store.upgrade()
        for overrides in ({"tokenizer_json":TOKENIZER+b" "}, {"tokenizer_config":b""},
                          {"raw":self.raw+b" "}, {"raw":payload(prompt="different")},
                          {"consent":replace(self.consent, preflight_binding="e"*64)}):
            with self.subTest(overrides=list(overrides)), self.assertRaises(eg.EgressReviewError):
                self.register(**overrides)
        self.ids = [24,42,71]  # exact sequence drift, identical count
        with self.assertRaises(eg.EgressReviewError):
            self.register()
        self.assert_empty()

    def test_deployment_review_requires_exact_inventory_and_independent_controls(self):
        self.store.upgrade()
        for update in ({"model_revision":"0"*40}, {"source_artifacts":()},
                       {"model_artifacts":()}, {"config_review_sha256":vllm.PRIVATE_CONFIG_REVIEW},
                       {"local_preflight_runtime_review_sha256":"0"*64}, {"credential_scope_review_sha256":""},
                       {"no_prompt_logging_or_retention":False}, {"allow_general_data":False},
                       {"no_unapproved_egress":False}, {"owner_operated_zero_api_fee":1}):
            d = replace(self.deployment, **update)
            with self.subTest(update=update), self.assertRaises(eg.EgressReviewError):
                self.register(deployment=d, consent=replace(self.consent, deployment_binding=d.binding))
        self.assert_empty()

    def test_destination_allowlist_ca_and_special_address_checks(self):
        self.store.upgrade()
        for override in ({"destination":replace(self.destination,address="10.0.0.4")},
                         {"ca_pem":b"not the reviewed CA"},
                         {"deployment":replace(self.deployment,leaf_der_sha256="0"*64)}):
            with self.subTest(override=list(override)), self.assertRaises(eg.EgressReviewError):
                self.register(**override)
        other = intent("https://[fd00:ec2::254]/v1")
        destination, dep, consent = self.review_for(other,address="fd00:ec2::254")
        with self.assertRaises(eg.EgressReviewError):
            self.register(intent=other,destination=destination,deployment=dep,consent=consent)
        # A standalone destination routine must still refuse a valid general peer.
        with self.assertRaises(DestinationError):
            self.destinations.register(self.intent, self.destination, ca_pem=TEST_CA)
        self.assert_empty()

    def test_wrong_profiles_and_mixed_identifier_never_register(self):
        self.store.upgrade()
        for other in (vllm_intent(), intent(review_updates={"pricing_review_sha256":vllm.PRIVATE_PRICING_REVIEW})):
            with self.assertRaises(eg.EgressReviewError):
                self.register(intent=other, destination=review_for(other,"127.0.0.1",TEST_CA))
        self.assert_empty()

    def test_consent_freshness_within_deployment_wire_limit_and_agent(self):
        self.store.upgrade()
        now = self.consent.reviewed_at
        for update in ({"expires_at":now}, {"reviewed_at":now+100,"expires_at":now+200},
                       {"expires_at":now+3601}, {"reviewed_at":now-1},
                       {"wire_ceiling_bytes":16385}, {"wire_ceiling_bytes":1},
                       {"agent_id":"agent-two"}):
            with self.subTest(update=update), self.assertRaises(eg.EgressReviewError):
                self.register(consent=replace(self.consent, **update))
        self.assert_empty()

    def test_revocation_expiry_and_immutability(self):
        self.store.upgrade()
        self.register()
        with self.assertRaises(eg.EgressReviewError):
            self.register(consent=replace(self.consent, wire_ceiling_bytes=16000))
        with patch.object(eg,"_now",return_value=self.consent.expires_at):
            self.assertEqual(self.store.observe(self.intent,"chat").outcome,"review_not_confirmed")
            with self.assertRaises(eg.EgressReviewError):
                self.register()
            self.store.revoke(self.intent,"chat")
        with self.assertRaises(eg.EgressReviewError):
            self.register()
        self.assertEqual(self.rows("SELECT active FROM real_general_egress_reviews"),[(0,)])
        self.assertEqual(self.rows("SELECT count(*) FROM real_destinations"),[(1,)])

    def test_active_agent_policy_required_registration_and_observation(self):
        self.store.upgrade()
        self.authority.policy(self.intent,"agent-one","chat",False)
        with self.assertRaises(eg.EgressReviewError):
            self.register()
        self.authority.policy(self.intent,"agent-one","chat",True)
        self.authority.transition(self.intent,"agent-one","active","suspended")
        with self.assertRaises(eg.EgressReviewError):
            self.register()
        self.authority.transition(self.intent,"agent-one","suspended","active")
        self.register()
        self.authority.policy(self.intent,"agent-one","chat",False)
        self.assertEqual(self.store.observe(self.intent,"chat").outcome,"review_not_confirmed")
        self.authority.policy(self.intent,"agent-one","chat",True)
        self.change("UPDATE identities SET expires=?",(int(time.time())-1,))
        self.assertEqual(self.store.observe(self.intent,"chat").outcome,"review_not_confirmed")

    def test_scope_generation_and_single_consent_replay(self):
        self.store.upgrade()
        self.register()
        self.store.revoke(self.intent,"chat")
        second = replace(self.intent, config=replace(self.intent.config,scope_id="lab-two"))
        self.activate(second)
        dest, dep, consent = self.review_for(second)
        with self.assertRaises(eg.EgressReviewError):
            self.register(intent=second,destination=dest,deployment=dep,consent=consent)
        self.register(intent=second,destination=dest,deployment=dep,
                      consent=replace(consent,consent_review_sha256="d"*64))
        newer = replace(self.intent,config=replace(self.intent.config,generation="e"*32))
        self.activate(newer,previous=self.intent.config.generation)
        dest, dep, consent = self.review_for(newer)
        with self.assertRaises(eg.EgressReviewError):
            self.register(intent=newer,destination=dest,deployment=dep,consent=consent)
        self.assertEqual(self.store.observe(self.intent,"chat").outcome,"review_not_confirmed")
        self.assertEqual(self.rows("SELECT count(*) FROM real_general_egress_reviews"),[(2,)])

    def test_concurrent_conflicting_registration_one_winner(self):
        self.store.upgrade()
        alternate = replace(self.consent,consent_review_sha256="d"*64)
        def attempt(c):
            try:
                self.register(consent=c)
                return "registered"
            except (eg.EgressReviewError, ApprovalError):
                return "denied"
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt,(self.consent,alternate)))
        self.assertCountEqual(results,["registered","denied"])
        self.assertEqual(self.rows("SELECT count(*) FROM real_destinations"),[(1,)])
        self.assertEqual(self.rows("SELECT count(*) FROM real_general_egress_reviews"),[(1,)])

    def test_atomic_rollback_and_stale_peer_denial(self):
        self.store.upgrade()
        self.change("""CREATE TRIGGER fail_review BEFORE INSERT ON real_general_egress_reviews
                    BEGIN SELECT RAISE(ABORT,'fixture'); END""")
        with self.assertRaises(ApprovalError):
            self.register()
        self.assert_empty()
        self.change("DROP TRIGGER fail_review")
        self.register()
        self.change("UPDATE real_destinations SET binding=?",("f"*64,))
        self.assertEqual(self.store.observe(self.intent,"chat").outcome,"review_not_confirmed")
        with self.assertRaises(eg.EgressReviewError):
            self.register()

    def test_missing_or_downgraded_schema_fails_closed(self):
        self.store.upgrade()
        self.register()
        self.change("UPDATE version SET schema_version=10")
        self.assertEqual(self.store.observe(self.intent,"chat").outcome,"authority_unavailable")
        self.change("UPDATE version SET schema_version=11")
        self.change("DROP TABLE real_general_egress_reviews")
        self.assertEqual(self.store.observe(self.intent,"chat").outcome,"authority_unavailable")

    def test_current_binding_checks_exact_report_agent_and_body(self):
        self.store.upgrade()
        self.register()
        prepared = prepare_request(self.intent,self.raw)
        report = pf.preflight(self.intent,self.raw,tokenizer_json=TOKENIZER,tokenizer_config=CONFIG).report
        with self.authority._store._transaction() as db:
            self.assertEqual(eg._current_egress(db,self.intent,"chat",prepared=prepared,
                agent_id="agent-one",report=report).binding,self.consent.binding)
            for update in ({"prepared":replace(prepared,body_sha256="f"*64)},
                           {"prepared":replace(prepared,body=b"forged")},
                           {"agent_id":"agent-two"},{"report":replace(report,prompt_token_ids=(1,2,3))}):
                with self.assertRaises(eg.EgressReviewError):
                    eg._current_egress(db,self.intent,"chat",**({"prepared":prepared,"agent_id":"agent-one",
                                                                "report":report}|update))

    def test_historical_scope_incident_survives_migration_and_blocks_review(self):
        # Exercise the actual previous ledger, not a mocked incident flag.
        doc = envelope(upstream="self_hosted")
        doc["config"]["scope_id"] = "lab-incident"
        legacy = parse(doc)
        auth = self.activate(legacy)
        raw = payload()
        bound = TrustedInputBound(legacy.binding,"chat",hashlib.sha256(raw).hexdigest(),"1"*64,11)
        item = self.authority.reserve(legacy,raw,authorization=auth,bound=bound).reservation
        usage = TrustedUsage(item.reservation_id,legacy.binding,item.plan.request_sha256,
                             "1"*64,"2"*64,12,2,0)
        self.assertEqual(self.authority.reconcile(legacy,item,usage=usage).reason,"usage_incident")
        before = self.rows("SELECT * FROM real_reservations"), self.rows("SELECT * FROM real_reconciliations")
        self.store.upgrade()
        selected = replace(self.intent,config=replace(self.intent.config,scope_id="lab-incident",generation="e"*32))
        self.activate(selected,previous=legacy.config.generation)
        dest, dep, consent = self.review_for(selected)
        with self.assertRaises(eg.EgressReviewError):
            self.register(intent=selected,destination=dest,deployment=dep,consent=consent)
        self.assertEqual((self.rows("SELECT * FROM real_reservations"),self.rows("SELECT * FROM real_reconciliations")),before)
        self.assertEqual(self.rows("SELECT count(*) FROM real_general_egress_reviews"),[(0,)])
        self.assertEqual(self.rows("SELECT count(*) FROM real_destinations"),[(0,)])

    def test_accepted_review_does_not_enable_any_effect_path(self):
        self.store.upgrade()
        self.register()
        prepared = prepare_request(self.intent,self.raw)
        bound = TrustedInputBound(self.intent.binding,"chat",prepared.request_sha256,vllm.GENERAL_METER_REVIEW,2048)
        self.assertEqual(self.authority.reserve(self.intent,self.raw,authorization=self.auth,bound=bound).reason,
                         "metering_denied")
        with self.assertRaises(ProtocolError):
            reviewed_meter_report(self.intent,self.raw)
        with self.assertRaises(CredentialError):
            self.credentials.provision(self.intent,"chat",b"fake-key")
        plan = plan_reservation(self.intent,self.raw,active_binding=self.intent.binding,
            agent=TrustedAgent("lab-one",self.intent.config.generation,"agent-one",True),
            decision=RoutePolicyDecision("lab-one",self.intent.config.generation,"agent-one","chat",True),
            bound=bound).plan
        fake = CommittedReservation("a"*32,plan)
        report = MeterReport(self.intent.binding,"chat",prepared.request_sha256,prepared.body_sha256,
                             vllm.GENERAL_METER_REVIEW,2048)
        self.assertEqual(self.credentials.resolve(self.intent,fake,self.raw,authorization=self.auth).reason,
                         "credential_denied")
        self.assertEqual(self.destinations.probe(self.intent,self.destination,fake,self.raw,
                         authorization=self.auth,ca_pem=TEST_CA).reason,"destination_denied")
        self.assertEqual(self.executor.execute(self.intent,self.raw,authorization=self.auth,meter_report=report,
                         reservation=fake,destination=self.destination,ca_pem=TEST_CA).reason,"execution_denied")
        self.assertEqual(parse_response(self.intent,self.raw,prepared,fake,
                         json.dumps(vendor_response()).encode()).outcome,"response_denied")
        for name in ("real_reservations","real_credential_claims","real_peer_attempts","real_dispatch_attempts"):
            self.assertEqual(self.rows("SELECT count(*) FROM "+name),[(0,)])
        self.assertEqual(list(self.secrets.iterdir()),[])
        self.sockets.assert_not_called()
        self.dns.assert_not_called()
