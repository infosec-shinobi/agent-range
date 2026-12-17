import { test } from 'node:test';
import assert from 'node:assert/strict';
import { components, componentTopology, acceptSamples, approvedUi, healthFor, FRESH_MS } from '../src/features/components/catalog.ts';
import { validate } from '../src/features/topology/model.ts';

const wall = Date.parse('2026-12-16T12:00:00Z');
const elapsed = 1000;
const find = id => components.find(component => component.id === id);
const row = (id, overrides = {}) => ({
  id, name: id, role: 'fixture', endpoint: find(id)?.probe ?? null, status: 'available',
  reason: 'Expected probe response received', checked_at: new Date(wall).toISOString(),
  duration_ms: 5, http_status: 200, control_effectiveness: 'not_assessed', ...overrides,
});
const project = (id, rows, now = elapsed) => healthFor(find(id), acceptSamples(rows, wall, elapsed), now);

test('catalog covers the seven canonical service IDs and one setup helper with valid directed geometry', () => {
  assert.deepEqual(components.filter(c => c.inventory === 'service').map(c => c.id).sort(),
    ['gateway', 'keycloak', 'opa', 'openbao', 'registry', 'spire-agent', 'spire-server']);
  assert.deepEqual(components.filter(c => c.inventory === 'helper').map(c => c.id), ['spire-bootstrap']);
  assert.deepEqual(validate(componentTopology), []);
  assert.equal(componentTopology.nodes.length, 8);
  assert.equal(componentTopology.containers.length, 3);
  assert.equal(componentTopology.edges.length, 6);
  assert.ok(componentTopology.edges.every(edge => edge.type === 'dependency'));
  assert.equal(componentTopology.flows.length, 0);
});

test('available, unavailable, unknown and auxiliary helper remain distinct', () => {
  assert.equal(project('keycloak', [row('keycloak')]).state, 'available');
  assert.equal(project('registry', [row('registry', { status: 'unavailable', http_status: 503 })]).state, 'unavailable');
  assert.equal(project('opa', [row('opa', { status: 'unknown', http_status: null, duration_ms: null })]).state, 'unknown');
  assert.equal(project('openbao', []).state, 'unknown');
  assert.equal(project('spire-bootstrap', [row('spire-bootstrap')]).state, 'not-applicable');
});

test('missing, duplicate, unknown, wrong endpoint, future and impossible internal observations cannot become available', () => {
  assert.equal(project('gateway', [row('unknown')]).state, 'unknown');
  assert.equal(project('gateway', [row('gateway'), row('gateway')]).state, 'unknown');
  assert.equal(project('gateway', [row('gateway', { endpoint: 'https://example.invalid' })]).state, 'unknown');
  assert.equal(project('gateway', [row('gateway', { checked_at: new Date(wall + 5001).toISOString() })]).state, 'unknown');
  assert.equal(project('gateway', [row('gateway', { checked_at: 'bad' })]).state, 'unknown');
  assert.equal(project('spire-agent', [row('spire-agent')]).state, 'unknown');
});

test('freshness uses source timestamp and elapsed time; expired records retain the original result', () => {
  const observation = row('gateway', { checked_at: new Date(wall - 1000).toISOString() });
  const accepted = acceptSamples([observation], wall, elapsed);
  assert.equal(healthFor(find('gateway'), accepted, elapsed + FRESH_MS - 1001).state, 'available');
  const stale = healthFor(find('gateway'), accepted, elapsed + FRESH_MS - 1000);
  assert.equal(stale.state, 'stale');
  assert.equal(stale.sample, observation);
  const replay = acceptSamples([observation], wall - 1000, elapsed + FRESH_MS, accepted);
  assert.equal(healthFor(find('gateway'), replay, elapsed + FRESH_MS).state, 'stale');
  assert.equal(project('registry', [row('registry', { checked_at: new Date(wall - FRESH_MS).toISOString() })]).state, 'stale');
});

test('only approved constant loopback UI links are offered after a fresh available check', () => {
  for (const component of components) {
    const health = project(component.id, [row(component.id)]);
    const link = approvedUi(component, health);
    if (['keycloak', 'openbao'].includes(component.id)) {
      assert.equal(new URL(link.href).hostname, '127.0.0.1');
      assert.equal(new URL(link.href).protocol, 'http:');
    } else assert.equal(link, undefined);
  }
  const forged = { ...find('keycloak'), nativeUi: { href: 'https://example.invalid', label: 'forged' } };
  assert.equal(approvedUi(forged, project('keycloak', [row('keycloak')])).href, 'http://127.0.0.1:8081/admin/');
  assert.equal(approvedUi(find('keycloak'), project('keycloak', [])), undefined);
  assert.equal(approvedUi(find('keycloak'), project('keycloak', [row('keycloak')], elapsed + FRESH_MS)), undefined);
});
