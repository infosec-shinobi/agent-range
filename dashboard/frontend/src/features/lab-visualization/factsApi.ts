import type { RunEvidence } from '../../api.ts';
import { isRunId, metadata, type Metadata } from '../../multiLabApi.ts';
import { mcpCases, mcpCounterKeys, type McpCounters, type McpDecision } from './lab05.ts';
import type { ScenarioObservation } from './model.ts';

export type McpFacts = {
  expected_decision: McpDecision;
  actual_decision: McpDecision | null;
  response_verified: boolean;
  effects_verified: boolean;
  expected_counters: McpCounters;
  actual_counters: McpCounters;
  unregistered_endpoint_counters: McpCounters;
};

export type Recorded = Extract<ScenarioObservation, { kind: 'recorded' }>;
type Obj = Record<string, unknown>;
const object = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v);
const counters = (v: unknown): v is McpCounters => object(v) &&
  Object.keys(v).length === mcpCounterKeys.length &&
  mcpCounterKeys.every(key => typeof v[key] === 'number' && Number.isSafeInteger(v[key]) && (v[key] as number) >= 0);
const decisions = new Set(mcpCases.map(c => c.expectedDecision));

function sameAssertion(a: unknown, b: Recorded['assertion']): boolean {
  return object(a) && a.scenario === b.scenario && a.outcome === b.outcome &&
    a.expected === b.expected && a.actual === b.actual && a.reason === b.reason &&
    (a.finished_at ?? null) === (b.finished_at ?? null) && Array.isArray(a.controls) &&
    a.controls.length === b.controls.length && b.controls.every((control, i) => (a.controls as unknown[])[i] === control);
}

/** Revalidate the separate fact read against the exact assertion already displayed. */
export async function readScenarioFacts(reference: Recorded, runFinishedAt: RunEvidence['finished_at'],
                                        expectedMetadata: Metadata, signal: AbortSignal): Promise<Obj> {
  const { identity, assertion } = reference;
  if (!['lab-05','lab-06','lab-07','lab-08','lab-09','lab-10'].includes(identity.lab_id) || !isRunId(identity.run_id) ||
      !metadata(expectedMetadata, identity.lab_id))
    throw new Error('Unsupported facts identity or recorded mode.');
  const response = await fetch('/api/v1/evidence/multi-lab/' + identity.lab_id + '/' + identity.run_id +
    '/scenario-facts/' + encodeURIComponent(assertion.scenario), { signal, cache: 'no-store' });
  if (!response.ok) throw new Error('Exact decision/effect facts are unavailable. Refresh the evidence.');
  const value: unknown = await response.json();
  if (!object(value) || value.schema_version !== 1 || value.lab_id !== identity.lab_id ||
      value.run_id !== identity.run_id || value.manifest_sha256 !== reference.manifestSha256 ||
      value.run_finished_at !== runFinishedAt || value.run_outcome !== reference.runOutcome ||
      !metadata(value, identity.lab_id) || value.validation_scope !== expectedMetadata.validation_scope ||
      value.recorded_mode !== expectedMetadata.recorded_mode || value.guided !== expectedMetadata.guided ||
      !sameAssertion(value.assertion, assertion))
    throw new Error('The recorded assertion changed. Refresh the evidence.');
  return value;
}

/** MCP-specific consistency checks. Never use facts to rewrite the assertion or graph. */
export async function getMcpFacts(reference: Recorded, runFinishedAt: RunEvidence['finished_at'],
                                  signal: AbortSignal): Promise<McpFacts | null> {
  const { identity, assertion } = reference;
  const design = mcpCases.find(c => c.scenarioId === assertion.scenario);
  if (identity.lab_id !== 'lab-05' || !design) throw new Error('Unsupported facts identity.');
  const value = await readScenarioFacts(reference, runFinishedAt,
    { validation_scope: 'native_report_pair', recorded_mode: 'not_recorded', guided: null }, signal);
  if (value.observation === null && assertion.actual === null) return null;
  const facts = value.observation;
  if (assertion.actual === null || !object(facts) || facts.expected_decision !== design.expectedDecision ||
      !(facts.actual_decision === null || decisions.has(facts.actual_decision as McpDecision)) ||
      typeof facts.response_verified !== 'boolean' || typeof facts.effects_verified !== 'boolean' ||
      !counters(facts.expected_counters) || !counters(facts.actual_counters) || !counters(facts.unregistered_endpoint_counters))
    throw new Error('The decision/effect facts could not be verified.');
  const expected = facts.expected_counters, actual = facts.actual_counters, alternate = facts.unregistered_endpoint_counters;
  if (!mcpCounterKeys.every(key => expected[key] === design.counters[key]) ||
      facts.effects_verified !== mcpCounterKeys.every(key => actual[key] === expected[key] && alternate[key] === 0) ||
      (assertion.outcome === 'pass' && (!facts.effects_verified || !facts.response_verified ||
        facts.actual_decision !== facts.expected_decision || assertion.expected !== assertion.actual)))
    throw new Error('Inconsistent decision/effect facts.');
  return facts as McpFacts;
}
