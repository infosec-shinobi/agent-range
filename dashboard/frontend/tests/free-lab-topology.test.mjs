import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { planIssues, planState, sameObservation, networksFor } from '../src/features/free-lab/planModel.ts';
import { dependencyTopology, networkTopology, planAnnotations } from '../src/features/free-lab/topology.ts';
import { isDirected, validate } from '../src/features/topology/model.ts';

const catalog = JSON.parse(readFileSync(new URL('../../../infrastructure/free-lab/catalog.v1.json', import.meta.url), 'utf8'));
const services = new Map(catalog.services.map(service => [service.id, {
  requires: [], conflicts: [], networks: [], volumes: [], endpoints: [], ...service,
}]));
const binding = { endpoint_id: 'gateway-tool-api', service_id: 'gateway', host_address: '127.0.0.1',
  host_port: 18080, container_port: 8000, protocol: 'tcp' };

// Fixture mirror of dependency closure only; the real planner is independently tested in Python.
function planFor(selected, publish = false) {
  const resolved = new Map();
  function add(id) {
    if (resolved.has(id)) return;
    const service = services.get(id);
    service.requires.forEach(add);
    resolved.set(id, structuredClone(service));
  }
  [...selected].sort().forEach(add);
  return { schema_version: 1, catalog_version: catalog.catalog_version, plan_digest: 'a'.repeat(64),
    requested_service_ids: selected, services: [...resolved.values()], bindings: publish ? [{...binding}] : [] };
}

test('core dependencies, named volumes and optional ingress reflect the exact reviewed plan', () => {
  const plan = planFor(['gateway'], true);
  assert.deepEqual(planIssues(plan), []);
  const graph = dependencyTopology(plan, 'preview');
  assert.deepEqual(validate(graph), []);
  assert.equal(graph.nodes.length, 4);
  assert.equal(graph.edges.length, 3);
  assert.ok(graph.edges.every(edge => edge.source === 'service:gateway' && edge.type === 'dependency' && isDirected(edge.type)));
  assert.equal(graph.nodes.find(node => node.id === 'service:registry').metadata['Persistent named volumes'], 'registry-data');
  assert.equal(graph.nodes.find(node => node.id === 'service:keycloak').subtitle, 'Dependency');
  assert.equal(graph.nodes.find(node => node.id === 'service:gateway').subtitle, 'Selected');

  const network = networkTopology(plan, 'preview');
  assert.deepEqual(validate(network), []);
  assert.deepEqual(network.nodes.filter(node => node.id.startsWith('network:')).map(node => node.id).sort(),
    ['network:control', 'network:ingress', 'network:workload']);
  assert.equal(network.nodes.find(node => node.id === 'binding:gateway-tool-api').title, '127.0.0.1:18080');
  assert.deepEqual(network.edges.filter(edge => edge.type === 'binding').map(edge => [edge.source, edge.target]),
    [['binding:gateway-tool-api', 'service:gateway']]);
  assert.ok(network.edges.every(edge => !isDirected(edge.type)));
  assert.deepEqual(networksFor(plan, plan.services.find(service => service.id === 'gateway')), ['control', 'workload', 'ingress']);
});

test('registry and experiment distinguish requested service, relay dependency and isolated networks without inventing access', () => {
  const plan = planFor(['registry', 'experiment']);
  const dependencies = dependencyTopology(plan, 'saved');
  assert.deepEqual(dependencies.edges.map(edge => [edge.source, edge.target]), [['service:experiment', 'service:experiment-access']]);
  const graph = networkTopology(plan, 'saved');
  assert.equal(graph.containers.length, 1);
  assert.equal(graph.nodes.some(node => node.id.startsWith('binding:')), false);
  const experiment = graph.edges.filter(edge => edge.source === 'service:experiment');
  assert.deepEqual(experiment.map(edge => edge.target), ['network:experiment']);
  assert.deepEqual(graph.edges.filter(edge => edge.source === 'service:experiment-access').map(edge => edge.target).sort(),
    ['network:control', 'network:experiment']);
  assert.deepEqual(graph.edges.filter(edge => edge.source === 'service:registry').map(edge => edge.target), ['network:control']);
});

