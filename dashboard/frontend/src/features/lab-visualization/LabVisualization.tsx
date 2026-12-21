import { useId, useMemo, useState } from 'react';
import type { RunEvidence } from '../../api';
import type { RunIdentity } from '../../multiLabApi';
import Topology from '../topology/Topology';
import { bindObservation, scenarioTopology, validateVisualization, type LabVisualization as Definition } from './model';
import { visualizationFor } from './registry';

export default function LabVisualization({ view, initialScenarioId }: { view: RunEvidence; initialScenarioId?: string }) {
  const definition = visualizationFor(view.lab_id);
  const [open, setOpen] = useState(false);
  if (!definition || (initialScenarioId && !definition.scenarios.some(s => s.scenarioId === initialScenarioId))) return null;
  return <section className="lab-card lab-visualization">
    <details onToggle={event => setOpen(event.currentTarget.open)}>
      <summary>Scenario walkthrough and recorded evidence (pilot)</summary>
      {open && <ScenarioView key={definition.labId + '/' + view.run_id + '/' + view.manifest_sha256 + '/' + (initialScenarioId ?? '')}
        definition={definition} identity={{ lab_id: definition.labId, run_id: view.run_id }} view={view} initialScenarioId={initialScenarioId} />}
    </details>
  </section>;
}

function ScenarioView({ definition, identity, view, initialScenarioId }: {
  definition: Definition; identity: RunIdentity; view: RunEvidence; initialScenarioId?: string;
}) {
  const picker = useId();
  const [scenarioId, selectScenario] = useState(initialScenarioId ?? definition.scenarios[0]?.scenarioId ?? '');
  const design = definition.scenarios.find(s => s.scenarioId === scenarioId);
  const topology = useMemo(() => scenarioTopology(definition, scenarioId), [definition, scenarioId]);
  if (!design || !topology || validateVisualization(definition).length)
    return <p role="alert">Scenario visualization configuration is invalid.</p>;
  const observation = bindObservation(definition, scenarioId, identity, view);
  return <>
    <p>Explore the authored expected path alongside this exact run's saved assertion. Diagram highlights and playback are illustrative, not observed traffic.</p>
    <label htmlFor={picker}>Scenario </label>
    <select id={picker} value={scenarioId} onChange={event => selectScenario(event.currentTarget.value)}>
      {definition.scenarios.map(s => <option key={s.scenarioId} value={s.scenarioId}>{s.title} ({s.scenarioId})</option>)}
    </select>
    <div className="lab-visualization-pair">
      <section className="lab-visualization-facts">
        <h4>Expected behavior · authored</h4>
        <p>HTTP {design.expectedHttp}</p>
        <p>{design.expectedEffect}</p>
        <p>Mapped controls: {design.controls.join(', ')}</p>
      </section>
      <section className="lab-visualization-facts" aria-live="polite">
        <h4>Recorded assertion · validated report</h4>
        {observation.kind === 'unavailable' ? <p role="alert">{observation.reason} No observation attached.</p> : <>
          <p className="evidence-id">{observation.identity.lab_id.toUpperCase()} · Run <code>{observation.identity.run_id}</code></p>
          <p><strong className={'evidence-status ' + observation.assertion.outcome}>{observation.assertion.outcome.toUpperCase().replace('_', ' ')}</strong>
            {' · Actual HTTP '}{observation.assertion.actual ?? 'not recorded'} · Run {observation.runOutcome.toUpperCase()}</p>
          <p>{observation.assertion.reason}</p>
          {observation.assertion.finished_at && <p className="evidence-id">Assertion completed <time dateTime={observation.assertion.finished_at}>{new Date(observation.assertion.finished_at).toISOString()}</time></p>}
          <p className="evidence-id">Manifest <code>{observation.manifestSha256}</code></p>
          <p>Assertion-level evidence only. Individual requests, node reachability and effect counters are not exposed by this projection; inspect the validated local observation report for details.</p>
        </>}
      </section>
    </div>
    <Topology key={topology.id} data={topology} initialFlowId={design.flowId} viewportControls />
    <p>Control effectiveness remains not assessed. A matching HTTP status alone does not establish that an assertion passed.</p>
  </>;
}
