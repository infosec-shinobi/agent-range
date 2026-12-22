import { useId, useMemo, useState } from 'react';
import type { RunEvidence } from '../../api';
import type { RunIdentity, Metadata } from '../../multiLabApi';
import Topology from '../topology/Topology';
import { bindObservation, scenarioTopology, validateVisualization, type LabVisualization as Definition } from './model';
import { visualizationFor } from './registry';
import McpFactsPanel from './McpFactsPanel';
import ApprovalFactsPanel from './ApprovalFactsPanel';
import ContextFactsPanel from './ContextFactsPanel';
import TelemetryFactsPanel from './TelemetryFactsPanel';
import ContainmentFactsPanel from './ContainmentFactsPanel';
import RetirementFactsPanel from './RetirementFactsPanel';
import { isTelemetryMetadata } from './telemetryFactsApi';

export default function LabVisualization({ view, initialScenarioId, recordedMetadata }: { view: RunEvidence; initialScenarioId?: string; recordedMetadata?: Metadata }) {
  const definition = visualizationFor(view.lab_id);
  const [open, setOpen] = useState(false);
  if (!definition || (initialScenarioId && !definition.scenarios.some(s => s.scenarioId === initialScenarioId))) return null;
  return <section className="lab-card lab-visualization">
    <details onToggle={event => setOpen(event.currentTarget.open)}>
      <summary>Scenario walkthrough and recorded evidence</summary>
      {open && <ScenarioView key={definition.labId + '/' + view.run_id + '/' + view.manifest_sha256 + '/' + (initialScenarioId ?? '')}
        definition={definition} identity={{ lab_id: definition.labId, run_id: view.run_id }} view={view} initialScenarioId={initialScenarioId} recordedMetadata={recordedMetadata} />}
    </details>
  </section>;
}

function ScenarioView({ definition, identity, view, initialScenarioId, recordedMetadata }: {
  definition: Definition; identity: RunIdentity; view: RunEvidence; initialScenarioId?: string; recordedMetadata?: Metadata;
}) {
  const picker = useId();
  const mode = recordedMetadata?.validation_scope==='native_report_pair' &&
    ((recordedMetadata.recorded_mode==='scripted_reviewer'&&recordedMetadata.guided===false)||
     (recordedMetadata.recorded_mode==='guided_terminal_reviewer'&&recordedMetadata.guided===true))
      ? recordedMetadata.recorded_mode : undefined;
  const contextMode=recordedMetadata?.validation_scope==='native_report_pair' &&
    ((recordedMetadata.recorded_mode==='automated'&&recordedMetadata.guided===false)||
     (recordedMetadata.recorded_mode==='guided'&&recordedMetadata.guided===true))?recordedMetadata.recorded_mode:undefined;
  const [scenarioId, selectScenario] = useState(initialScenarioId ?? definition.scenarios[0]?.scenarioId ?? '');
  const design = definition.scenarios.find(s => s.scenarioId === scenarioId);
  const topology = useMemo(() => scenarioTopology(definition, scenarioId), [definition, scenarioId]);
  const observation = useMemo(() => bindObservation(definition, scenarioId, identity, view), [definition, scenarioId, identity.lab_id, identity.run_id, view]);
  if (!design || !topology || validateVisualization(definition).length)
    return <p role="alert">Scenario visualization configuration is invalid.</p>;
  return <>
    <p>Explore the authored expected path alongside this exact run's saved assertion. Diagram highlights and playback are illustrative, not observed traffic.</p>
    <label htmlFor={picker}>Scenario </label>
    <select id={picker} value={scenarioId} onChange={event => selectScenario(event.currentTarget.value)}>
      {definition.scenarios.map(s => <option key={s.scenarioId} value={s.scenarioId}>{s.title} ({s.scenarioId})</option>)}
    </select>
    <p className="evidence-id">Terminal guide checkpoint {definition.scenarios.indexOf(design) + 1} of {definition.scenarios.length} · Select the corresponding checkpoint in the native guided run.</p>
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
          <p>Assertion-level result. The independently validated decision and effect facts below do not establish individual node reachability or edge traversal.</p>
        </>}
      </section>
    </div>
    {observation.kind === 'recorded' && definition.labId === 'lab-05' &&
      <McpFactsPanel key={JSON.stringify([identity, view.finished_at, observation])} reference={observation} runFinishedAt={view.finished_at} />}
    {observation.kind==='recorded' && definition.labId==='lab-06' &&
      (mode ? <ApprovalFactsPanel key={JSON.stringify([identity,view.finished_at,observation,mode])}
        reference={observation} runFinishedAt={view.finished_at} mode={mode}/> :
        <p role="alert">Recorded review mode unavailable. No approval facts attached.</p>)}
    {observation.kind==='recorded' && definition.labId==='lab-07' &&
      (contextMode?<ContextFactsPanel key={JSON.stringify([identity,view.finished_at,observation,contextMode])}
        reference={observation} runFinishedAt={view.finished_at} mode={contextMode}/>:
        <p role="alert">Recorded context mode unavailable. No context facts attached.</p>)}
    {observation.kind==='recorded' && definition.labId==='lab-08' &&
      (isTelemetryMetadata(recordedMetadata)?<TelemetryFactsPanel key={JSON.stringify([identity,view.finished_at,observation,recordedMetadata.recorded_mode,recordedMetadata.guided])}
        reference={observation} runFinishedAt={view.finished_at} mode={recordedMetadata}/>:
        <p role="alert">Recorded telemetry mode unavailable. No telemetry facts attached.</p>)}
    {observation.kind==='recorded' && definition.labId==='lab-09' &&
      (contextMode?<ContainmentFactsPanel key={JSON.stringify([identity,view.finished_at,observation,contextMode])}
        reference={observation} runFinishedAt={view.finished_at} mode={contextMode}/>:
        <p role="alert">Recorded containment mode unavailable. No containment facts attached.</p>)}
    {observation.kind==='recorded' && definition.labId==='lab-10' &&
      (contextMode?<RetirementFactsPanel key={JSON.stringify([identity,view.finished_at,observation,contextMode])}
        reference={observation} runFinishedAt={view.finished_at} mode={contextMode}/>:
        <p role="alert">Recorded retirement mode unavailable. No retirement facts attached.</p>)}
    <Topology key={topology.id} data={topology} initialFlowId={design.flowId} viewportControls />
    <p>Control effectiveness remains not assessed. A matching HTTP status alone does not establish that an assertion passed.</p>
  </>;
}
