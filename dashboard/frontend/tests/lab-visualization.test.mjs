import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { lab05Visualization as definition } from '../src/features/lab-visualization/lab05.ts';
import { bindObservation, scenarioTopology, validateVisualization } from '../src/features/lab-visualization/model.ts';
import { visualizationFor } from '../src/features/lab-visualization/registry.ts';
import { allowedScenario } from '../src/features/autopilot/labExecution.ts';
import { validate } from '../src/features/topology/model.ts';

const identity = { lab_id: 'lab-05', run_id: 'a'.repeat(32) };
const report = {
  ...identity, schema_version: 1, outcome: 'pass', exit_code: 0, cleanup: 'success',
  reason: 'All scoped fixture assertions passed', duration_ms: 300,
  finished_at: '2026-12-20T13:00:00Z', manifest_matches: true, manifest_sha256: definition.manifestSha256s[0],
  scenarios: definition.scenarios.map(s => ({
    scenario: s.scenarioId, expected: s.expectedHttp, actual: s.expectedHttp, controls: [...s.controls],
    outcome: 'pass', reason: 'Expected status, decision and fixture counters verified', finished_at: '2026-12-20T12:59:59Z',
  })),
  controls: [], control_effectiveness: 'not_assessed',
};

test('registry is explicit, topology valid and pin matches actual Lab 05 manifest bytes', () => {
  assert.equal(visualizationFor('lab-05'), definition);
  for (const lab of ['lab-01', 'lab-06', 'lab-10', '../lab-05', undefined]) assert.equal(visualizationFor(lab), undefined);
  assert.deepEqual(validateVisualization(definition), []);
  const manifest = readFileSync(new URL('../../../labs/05-mcp-tool-authorization/manifest.yaml', import.meta.url));
  assert.ok(definition.manifestSha256s.includes(createHash('sha256').update(manifest).digest('hex')));
  const lf = manifest.toString('utf8').replaceAll('\r\n', '\n');
  assert.deepEqual(definition.manifestSha256s, [lf, lf.replaceAll('\n', '\r\n')].map(bytes =>
    createHash('sha256').update(bytes).digest('hex')));
  const crlf = bindObservation(definition, 'approved-read', identity, { ...report, manifest_sha256: definition.manifestSha256s[1] });
  assert.equal(crlf.kind, 'recorded');
  assert.equal(crlf.manifestSha256, definition.manifestSha256s[1]);
  for (const s of definition.scenarios) assert.ok(allowedScenario(definition.labId, s.scenarioId));
});

test('scenario selection only exposes its own expected flow without changing authored topology', () => {
  const approved = scenarioTopology(definition, 'approved-read');
  const denied = scenarioTopology(definition, 'restricted-record');
  assert.deepEqual(validate(approved), []);
  assert.deepEqual(validate(denied), []);
  assert.equal(approved.flows.length, 1);
  assert.equal(denied.flows.length, 1);
  assert.ok(approved.flows[0].steps.some(step => step.nodeId === 'record'));
  assert.ok(!denied.flows[0].steps.some(step => step.nodeId === 'mcp' || step.nodeId === 'record'));
  assert.ok(denied.flows[0].steps.some(step => step.edgeIds.includes('policy-deny')));
  assert.equal(definition.topology.flows.length, 11);
  assert.equal(scenarioTopology(definition, 'not-a-scenario'), null);
});

test('rejects duplicate scenario, missing or reused flow, invalid topology, bad manifest pin', () => {
  for (const bad of [
    { ...definition, scenarios: [...definition.scenarios, definition.scenarios[0]] },
    { ...definition, scenarios: [{ ...definition.scenarios[0], flowId: 'missing' }, definition.scenarios[1]] },
    { ...definition, scenarios: [definition.scenarios[0], { ...definition.scenarios[1], flowId: 'allowed-read' }] },
    { ...definition, topology: { ...definition.topology, nodes: definition.topology.nodes.slice(1) } },
    { ...definition, manifestSha256s: ['latest'] },
    { ...definition, manifestSha256s: [] },
    { ...definition, manifestSha256s: [definition.manifestSha256s[0], definition.manifestSha256s[0]] },
    { ...definition, labId: 'lab-02' },
  ]) {
    assert.ok(validateVisualization(bad).length > 0);
    assert.equal(scenarioTopology(bad, 'approved-read'), null);
    assert.equal(bindObservation(bad, 'approved-read', identity, report).kind, 'unavailable');
  }
});

test('matches the exact assertion, not HTTP equality, no synthesized edge observations', () => {
  for (const row of report.scenarios) {
    const observed = bindObservation(definition, row.scenario, identity, report);
    assert.equal(observed.kind, 'recorded');
    assert.deepEqual(observed.identity, identity);
    assert.deepEqual(observed.assertion, row);
    assert.equal(observed.manifestSha256, definition.manifestSha256s[0]);
    assert.ok(!('overlay' in observed));
  }
  const error = { ...report, outcome: 'error', exit_code: 2, scenarios: report.scenarios.map(row =>
    row.scenario === 'restricted-record' ? { ...row, outcome: 'error', reason: 'Response or effect verification failed' } : row) };
  const observed = bindObservation(definition, 'restricted-record', identity, error);
  assert.equal(observed.kind, 'recorded');
  assert.equal(observed.assertion.actual, 403);
  assert.equal(observed.assertion.outcome, 'error');
  assert.equal(observed.runOutcome, 'error');
  const failed = { ...error, outcome: 'fail', exit_code: 1, scenarios: error.scenarios.map(row =>
    row.scenario === 'restricted-record' ? { ...row, actual: 200, outcome: 'fail' } : row) };
  assert.equal(bindObservation(definition, 'restricted-record', identity, failed).assertion.outcome, 'fail');
});

test('not-run is preserved without actual status or fabricated observations', () => {
  const interrupted = { ...report, outcome: 'error', exit_code: 2, scenarios: report.scenarios.map(row =>
    ({ ...row, outcome: 'not_run', actual: null, finished_at: null, reason: 'Not executed' })) };
  const observed = bindObservation(definition, 'approved-read', identity, interrupted);
  assert.equal(observed.kind, 'recorded');
  assert.equal(observed.assertion.outcome, 'not_run');
  assert.equal(observed.assertion.actual, null);
});

test('wrong lab or run, stale digest, missing or duplicate scenario, mapping/status drift fail closed', () => {
  for (const bad of [
    null, { ...report, lab_id: 'lab-06' }, { ...report, run_id: 'b'.repeat(32) },
    { ...report, manifest_matches: false }, { ...report, manifest_sha256: 'b'.repeat(64) },
    { ...report, scenarios: report.scenarios.filter(s=>s.scenario!=='approved-read') },
    { ...report, scenarios: [...report.scenarios, report.scenarios.find(s=>s.scenario==='approved-read')] },
    { ...report, scenarios: report.scenarios.map(s=>s.scenario==='approved-read'?{...s,expected:403}:s) },
    { ...report, scenarios: report.scenarios.map(s=>s.scenario==='approved-read'?{...s,controls:['AUTH-02']}:s) },
  ]) assert.equal(bindObservation(definition, 'approved-read', identity, bad).kind, 'unavailable');
  assert.equal(bindObservation(definition, 'approved-read', { ...identity, lab_id: 'lab-06' }, report).kind, 'unavailable');
  assert.equal(bindObservation(definition, 'approved-read', { ...identity, run_id: 'b'.repeat(32) }, report).kind, 'unavailable');
  assert.equal(bindObservation(definition, 'not-a-scenario', identity, report).kind, 'unavailable');
});
