import { runEvidence, type RunEvidence } from '../../api.ts';
import { isLab, isRunId, type HistoricalLab, type RunIdentity } from '../../multiLabApi.ts';
import { validate, type TopologyDefinition } from '../topology/model.ts';

/** Authored expected paths, pinned to the exact manifest reviewed for the diagram.
 * These are deliberately not event sequences or observed node/edge statuses. */
export type ScenarioDesign = {
  scenarioId: string;
  title: string;
  flowId: string;
  expectedHttp: number;
  controls: readonly string[];
  expectedEffect: string;
};
export type LabVisualization = {
  schemaVersion: 1;
  labId: HistoricalLab;
  manifestSha256s: readonly [string, ...string[]];
  topology: TopologyDefinition;
  scenarios: readonly ScenarioDesign[];
};
export type ScenarioObservation = {
  kind: 'recorded';
  identity: RunIdentity;
  manifestSha256: string;
  runOutcome: RunEvidence['outcome'];
  assertion: RunEvidence['scenarios'][number];
} | { kind: 'unavailable'; reason: string };

export function validateVisualization(definition: LabVisualization): string[] {
  const errors = validate(definition.topology);
  const scenarioIds = new Set<string>();
  const flowIds = new Set<string>();
  if (definition.schemaVersion !== 1 || !isLab(definition.labId) || !definition.manifestSha256s.length ||
      new Set(definition.manifestSha256s).size !== definition.manifestSha256s.length ||
      definition.manifestSha256s.some(pin => !/^[a-f0-9]{64}$/.test(pin)) ||
      definition.scenarios.length === 0) errors.push('Invalid visualization contract');
  for (const design of definition.scenarios) {
    if (!design.scenarioId || scenarioIds.has(design.scenarioId) ||
        !design.title.trim() || !design.expectedEffect.trim() ||
        !Number.isInteger(design.expectedHttp) || design.expectedHttp < 100 || design.expectedHttp > 599 ||
        !design.controls.length || new Set(design.controls).size !== design.controls.length ||
        design.controls.some(id => !id.trim())) errors.push('Invalid scenario: ' + design.scenarioId);
    scenarioIds.add(design.scenarioId);
    if (flowIds.has(design.flowId) || !definition.topology.flows.some(f => f.id === design.flowId))
      errors.push('Missing or reused flow: ' + design.flowId);
    flowIds.add(design.flowId);
  }
  if (flowIds.size !== definition.topology.flows.length) errors.push('Unmapped topology flow');
  return errors;
}

/** Only bind the exact scenario from a validated report to a compatible authored design.
 * A valid assertion outcome is not a per-node observation. No edge overlay is produced. */
export function bindObservation(definition: LabVisualization, scenarioId: string,
                                identity: RunIdentity, view: unknown): ScenarioObservation {
  const unavailable = (reason: string): ScenarioObservation => ({ kind: 'unavailable', reason });
  if (validateVisualization(definition).length) return unavailable('Invalid visualization contract.');
  const design = definition.scenarios.find(s => s.scenarioId === scenarioId);
  if (!design) return unavailable('No authored path for this assertion.');
  if (!isRunId(identity.run_id) || identity.lab_id !== definition.labId ||
      !runEvidence(view) || view.lab_id !== identity.lab_id || view.run_id !== identity.run_id)
    return unavailable('The run identity could not be matched.');
  if (!view.manifest_matches || !view.manifest_sha256 || !definition.manifestSha256s.includes(view.manifest_sha256))
    return unavailable('Saved evidence does not match the reviewed diagram manifest.');
  const rows = view.scenarios.filter(s => s.scenario === scenarioId);
  if (rows.length !== 1 || new Set(view.scenarios.map(s => s.scenario)).size !== view.scenarios.length)
    return unavailable('The exact assertion is missing or ambiguous.');
  const assertion = rows[0];
  if (assertion.expected !== design.expectedHttp ||
      assertion.controls.length !== design.controls.length ||
      !design.controls.every((control, i) => assertion.controls[i] === control))
    return unavailable('The assertion contract differs from the authored design.');
  return { kind: 'recorded', identity: { ...identity }, manifestSha256: view.manifest_sha256,
    runOutcome: view.outcome, assertion };
}

/** Scope what can be selected in the generic topology renderer to the current scenario.
 * Other expected paths can be chosen only through the paired scenario selector. */
export function scenarioTopology(definition: LabVisualization, scenarioId: string): TopologyDefinition | null {
  const design = definition.scenarios.find(s => s.scenarioId === scenarioId);
  if (!design || validateVisualization(definition).length) return null;
  return { ...definition.topology, id: definition.topology.id + '/' + scenarioId,
    flows: definition.topology.flows.filter(flow => flow.id === design.flowId) };
}
