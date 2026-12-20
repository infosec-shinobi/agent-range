import { Fragment, useEffect, useId, useState } from 'react';
import {
  CoverageError, coverageStates, getControlCoverage,
  type AssertionReference, type ControlCoverage, type CoverageState, type CoverageView,
} from './api';
import Results from './Results';

const coverageLabels: Record<CoverageState, string> = {
  assertions_passed: 'Mapped assertions passed',
  assertion_failed: 'Assertion failed',
  incomplete: 'Incomplete',
  untested: 'Untested',
};

type LoadState = { kind: 'loading' } | { kind: 'ready'; coverage: CoverageView } | { kind: 'error'; message: string };

function RunReference({ label, result, expanded, onToggle }: {
  label: string;
  result: AssertionReference;
  expanded: boolean;
  onToggle: () => void;
}) {
  const id = useId();
  const at = result.finished_at ?? result.recorded_at;

  return <div className="scorecard-reference">
    <div>
      <strong>{label}</strong>
      <p>
        <span className={`evidence-status ${result.outcome}`}>{result.outcome.toUpperCase().replace('_', ' ')}</span>
        {' · '}Expected HTTP {result.expected} · Actual {result.actual === null ? '—' : `HTTP ${result.actual}`}
      </p>
      <p>{result.finished_at ? 'Finished' : 'Reported'} <time dateTime={at}>{new Date(at).toLocaleString()}</time></p>
      <p>Run <code>{result.run_id}</code></p>
    </div>
    <button aria-expanded={expanded} aria-controls={expanded ? id : undefined} onClick={onToggle}>
      {expanded ? 'Hide run evidence' : 'View run evidence'}
    </button>
    {expanded && <div id={id} className="scorecard-run-evidence">
      <Results key={result.run_id} runId={result.run_id} initiallyExpanded archiveOnly />
    </div>}
  </div>;
}

function ControlDetails({ control, id }: { control: ControlCoverage; id: string }) {
  const [expandedReference, setExpandedReference] = useState<string | null>(null);
  const toggle = (referenceId: string) => setExpandedReference(current => current === referenceId ? null : referenceId);

  return <section id={id} className="scorecard-detail" aria-label={`${control.id} drilldown`}>
    <p>{control.objective}</p>
    <p><strong>Enforcement point</strong> {control.enforcement_point}</p>
    {control.scenarios.length === 0 && <p>No lab scenarios are mapped to this control.</p>}
    {control.scenarios.map(test => {
      const key = `${test.lab_id}/${test.scenario_id}`;
      const attemptKey = `${key}/attempt`;
      const resultKey = `${key}/result`;
      const resultIsEarlier = test.latest_result && test.latest_result.run_id !== test.latest_attempt?.run_id;
      return <article key={key} className="scorecard-scenario">
        <h3>{test.title}</h3>
        <small>{test.lab_id} · <code>{test.scenario_id}</code></small>
        {test.latest_attempt ? <RunReference
          label="Latest attempt"
          result={test.latest_attempt}
          expanded={expandedReference === attemptKey}
          onToggle={() => toggle(attemptKey)}
        /> : <p>Expected HTTP {test.expected_http_status} · No recorded attempt</p>}
        {test.latest_result && resultIsEarlier && <RunReference
          label="Last completed assertion"
          result={test.latest_result}
          expanded={expandedReference === resultKey}
          onToggle={() => toggle(resultKey)}
        />}
      </article>;
    })}
  </section>;
}

