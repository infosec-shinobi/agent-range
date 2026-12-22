import { useEffect, useState } from 'react';
import { assertionOutcomes, getRunEvidence, type RunEvidence } from './api';
import EvidenceRelationships from './features/evidence/EvidenceRelationships';
import type { Metadata } from './multiLabApi';
import LabVisualization from './features/lab-visualization/LabVisualization';

export default function Results({ runId, initiallyExpanded = false, timeZone, showRelationships = false, archiveOnly = false, expectedLab, onEvidence }: {
  runId: string;
  initiallyExpanded?: boolean;
  timeZone?: 'UTC';
  showRelationships?: boolean;
  archiveOnly?: boolean;
  expectedLab?: string;
  onEvidence?: (view: RunEvidence | null) => void;
}) {
  const [view, setView] = useState<RunEvidence | null>(null);
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [expanded, setExpanded] = useState(initiallyExpanded);
  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    setView(null);
    onEvidence?.(null);
    setError(false);
    const timer = window.setTimeout(() => controller.abort(), 5000);
    getRunEvidence(runId, controller.signal, archiveOnly, expectedLab)
      .then(result => {
        if (!active) return;
        setView(result);
        onEvidence?.(result);
      })
      .catch(() => { if (active) setError(true); })
      .finally(() => window.clearTimeout(timer));
    return () => {
      active = false;
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [runId, attempt, archiveOnly, expectedLab, onEvidence]);

  return <details className="lab-card evidence-panel" open={expanded} onToggle={event => setExpanded(event.currentTarget.open)}>
    <summary>
      <strong>Validated evidence</strong>{' '}
      {view && <span className={`evidence-status ${view.outcome}`}>
        {view.outcome.toUpperCase()} · {view.scenarios.filter(scenario => scenario.outcome === 'pass').length}/{view.scenarios.length} passed
      </span>}
      <small className="evidence-id">
        Run {runId}{view && <> · <time dateTime={view.finished_at}>
          {new Date(view.finished_at).toLocaleString(undefined, timeZone ? { timeZone, timeZoneName: 'short' } : undefined)}
        </time></>}
      </small>
    </summary>
    <button onClick={() => { setView(null); setError(false); setAttempt(current => current + 1); }}>Refresh evidence</button>
    {error ? <p role="alert">Evidence unavailable or invalid. Inspect the local report.</p> : !view ? <p role="status">Loading evidence…</p> : <>
      <EvidenceDetails view={view} showRelationships={showRelationships} recordedMetadata={expectedLab==='lab-06'&&!archiveOnly?{validation_scope:'native_report_pair',recorded_mode:'scripted_reviewer',guided:false}:(expectedLab==='lab-07'||expectedLab==='lab-09'||expectedLab==='lab-10')&&!archiveOnly?{validation_scope:'native_report_pair',recorded_mode:'automated',guided:false}:expectedLab==='lab-08'&&!archiveOnly?{validation_scope:'native_report_pair',recorded_mode:'native',guided:false}:undefined} />
    </>}
  </details>;
}

export function EvidenceDetails({ view, showRelationships = false, initialScenarioId, recordedMetadata }: { view: RunEvidence; showRelationships?: boolean; initialScenarioId?: string; recordedMetadata?: Metadata }) {
  return <>
      <h3 className={`evidence-status ${view.outcome}`}>{view.outcome.toUpperCase()} — {view.reason}</h3>
      <p>Evidence exit code: {view.exit_code} · Cleanup: {view.cleanup} · Duration: {(view.duration_ms / 1000).toFixed(1)}s</p>
      <p>{view.manifest_matches ? 'Current manifest matches evidence.' : 'Manifest differs or was unavailable at execution; current coverage not established.'}</p>
      <div className="lab-stats">
        {assertionOutcomes.map(outcome => <span key={outcome} className={`evidence-status ${outcome}`}>
          <strong>{view.scenarios.filter(scenario => scenario.outcome === outcome).length}</strong> {outcome.replace('_', ' ')}
        </span>)}
      </div>
      {view.scenarios.length === 0 && <p>No scenario results recorded.</p>}
      <div className="evidence-table-wrap" role="region" aria-label="Scrollable assertion results" tabIndex={0}>
        <table className="evidence-table">
          <thead><tr><th>Assertion</th><th>Result</th><th>Expected HTTP</th><th>Actual HTTP</th><th>Controls</th></tr></thead>
          <tbody>
            {view.scenarios.map(scenario => <tr key={scenario.scenario}>
              <td>{scenario.scenario}<small className="evidence-id">{scenario.reason}</small></td>
              <td><span className={`evidence-status ${scenario.outcome}`}>{scenario.outcome.toUpperCase().replace('_', ' ')}</span></td>
              <td>{scenario.expected}</td><td>{scenario.actual ?? '—'}</td><td>{scenario.controls.join(', ')}</td>
            </tr>)}
          </tbody>
        </table>
      </div>
      <LabVisualization view={view} initialScenarioId={initialScenarioId} recordedMetadata={recordedMetadata} />
      {showRelationships && <EvidenceRelationships key={view.run_id} evidence={view} />}
      <details>
        <summary>Canonical control context ({view.controls.length} mapped)</summary>
        {view.controls.map(control => <div key={control.id} className="control-detail">
          <strong>{control.id} — {control.name}</strong><p>{control.objective}</p><small>Enforcement: {control.enforcement_point}</small>
        </div>)}
      </details>
      <p>Mappings include planned and unexecuted assertions. Current catalog labels are contextual. Control effectiveness not assessed; no compliance claim.</p>
    </>;
}
