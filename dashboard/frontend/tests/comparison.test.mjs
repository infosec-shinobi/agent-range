import { test } from 'node:test';
import assert from 'node:assert/strict';
import { compareSandbox, baselineFlows } from '../src/features/sandbox/comparison.ts';
import { matchesSandboxObservation, verifiedPolicyProjection } from '../src/features/sandbox/observations.ts';
import { sandboxOverlay } from '../src/features/sandbox/topology.ts';
import { referenceFlowDiagram, variantFlowDiagram } from '../src/features/topology/comparison.ts';
import { lab01 } from '../src/features/topology/lab01.ts';
import { bounds, isDirected, membership, move, orderedContainers, validate } from '../src/features/topology/model.ts';

const configuration = (settings = {}, revision = 2) => ({
  environment_id: 'lab-01-sandbox', configuration_status: 'verified', runtime_status: 'fixture_ready', revision,
  settings: { opa_dependency_fault: 'off', policy_comparison: 'off', ...settings },
});
const observed = (config, scenario, overrides = {}) => {
  const fault = config.settings.opa_dependency_fault === 'on';
  const allowed = scenario === 'active-read' && !fault;
  const status = fault ? 503 : allowed ? 200 : 403;
  return {
    environment_id: config.environment_id, configuration_revision: config.revision, operation_id: 'a'.repeat(32),
    scenario, gateway_source: 'isolated_fixture', outcome: fault ? 'decision_unavailable' : allowed ? 'allowed' : 'policy_denied',
    expected_http_status: status, gateway_http_status: status, assertion: 'pass', protected_operation_reached: allowed,
    opa_fault_configured: fault, opa_fault_reached: fault, opa_availability: 'unknown',
    fixture_observations: { registry_responded: true, policy_decision: fault ? null : allowed ? 'allow' : 'deny' },
    policy_comparison: config.settings.policy_comparison === 'off' ? { status: 'disabled' } :
      fault ? { status: 'unavailable' } : allowed ? { status: 'not_applicable' } :
      { status: 'simulated', projected_outcome: 'protected_operation_would_be_reachable' },
    observed_at: '2026-12-16T20:00:00Z', ...overrides,
  };
};

test('two authored flow datasets have independent identity and valid topology without evidence overlays', () => {
  assert.deepEqual(validate(referenceFlowDiagram), []);
  assert.deepEqual(validate(variantFlowDiagram), []);
  assert.notEqual(referenceFlowDiagram.id, variantFlowDiagram.id);
  assert.equal(referenceFlowDiagram.flows.find(flow => flow.id === 'allowed').steps.length, 9);
  assert.equal(variantFlowDiagram.flows.find(flow => flow.id === 'blocked-delete').steps.at(-1).nodeId, 'gateway');
  assert.equal(variantFlowDiagram.flows.find(flow => flow.id === 'blocked-delete').steps.some(step => step.nodeId === 'record'), false);
});

test('same-scenario baseline is authored expectation and contains no live identity-provider activity', () => {
  for (const scenario of ['active-read', 'active-delete']) {
    const model = compareSandbox(null, null, scenario);
    assert.deepEqual(validate(model.baseline), []);
    assert.deepEqual(validate(model.applied.data), []);
    assert.equal(model.observation, null);
    assert.deepEqual(model.applied.overlay.nodes, {});
    assert.equal(model.policy, null);
    const flow = baselineFlows[scenario];
    const included = membership(model.baseline, flow);
    assert.equal(included.nodes.has('idp'), false);
    assert.equal(included.edges.has('token'), false);
    assert.equal(flow.steps.at(-1).nodeId, scenario === 'active-read' ? 'record' : 'gateway');
    assert.equal(included.nodes.has('record'), scenario === 'active-read');
  }
});

test('baseline vs applied uses only the acknowledged fixture revision and scenario, including fault handling', () => {
  const fault = configuration({ opa_dependency_fault: 'on' });
  const sample = observed(fault, 'active-read');
  const model = compareSandbox(fault, sample, 'active-read');
  assert.equal(model.observation, sample);
  assert.equal(model.baseline.flows[0].id, 'baseline-read');
  assert.equal(model.applied.overlay.nodes.gateway.label, 'Decision unavailable · 503');
  assert.equal(model.applied.overlay.nodes.opa.label, 'Injected fault reached');
  assert.equal(model.applied.overlay.nodes.record.status, 'not-reached');
  assert.equal(model.applied.overlay.edges['policy-return'], undefined);
  assert.equal(model.policy, null);
  assert.equal(sample.opa_availability, 'unknown');
});