export default function Controls() {
  const detailId = useId();
  const searchId = useId();
  const filterId = useId();
  const [load, setLoad] = useState<LoadState>({ kind: 'loading' });
  const [refresh, setRefresh] = useState(0);
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState<CoverageState | 'all'>('all');
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const timer = window.setTimeout(() => controller.abort(), 8000);
    getControlCoverage(controller.signal)
      .then(coverage => { if (active) setLoad({ kind: 'ready', coverage }); })
      .catch(error => {
        if (active) setLoad({ kind: 'error', message: error instanceof CoverageError ? error.message : 'Control coverage is unavailable.' });
      })
      .finally(() => window.clearTimeout(timer));
    return () => {
      active = false;
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [refresh]);

  const coverage = load.kind === 'ready' ? load.coverage : null;
  const term = query.trim().toLowerCase();
  const rows = coverage?.controls.filter(control =>
    (filter === 'all' || control.coverage === filter) &&
    `${control.id} ${control.name}`.toLowerCase().includes(term),
  );

  return <section className="scorecard" aria-labelledby="scorecard-heading">
    <div className="lab-heading scorecard-heading">
      <h2 id="scorecard-heading">Control scorecard</h2>
      <button disabled={load.kind === 'loading'} onClick={() => {
        setLoad({ kind: 'loading' });
        setRefresh(value => value + 1);
      }}>Refresh coverage</button>
    </div>
    <p>Current control definitions are shown with mapped assertions for the current lab manifest. Historical assertions do not validate expanded objectives. Control effectiveness is unassessed.</p>
    {load.kind === 'loading' && <p role="status">Loading control coverage…</p>}
    {load.kind === 'error' && <p role="alert" className="scorecard-error">{load.message}</p>}

    {coverage && rows && <>
      <dl className="scorecard-overview">
        {coverageStates.map(state => <div key={state} data-coverage={state}>
          <dt>{coverageLabels[state]}</dt>
          <dd>{coverage.controls.filter(control => control.coverage === state).length}</dd>
        </div>)}
      </dl>
      <p className="scorecard-sources">
        <span title={coverage.catalog_sha256}>Current catalog v{coverage.catalog_schema_version}</span>
        <span>{coverage.matching_reports} matching {coverage.matching_reports === 1 ? 'report' : 'reports'}</span>
        {coverage.manifest_mismatch_reports > 0 && <span>{coverage.manifest_mismatch_reports} manifest mismatch</span>}
        {coverage.invalid_reports > 0 && <span>{coverage.invalid_reports} invalid</span>}
        {coverage.pending_reports > 0 && <span>{coverage.pending_reports} pending</span>}
      </p>
      <div className="scorecard-filters">
        <div>
          <label htmlFor={searchId}>Search controls</label>
          <input id={searchId} type="search" value={query} placeholder="ID or name" onChange={event => {
            setQuery(event.currentTarget.value);
            setSelected(null);
          }} />
        </div>
        <div>
          <label htmlFor={filterId}>Coverage</label>
          <select id={filterId} value={filter} onChange={event => {
            const state = coverageStates.find(value => value === event.currentTarget.value);
            setFilter(state ?? 'all');
            setSelected(null);
          }}>
            <option value="all">All states</option>
            {coverageStates.map(state => <option key={state} value={state}>{coverageLabels[state]}</option>)}
          </select>
        </div>
      </div>
      <p role="status">{rows.length} of {coverage.controls.length} controls</p>
      {rows.length === 0 ? <p>No controls match your filters.</p> : <div className="scorecard-table-wrap">
        <table className="scorecard-table" aria-label="Control coverage">
          <thead><tr><th scope="col">Control</th><th scope="col">Latest coverage</th><th scope="col">Tests</th></tr></thead>
          <tbody>
            {rows.map(control => {
              const expanded = selected === control.id;
              return <Fragment key={control.id}>
                <tr data-control={control.id} data-selected={expanded || undefined}>
                  <th scope="row">
                    <button className="scorecard-disclosure" aria-expanded={expanded} aria-controls={expanded ? detailId : undefined}
                      onClick={() => setSelected(expanded ? null : control.id)}>
                      <span aria-hidden="true" className="scorecard-caret">{expanded ? '▾' : '▸'}</span>
                      <code>{control.id}</code>
                      <span>{control.name}</span>
                    </button>
                  </th>
                  <td><span className="scorecard-coverage" data-coverage={control.coverage}>{coverageLabels[control.coverage]}</span></td>
                  <td>{control.scenarios.length}</td>
                </tr>
                {expanded && <tr className="scorecard-detail-row">
                  <td colSpan={3}><ControlDetails control={control} id={detailId} /></td>
                </tr>}
              </Fragment>;
            })}
          </tbody>
        </table>
      </div>}
    </>}
  </section>;
}
