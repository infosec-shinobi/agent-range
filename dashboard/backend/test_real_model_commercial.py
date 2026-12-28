"""Explicit local account review authority; all network and secret use forbidden."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from dashboard.backend import real_model_cohere as cohere, real_model_vllm as vllm
from dashboard.backend.model_approval import ApprovalError, ApprovalStore
from dashboard.backend.real_model_authority import CommittedReservation, RealApprovalStore, TrustedUsage
from dashboard.backend.real_model_commercial import (
    CommercialAccountReview, CommercialAccountStore, CommercialReviewError,
    MAX_REVIEW_SECONDS, commercial_review_evidence,
)
from dashboard.backend.real_model_contract import Pricing, TrustedInputBound, _cost
from dashboard.backend.real_model_credentials import CredentialError, RealCredentialStore
from dashboard.backend.real_model_deployment import PrivateDeploymentReview, PrivateDeploymentStore
from dashboard.backend.real_model_destination import DestinationError, RealDestinationStore, _peer
from dashboard.backend.real_model_execution import ControlledRealModelExecutor
from dashboard.backend.real_model_meter import reviewed_meter_report
from dashboard.backend.real_model_protocol import ProtocolError, bind_meter, prepare_request, parse_response
from dashboard.backend.test_real_model_cohere import config as planning_config, response
from dashboard.backend.test_real_model_contract import envelope, parse, payload
from dashboard.backend.test_real_model_deployment import private_intent
from dashboard.backend.test_real_model_destination import review_for


TARIFF = Pricing(45_000, 180_000, 100, 10)  # illustrative upper rates, NOT a real account

# Disposable offline-generated public test CA; its private key is not retained.
TEST_CA = b"""-----BEGIN CERTIFICATE-----
MIIDLTCCAhWgAwIBAgIUeqCHuLm4fmRWSK+DiwcC6ox8BmgwDQYJKoZIhvcNAQEL
BQAwJjEkMCIGA1UEAwwbQWdlbnQgUmFuZ2UgT2ZmbGluZSBUZXN0IENBMB4XDTI2
MTIyODIxMDAwNVoXDTM2MTIyNTIxMDAwNVowJjEkMCIGA1UEAwwbQWdlbnQgUmFu
Z2UgT2ZmbGluZSBUZXN0IENBMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKC
AQEAyygYZnjoWieTwg2fM/5xSk/52BlCIyHagKNhQhufhIoaZCPW4UhVBu4/k1YG
Ph+4+aL3pVGU+jgk3jzwGxRsFIngu0XeKv3Cb2tTtVSO/06kKP7k+2OEpHd6Smp/
gjk1NVNspnrpJbANJSlnqVSVTxoWS/5BWQcayW+JdVhyxlov9128d/gYr+FPF2V6
DPXDxWML4KF62z0zor6jsx2qyaJDo3pe12uG6hYgG7HSgJZ+VMCAkVTGO4Xf3uUk
fvTWqeGfXCiqLHjsvceB2wz3Z5o6fTNxUQ3jko+fcQQH/cSshxmeTVS/emgO4gjS
28kZyYX+uOWb4rJFyc/0pufP+QIDAQABo1MwUTAdBgNVHQ4EFgQUhlMXEGs+WkaH
CC8OqsD8keMT3/MwHwYDVR0jBBgwFoAUhlMXEGs+WkaHCC8OqsD8keMT3/MwDwYD
VR0TAQH/BAUwAwEB/zANBgkqhkiG9w0BAQsFAAOCAQEAOzTfTLYDf0PYXIad54IH
6GwY67rgwsKuMxwtWepgkpBG/O+dJDQzLm4U7LtuGH1fGcjicCPNvALaG5NhbcX7
HAII6yBliXGbuu5TH3oUZ6IrjvN50U6qXqV9DZgY7PPP7/hLow/X0yIBiRp/Ur+h
461xX74ms7+dRpzLehhm5qvxbDCtdrOaDEnATOeRoz69HtTsR4ky9ZVCkLje8B1d
10VtyjkMpBIa9vqp59uf9wPJ1sSh2EiVjaGkErUU94uJHjmb6lHEWFjM9QgN6xU1
mAYcU28oPeUS+KmEP0RhhJZY1keUWeOKjlMzAnbpUrAWN1lBQkxMMKBpPCKPnfWN
dQ==
-----END CERTIFICATE-----
"""


def account_config(scope="lab-one", generation=None, pricing=TARIFF):
    doc = planning_config()
    doc["config"]["scope_id"] = scope
    if generation is not None:
        doc["config"]["generation"] = generation
    route = doc["config"]["routes"][0]
    route["limits"].update(max_requests=1, max_total_tokens=128512, max_cost_cents=2)
    doc["reviews"][0].update(meter_review_sha256=cohere.ACCOUNT_METER_REVIEW,
                             pricing_review_sha256=cohere.account_pricing_review(pricing),
                             pricing=asdict(pricing))
    return doc


class CommercialAccountTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.dbdir, self.secrets = self.root/"authority", self.root/"secrets"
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
        self.deployments = PrivateDeploymentStore(self.authority)
        self.deployments.upgrade()
        self.accounts = CommercialAccountStore(self.authority)
        self.raw = payload(prompt="Hello", max_output_tokens=512)
        self.ca = b"fixture-CA-not-a-certificate"
        self.intent = parse(account_config())
        self.auth = self.activate(self.intent)
        self.destination, self.review = self.review_for(self.intent)
        for target in ("socket.socket", "socket.getaddrinfo"):
            p = patch(target, side_effect=AssertionError("unexpected network"))
            p.start()
            self.addCleanup(p.stop)

    def activate(self, intent, previous=None):
        self.authority.approve(intent, previous=previous)
        token = self.authority.issue(intent, "agent-one")
        self.authority.transition(intent, "agent-one", "draft", "active")
        self.authority.policy(intent, "agent-one", "chat", True)
        return "Bearer " + token

    def review_for(self, intent, *, address="8.8.8.8", consent="6"*64, raw=None):
        raw = self.raw if raw is None else raw
        destination = review_for(intent, address, self.ca)
        prepared = prepare_request(intent, raw)
        now = int(time.time())
        review = CommercialAccountReview(intent.binding, "chat", "agent-one", destination.binding,
            "a"*64, prepared.request_sha256, prepared.body_sha256, "1"*64, "2"*64,
            "3"*64, "4"*64, "5"*64, consent, 6000, now, now+1800, True, True, True, True)
        return destination, review

    def register(self, *, intent=None, destination=None, raw=None, review=None):
        # Pure crypto-context substitute, not a verified certificate or peer.
        with patch("dashboard.backend.real_model_commercial._tls_context") as tls:
            self.accounts.register(intent or self.intent, destination or self.destination,
                                   self.raw if raw is None else raw, review or self.review, ca_pem=self.ca)
            tls.assert_called_once()

    def rows(self, query):
        with closing(sqlite3.connect(self.dbdir/"model-approvals.sqlite")) as db:
            return db.execute(query).fetchall()

    def plan(self, *, intent=None, raw=None, auth=None):
        intent = intent or self.intent
        raw = self.raw if raw is None else raw
        prepared = prepare_request(intent, raw)
        bound = bind_meter(intent, raw, prepared, reviewed_meter_report(intent, raw))
        return self.authority._plan(intent, raw, authorization=self.auth if auth is None else auth, bound=bound)

    def assert_no_paid_effects(self):
        for table in ("real_reservations", "real_reconciliations", "real_credential_claims",
                      "real_peer_attempts", "real_dispatch_attempts"):
            self.assertEqual(self.rows(f"SELECT COUNT(*) FROM {table}"), [(0,)])
        self.assertEqual(list(self.secrets.iterdir()), [])

    def test_explicit_migration_and_no_authority_before_review(self):
        self.assertEqual(self.rows("SELECT schema_version FROM version"), [(8,)])
        self.assertEqual(self.plan().reason, "metering_denied")
        with self.assertRaises(ApprovalError):
            self.register()
        self.accounts.upgrade()
        self.accounts.upgrade()
        self.deployments.upgrade()  # older explicit upgrade still idempotent
        self.assertEqual(self.rows("SELECT schema_version FROM version"), [(9,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_commercial_reviews"), [(0,)])
        self.assertEqual(self.plan().reason, "metering_denied")
        self.assert_no_paid_effects()

    def test_account_tariff_exact_request_and_native_destination(self):
        self.accounts.upgrade()
        self.register()
        self.register()  # exact review idempotent, cannot extend it
        self.assertEqual(self.rows("SELECT binding,active FROM real_commercial_reviews"), [(self.review.binding,1)])
        self.assertEqual(self.rows("SELECT binding FROM real_destinations"), [(self.destination.binding,)])
        plan = self.plan()
        self.assertEqual(plan.reason, "reservation_planned")
        self.assertEqual(plan.plan.cost_microusd, 5960)
        self.assertEqual(plan.plan.cost_microusd, _cost(TARIFF,128000,512))
        self.assertEqual(reviewed_meter_report(self.intent,self.raw).meter_review_sha256,
                         cohere.ACCOUNT_METER_REVIEW)
        peer = _peer(self.intent,self.destination)
        self.assertEqual((peer.address,peer.host,peer.port,peer.scheme,peer.path),
                         ("8.8.8.8","api.cohere.ai",443,"https","/v2/chat"))
        self.assert_no_paid_effects()

    def test_invalid_review_cannot_create_destination_or_authority(self):
        self.accounts.upgrade()
        for changes in ({"allow_one_paid_canary":False},{"allow_synthetic_data_egress":False},
                        {"all_charges_bounded":False},{"account_limit_reviewed":1},
                        {"approval_binding":"9"*64},{"agent_id":"wrong-agent"},
                        {"route_id":"wrong-route"},{"destination_binding":"9"*64},
                        {"request_sha256":"9"*64},{"body_sha256":"9"*64},
                        {"leaf_der_sha256":"0"*64},{"tariff_review_sha256":"0"*64},
                        {"key_scope_review_sha256":"no-review"},{"account_review_sha256":"0"*64},
                        {"model_review_sha256":"0"*64},{"destination_review_sha256":"0"*64},
                        {"consent_review_sha256":"0"*64},{"cost_ceiling_microusd":5959},
                        {"cost_ceiling_microusd":20001},{"cost_ceiling_microusd":True},
                        {"reviewed_at":self.review.reviewed_at+60},
                        {"expires_at":self.review.reviewed_at+MAX_REVIEW_SECONDS+1}):
            with self.subTest(changes=changes), self.assertRaises(CommercialReviewError):
                self.register(review=replace(self.review,**changes))
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_commercial_reviews"),[(0,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_destinations"),[(0,)])
        self.assert_no_paid_effects()

    def test_wrong_profile_or_tariff_cannot_select_account_candidate(self):
        for changes in ({"max_requests":2},{"max_total_tokens":128513},{"max_cost_cents":101}):
            doc = account_config()
            doc["config"]["routes"][0]["limits"].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                prepare_request(parse(doc), self.raw)
        for pricing in (replace(TARIFF,input_microusd_per_million=1),
                        replace(TARIFF,output_microusd_per_million=1)):
            with self.assertRaises(ProtocolError):
                prepare_request(parse(account_config(pricing=pricing)),self.raw)
        doc = account_config()
        doc["reviews"][0]["pricing_review_sha256"] = cohere.PRICING_REVIEW
        with self.assertRaises(ProtocolError):
            prepare_request(parse(doc),self.raw)
        doc = account_config()
        doc["config"]["routes"][0]["agent_ids"].append("agent-two")
        with self.assertRaises(ProtocolError):
            prepare_request(parse(doc),self.raw)
        self.accounts.upgrade()
        planning = parse(planning_config())
        destination, review = self.review_for(planning)
        with self.assertRaises(CommercialReviewError):
            self.register(intent=planning,destination=destination,review=review)

    def test_account_tariff_native_usage_candidate_still_not_settlement(self):
        self.accounts.upgrade()
        self.register()
        prepared = prepare_request(self.intent,self.raw)
        fake = CommittedReservation("a"*32,self.plan().plan)
        obj = response()
        observed = parse_response(self.intent,self.raw,prepared,fake,json.dumps(obj).encode())
        self.assertEqual(observed.outcome,"response_validated")
        self.assertEqual((observed.usage.input_tokens,observed.usage.output_tokens,
                          observed.usage.cost_microusd),(71,3,120))
        obj["usage"]["tokens"]["output_tokens"] = 513
        over = parse_response(self.intent,self.raw,prepared,fake,json.dumps(obj).encode())
        self.assertEqual((over.outcome,over.text),("usage_over_bound",None))
        self.assert_no_paid_effects()

    def test_racing_registrations_cannot_reuse_consent_across_scopes(self):
        self.accounts.upgrade()
        other = parse(account_config(scope="lab-other"))
        self.activate(other)
        destination, review = self.review_for(other)
        candidates = ((self.intent,self.destination,self.review),(other,destination,review))
        def attempt(args):
            intent, dest, consent = args
            try:
                self.accounts.register(intent,dest,self.raw,consent,ca_pem=self.ca)
                return "registered"
            except (ApprovalError,CommercialReviewError):
                return "denied"
        with patch("dashboard.backend.real_model_commercial._tls_context"), ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(attempt,candidates))
        self.assertCountEqual(outcomes,["registered","denied"])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_commercial_reviews"),[(1,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_destinations"),[(1,)])
        loser = candidates[outcomes.index("denied")]
        with self.assertRaises(CommercialReviewError):
            self.register(intent=loser[0],destination=loser[1],review=loser[2])
        self.assert_no_paid_effects()

    def test_exact_scope_policy_body_and_raw_bytes_after_registration(self):
        self.accounts.upgrade()
        self.register()
        # Same canonical body is insufficient; consent includes exact raw request.
        alternate = self.raw+b" "
        self.assertEqual(prepare_request(self.intent,alternate).body,prepare_request(self.intent,self.raw).body)
        self.assertEqual(self.plan(raw=alternate).reason,"metering_denied")
        self.assertEqual(self.plan(raw=payload(prompt="Hello",max_output_tokens=511)).reason,"metering_denied")
        self.assertEqual(self.plan(auth="Bearer "+"x"*43).reason,"identity_or_scope_denied")
        other = parse(account_config(scope="lab-other"))
        other_auth = self.activate(other)
        self.assertEqual(self.plan(intent=other,auth=other_auth).reason,"metering_denied")
        self.assertEqual(self.plan(intent=other,auth=self.auth).reason,"identity_or_scope_denied")
        self.authority.policy(self.intent,"agent-one","chat",False)
        self.assertEqual(self.plan().reason,"route_denied")
        self.assert_no_paid_effects()

    def test_expiry_revocation_and_immutable_review(self):
        self.accounts.upgrade()
        self.register()
        for changes in ({"expires_at":self.review.expires_at+1},{"cost_ceiling_microusd":6001},
                        {"leaf_der_sha256":"9"*64},{"tariff_review_sha256":"9"*64}):
            with self.assertRaises(CommercialReviewError):
                self.register(review=replace(self.review,**changes))
        with patch("dashboard.backend.real_model_commercial._now",return_value=self.review.expires_at):
            self.assertEqual(self.accounts.observe(self.intent,"chat").outcome,"review_not_confirmed")
            self.assertEqual(self.plan().reason,"metering_denied")
        self.accounts.revoke(self.intent,"chat")
        self.accounts.revoke(self.intent,"chat")
        self.assertEqual(self.rows("SELECT active FROM real_commercial_reviews"),[(0,)])
        self.assertEqual(self.plan().reason,"metering_denied")
        with self.assertRaises(CommercialReviewError):
            self.register()
        self.assert_no_paid_effects()

    def test_rotation_and_cross_scope_cannot_replay_consent(self):
        self.accounts.upgrade()
        self.register()
        rotated = parse(account_config(generation="b"*32))
        auth = self.activate(rotated,previous=self.intent.config.generation)
        destination, review = self.review_for(rotated)
        self.assertEqual(self.plan().reason,"real_approval_denied")
        self.assertEqual(self.plan(intent=rotated,auth=auth).reason,"metering_denied")
        with self.assertRaises(CommercialReviewError):
            self.register(intent=rotated,destination=destination,review=review)
        other = parse(account_config(scope="lab-other"))
        self.activate(other)
        other_dest, other_review = self.review_for(other)
        with self.assertRaises(CommercialReviewError):
            self.register(intent=other,destination=other_dest,review=other_review)
        self.register(intent=rotated,destination=destination,review=replace(review,consent_review_sha256="7"*64))
        self.assertEqual(self.plan(intent=rotated,auth=auth).reason,"reservation_planned")
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_commercial_reviews"),[(2,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_destinations"),[(2,)])

    def test_historical_scope_incident_blocks_new_account_review(self):
        self.accounts.upgrade()
        # A legacy controlled fixture incurs an observed over-bound charge
        # before this scope switches to the commercial account candidate.
        document = envelope(upstream="self_hosted")
        document["config"]["scope_id"] = "lab-incident"
        legacy = parse(document)
        auth = self.activate(legacy)
        raw = payload()
        bound = TrustedInputBound(legacy.binding,"chat",hashlib.sha256(raw).hexdigest(),"1"*64,11)
        item = self.authority.reserve(legacy,raw,authorization=auth,bound=bound).reservation
        usage = TrustedUsage(item.reservation_id,legacy.binding,item.plan.request_sha256,
                             "1"*64,"2"*64,12,2,0)
        self.assertEqual(self.authority.reconcile(legacy,item,usage=usage).reason,"usage_incident")
        account = parse(account_config(scope="lab-incident",generation="b"*32))
        auth = self.activate(account,previous=legacy.config.generation)
        destination, review = self.review_for(account)
        with self.assertRaises(CommercialReviewError):
            self.register(intent=account,destination=destination,review=review)
        self.assertEqual(self.plan(intent=account,auth=auth).reason,"real_approval_denied")
        self.assertEqual(self.accounts.observe(account,"chat").outcome,"review_not_confirmed")
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_commercial_reviews"),[(0,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_destinations"),[(0,)])

    def test_nonpublic_peer_and_invalid_ca_denied(self):
        self.accounts.upgrade()
        for address in ("127.0.0.1","10.0.0.1","169.254.169.254","::1","::ffff:8.8.8.8","100.100.100.200"):
            destination, review = self.review_for(self.intent,address=address)
            with self.subTest(address=address), self.assertRaises(CommercialReviewError):
                self.register(destination=destination,review=review)
        # Actual TLS context validation: matching digest does not make invalid
        # PEM trusted; this checks local parsing without opening a socket.
        with self.assertRaises(CommercialReviewError):
            self.accounts.register(self.intent,self.destination,self.raw,self.review,ca_pem=self.ca)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_destinations"),[(0,)])

    def test_actual_local_ca_context_without_network(self):
        self.accounts.upgrade()
        self.ca = TEST_CA
        self.destination, self.review = self.review_for(self.intent)
        with self.assertRaises(CommercialReviewError):
            self.accounts.register(self.intent,self.destination,self.raw,self.review,ca_pem=TEST_CA+b"\n")
        self.accounts.register(self.intent,self.destination,self.raw,self.review,ca_pem=TEST_CA)
        self.assertEqual(self.accounts.observe(self.intent,"chat").outcome,"review_active")
        self.assert_no_paid_effects()

    def test_atomic_registration_and_stale_destination_fail_closed(self):
        self.accounts.upgrade()
        path = self.dbdir/"model-approvals.sqlite"
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""CREATE TRIGGER fixture_abort_review BEFORE INSERT ON real_commercial_reviews
                BEGIN SELECT RAISE(ABORT,'fixture'); END""")
        with self.assertRaises(ApprovalError):
            self.register()
        self.assertEqual(self.rows("SELECT COUNT(*) FROM real_destinations"),[(0,)])
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("DROP TRIGGER fixture_abort_review")
        self.register()
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("UPDATE real_destinations SET binding=?",("9"*64,))
        self.assertEqual(self.accounts.observe(self.intent,"chat").outcome,"review_not_confirmed")
        self.assertEqual(self.plan().reason,"metering_denied")
        with self.assertRaises(CommercialReviewError):
            self.register()

    def test_review_never_allows_credential_reservation_or_dispatch(self):
        self.accounts.upgrade()
        self.register()
        plan = self.plan().plan
        fake = CommittedReservation("a"*32,plan)
        with patch("dashboard.backend.real_model_credentials.RealCredentialStore._resolve_value",
                   side_effect=AssertionError("unexpected secret")):
            self.assertEqual(self.executor.reserve_reviewed(self.intent,self.raw,authorization=self.auth).reason,
                             "real_approval_denied")
            with self.assertRaises(CredentialError):
                self.credentials.provision(self.intent,"chat",b"fixture-not-a-real-key")
            with self.assertRaises(DestinationError):
                self.destinations.register(self.intent,self.destination,ca_pem=self.ca)
            self.assertEqual(self.credentials.resolve(self.intent,fake,self.raw,authorization=self.auth).reason,
                             "credential_denied")
            self.assertEqual(self.destinations.probe(self.intent,self.destination,fake,self.raw,
                             authorization=self.auth,ca_pem=self.ca).reason,"destination_denied")
            self.assertEqual(self.executor.execute_reviewed(self.intent,self.raw,authorization=self.auth,
                reservation=fake,destination=self.destination,ca_pem=self.ca).reason,"execution_denied")
        self.assert_no_paid_effects()

    def test_sanitized_observation_no_private_approval_fields(self):
        self.accounts.upgrade()
        self.register()
        observation = self.accounts.observe(self.intent,"chat")
        evidence = commercial_review_evidence(observation)
        self.assertEqual(evidence,{"schema_version":1,"event":"commercial_account_review",
                         "outcome":"review_active","budget_state":"not_reserved",
                         "dispatch_state":"not_executed","qualification":"not_assessed"})
        projected = repr(self.review)+repr(observation)+json.dumps(evidence)
        for marker in ("Hello","agent-one","api.cohere.ai",self.intent.binding,self.review.binding,
                       self.review.account_review_sha256,self.review.key_scope_review_sha256,
                       self.review.consent_review_sha256,self.review.body_sha256):
            self.assertNotIn(marker,projected)

    def test_v9_preserves_existing_private_deployment_review_and_revoke(self):
        intent = private_intent()
        intent = replace(intent,config=replace(intent.config,scope_id="lab-private"))
        self.activate(intent)
        destination = review_for(intent,"192.168.10.9",self.ca)
        now = int(time.time())
        deployment = PrivateDeploymentReview(intent.binding,"chat",destination.binding,"a"*64,
            vllm.VLLM_REVISION,vllm.TINYLLAMA_REVISION,vllm.SOURCE_ARTIFACTS,vllm.MODEL_ARTIFACTS,
            vllm.PRIVATE_CONFIG_REVIEW,"b"*64,"c"*64,"d"*64,"e"*64,"f"*64,now,now+3600,True)
        with patch("dashboard.backend.real_model_destination._tls_context"):
            self.destinations.register(intent,destination,ca_pem=self.ca)
        with patch("dashboard.backend.real_model_deployment._tls_context"):
            self.deployments.register(intent,destination,deployment,ca_pem=self.ca)
        self.accounts.upgrade()
        self.assertEqual(self.deployments.observe(intent,"chat").outcome,"review_active")
        with patch("dashboard.backend.real_model_deployment._tls_context"):
            self.deployments.register(intent,destination,deployment,ca_pem=self.ca)
        self.deployments.revoke(intent,"chat")
        self.assertEqual(self.deployments.observe(intent,"chat").outcome,"review_not_confirmed")
        self.assertEqual(self.rows("SELECT binding,active FROM real_private_deployments"),[(deployment.binding,0)])
        self.assert_no_paid_effects()