test('same-operation policy comparison separates actual denial and purely simulated reachability', () => {
  const config = configuration({ policy_comparison: 'on' });
  const sample = observed(config, 'active-delete');
  const model = compareSandbox(config, sample, 'active-delete');
  assert.ok(model.policy);
  assert.equal(model.policy.enforcing.overlay.nodes.record.status, 'not-reached');
  assert.equal(model.policy.enforcing.overlay.edges.allow, 'not-reached');
  assert.equal(model.policy.enforcing.overlay.nodes.gateway.label, 'Policy denied · 403');
  assert.deepEqual(model.policy.simulated.overlay.edges, { allow: 'simulated' });
  assert.deepEqual(Object.values(model.policy.simulated.overlay.nodes).map(node => node.status), ['simulated', 'simulated']);
  assert.ok(model.policy.enforcing.data.id.includes(sample.operation_id));
  assert.ok(model.policy.simulated.data.id.includes(sample.operation_id));
  assert.equal(model.policy.simulated.data.flows.length, 0);
  assert.equal(sample.protected_operation_reached, false);
  assert.equal(sandboxOverlay(config, sample).edges.allow, 'simulated');
  assert.equal(model.applied.overlay.edges.allow, 'not-reached');
});

test('different environment, revision, scenario or acknowledged switch values cannot supply a comparison', () => {
  const config = configuration({ policy_comparison: 'on' });
  const sample = observed(config, 'active-delete');
  const mismatches = [
    {...sample, environment_id:'other'}, {...sample, configuration_revision:1},
    {...sample, scenario:'active-read'}, {...sample, gateway_source:'other'},
    {...sample, opa_fault_configured:true}, {...sample, policy_comparison:{status:'disabled'}},
  ];
  for (const mismatch of mismatches) {
    assert.equal(matchesSandboxObservation(config, mismatch, 'active-delete'), false);
    const model = compareSandbox(config, mismatch, 'active-delete');
    assert.equal(model.observation, null);
    assert.deepEqual(model.applied.overlay.nodes, {});
    assert.equal(model.policy, null);
  }
  assert.equal(compareSandbox(configuration({ policy_comparison:'on' }, 3), sample, 'active-delete').policy, null);
  assert.equal(compareSandbox(null, sample, 'active-delete').policy, null);
});

test('projection requires conclusive, coherent denial and fixture checkpoints', () => {
  const config = configuration({policy_comparison:'on'});
  const sample = observed(config, 'active-delete');
  const variants = [
    {...sample, assertion:'fail'}, {...sample, gateway_http_status:200},
    {...sample, expected_http_status:200}, {...sample, outcome:'authentication_rejected'},
    {...sample, protected_operation_reached:true}, {...sample, opa_fault_reached:true},
    {...sample, fixture_observations:undefined}, {...sample, fixture_observations:{registry_responded:true, policy_decision:'allow'}},
    {...sample, fixture_observations:{registry_responded:false, policy_decision:'deny'}},
    {...sample, policy_comparison:{status:'unavailable'}},
  ];
  for (const variant of variants) {
    assert.equal(verifiedPolicyProjection(config, variant), false);
    assert.equal(compareSandbox(config, variant, 'active-delete').policy, null);
    assert.notEqual(sandboxOverlay(config, variant).edges.allow, 'simulated');
  }
  const both = configuration({policy_comparison:'on',opa_dependency_fault:'on'});
  assert.equal(compareSandbox(both, observed(both,'active-delete'), 'active-delete').policy, null);
  assert.equal(compareSandbox(config, observed(config,'active-read'), 'active-read').policy, null);
});

test('shared model rejects broken graph references, cycles, duplicate identities and discontinuous flows', () => {
  for (const mutate of [
    graph => graph.nodes.push(structuredClone(graph.nodes[0])),
    graph => graph.nodes[0].width = -1,
    graph => graph.nodes[0].x = Infinity,
    graph => graph.nodes[0].containerId = 'unknown',
    graph => graph.containers[0].parentId = graph.containers[1].id,
    graph => graph.edges[0].points = [[0,0]],
    graph => graph.edges[0].target = 'missing',
    graph => graph.flows[0].steps[1].edgeIds = ['request'],
    graph => graph.flows[0].steps[1].edgeIds = ['missing'],
  ]) {
    const graph = structuredClone(lab01);
    mutate(graph);
    assert.ok(validate(graph).length, String(mutate));
  }
});

test('shared geometry and flow navigation preserve parent ordering, repeated visits and bounds', () => {
  assert.deepEqual(orderedContainers({ ...lab01, containers:[...lab01.containers].reverse() }).map(c => c.id), ['lab','control']);
  assert.equal(lab01.flows[0].steps.filter(step => step.nodeId==='gateway').length, 3);
  assert.equal(move(0,-1,9),0);
  assert.equal(move(8,1,9),8);
  assert.equal(isDirected('return'),true);
  assert.equal(isDirected('blocked'),true);
  assert.equal(isDirected('attachment'),false);
  const rect = bounds(lab01).split(' ').map(Number);
  assert.ok(rect.every(Number.isFinite) && rect[2]>0 && rect[3]>0);
});