test('all selectable catalog combinations produce valid, contained graphs with one node per service', () => {
  const available = [...services.values()].filter(service => service.status === 'preview').map(service => service.id);
  for (let mask = 1; mask < (1 << available.length); mask += 1) {
    const selected = available.filter((_, index) => mask & (1 << index));
    for (const publish of selected.includes('gateway') ? [false, true] : [false]) {
      const plan = planFor(selected, publish);
      assert.deepEqual(planIssues(plan), []);
      for (const graph of [dependencyTopology(plan, 'fixture'), networkTopology(plan, 'fixture')]) {
        assert.deepEqual(validate(graph), []);
        assert.equal(graph.nodes.filter(node => node.id.startsWith('service:')).length, plan.services.length);
        for (const node of graph.nodes) {
          const container = graph.containers.find(item => item.id === node.containerId);
          assert.ok(container && node.x >= container.x && node.y >= container.y &&
            node.x + node.width <= container.x + container.width && node.y + node.height <= container.y + container.height);
        }
      }
    }
  }
});

test('invalid dependency closures, conflicting services and unapproved bindings are rejected', () => {
  for (const mutate of [
    plan => plan.services.pop(),
    plan => plan.services.push(structuredClone(plan.services[0])),
    plan => plan.services.find(service => service.id === 'gateway').requires.push('missing'),
    plan => plan.services.find(service => service.id === 'keycloak').requires.push('gateway'),
    plan => plan.services.find(service => service.id === 'opa').conflicts.push('registry'),
    plan => plan.services.find(service => service.id === 'opa').status = 'pending',
    plan => plan.services.push(structuredClone(services.get('experiment'))),
    plan => plan.bindings[0].host_address = '0.0.0.0',
    plan => plan.bindings[0].host_port = 8090,
    plan => plan.bindings[0].container_port = 9999,
    plan => plan.bindings.push({...plan.bindings[0]}),
  ]) {
    const plan = planFor(['gateway'], true);
    mutate(plan);
    assert.ok(planIssues(plan).length, String(mutate));
  }
});

const env = { id: 'b'.repeat(32), project: 'eas-free-' + 'b'.repeat(32), revision: 2, generation: 'c'.repeat(32),
  last_verified_state: 'running', plan: planFor(['gateway'], true) };
const observe = (state, overrides = {}) => ({ environment: env, observed_state: state, pending_operation_id: null,
  recovery_required: false, can_reconcile: false, ...overrides });

test('project lifecycle status applies only to an exact environment, generation, revision and plan', () => {
  assert.equal(planState(undefined, null), 'preview');
  assert.equal(planState(env, null), 'checking');
  assert.equal(planState(env, observe('running'), true), 'checking');
  assert.equal(planState(env, observe('running'), false, true), 'unavailable');
  for (const state of ['running', 'stopped', 'partial', 'unknown', 'absent']) {
    assert.equal(planState(env, observe(state)), state);
  }
  assert.equal(planState(env, observe('running', { pending_operation_id: 'd'.repeat(32) })), 'pending');
  assert.equal(planState(env, observe('running', { pending_operation_id: 'd'.repeat(32), recovery_required: true })), 'recovery');
  for (const altered of [
    {...env, id: 'e'.repeat(32)}, {...env, project: 'wrong'}, {...env, revision: 1},
    {...env, generation: 'd'.repeat(32)}, {...env, last_verified_state: 'stopped'},
    {...env, plan: {...env.plan, plan_digest: 'f'.repeat(64)}},
  ]) {
    const observation = observe('running', { environment: altered });
    assert.equal(sameObservation(env, observation), false);
    assert.equal(planState(env, observation), 'stale');
  }
  const unapplied = {...env, revision: 1, generation: null, last_verified_state: 'unapplied'};
  assert.equal(planState(unapplied, observe('running', {environment: unapplied})), 'unknown');
});

test('partial, unknown, stale and recovery never assign per-service success or verified binding', () => {
  for (const state of ['partial', 'unknown', 'stale', 'recovery', 'pending', 'unavailable', 'checking']) {
    const annotations = planAnnotations(env.plan, state);
    assert.deepEqual(annotations['service:gateway'].label, 'Selected · unverified');
    assert.equal(annotations['service:gateway'].tone === 'positive', false);
    assert.equal(annotations['binding:gateway-tool-api'].label, 'Reserved · unverified');
  }
  assert.equal(planAnnotations(env.plan, 'preview')['binding:gateway-tool-api'].label, 'Proposed · TCP');
  assert.equal(planAnnotations(env.plan, 'running')['binding:gateway-tool-api'].label, 'Binding verified · TCP');
  assert.equal(planAnnotations(env.plan, 'stopped')['binding:gateway-tool-api'].label, 'Reserved · stopped');
  assert.equal(dependencyTopology(env.plan, 'one').id === dependencyTopology(env.plan, 'two').id, false);
});
