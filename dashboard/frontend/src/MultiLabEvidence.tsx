import { useEffect, useId, useRef, useState } from 'react';
import { type EvidenceFormat } from './api';
import { EvidenceDetails } from './Results';
import { downloadBlob } from './download';
import {
  historicalLabs, isLab, isRunId, runKey, historicalTraceId, getMultiLabPage, getHistoricalDetail, getHistoricalExport,
  type HistoricalLab, type HistoricalRun, type HistoricalDetail, type HistoryFilter, type HistoryPage, type RunIdentity,
} from './multiLabApi';

const titles: Record<HistoricalLab, string> = {
  'lab-01': 'Control plane', 'lab-05': 'MCP tool authorization', 'lab-06': 'Exact approval',
  'lab-07': 'Context trust', 'lab-08': 'Correlated telemetry', 'lab-09': 'Emergency containment', 'lab-10': 'Retirement',
};
const labLabel = (lab: HistoricalLab) => lab.toUpperCase() + ' · ' + titles[lab];
const scopeLabel = (scope: HistoricalRun['validation_scope']) =>
  scope === 'legacy_http_report' ? 'Legacy HTTP report' : 'Native report pair';
const modeLabel = (mode: HistoricalRun['recorded_mode']) => ({
  not_recorded: 'Not recorded', scripted_reviewer: 'Scripted reviewer', guided_terminal_reviewer: 'Guided terminal reviewer',
  automated: 'Automated', guided: 'Guided', native: 'Native', native_with_collector_mirror: 'Native with Collector mirror requested',
})[mode];
const guidedLabel = (guided: boolean | null) => guided === null ? 'Not recorded' : guided ? 'Yes' : 'No';
const errorMessage = (error: unknown) => error instanceof Error && error.name !== 'AbortError' ?
  error.message : 'Request timed out or evidence is unavailable. Try again.';

function LabOptions({ all = false }: { all?: boolean }) {
  return <>{all && <option value="">All supported labs</option>}
    {historicalLabs.map(lab => <option key={lab} value={lab}>{labLabel(lab)}</option>)}</>;
}

function HistoricalDownloads({ identity }: { identity: RunIdentity }) {
  const controller = useRef<AbortController | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => () => { const active = controller.current; controller.current = null; active?.abort(); }, []);
  async function download(format: EvidenceFormat) {
    if (controller.current) return;
    const active = new AbortController();
    controller.current = active;
    setBusy(true);
    setError('');
    const timer = window.setTimeout(() => active.abort(), 10000);
    try {
      const blob = await getHistoricalExport(identity, format, active.signal);
      active.signal.throwIfAborted();
      downloadBlob(blob, `agent-range-${identity.lab_id}-${identity.run_id}.${format === 'json' ? 'json' : 'md'}`);
    } catch (error) {
      if (controller.current === active) setError(errorMessage(error));
    } finally {
      window.clearTimeout(timer);
      if (controller.current === active) { controller.current = null; setBusy(false); }
    }
  }
  return <>
    <div className="history-actions" role="group" aria-label="Export validated historical run">
      <button disabled={busy} onClick={() => void download('json')}>Download JSON</button>
      <button disabled={busy} onClick={() => void download('markdown')}>Download Markdown</button>
      {busy && <span role="status">Revalidating evidence…</span>}
    </div>
    {error && <p role="alert">{error}</p>}
  </>;
}

type DetailState = { kind: 'loading' } | { kind: 'error'; message: string } | { kind: 'ready'; detail: HistoricalDetail };
function Detail({ identity, onOpenTrace }: { identity: RunIdentity; onOpenTrace: (id: string) => void }) {
  const { lab_id, run_id } = identity;
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<DetailState>({ kind: 'loading' });
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 10000);
    getHistoricalDetail({ lab_id, run_id }, controller.signal)
      .then(detail => { if (active) setState({ kind: 'ready', detail }); })
      .catch(error => { if (active) setState({ kind: 'error', message: errorMessage(error) }); })
      .finally(() => window.clearTimeout(timer));
    return () => { active = false; controller.abort(); window.clearTimeout(timer); };
  }, [lab_id, run_id, attempt]);
  const detail = state.kind === 'ready' ? state.detail : null;
  const trace = detail && historicalTraceId(identity, detail);
  return <div className="history-detail">
    <h3>Validated run · {lab_id.toUpperCase()}</h3>
    <p className="evidence-id">Run <code>{run_id}</code></p>
    <div className="history-actions">
      <button disabled={state.kind === 'loading'} onClick={() => { setState({ kind: 'loading' }); setAttempt(a => a + 1); }}>
        Refresh evidence
      </button>
      {trace && <button onClick={() => onOpenTrace(trace)}>Open exact trace audit</button>}
    </div>
    {state.kind === 'loading' && <p role="status">Validating saved evidence…</p>}
    {state.kind === 'error' && <p role="alert">{state.message}</p>}
    {detail && <>
      <dl className="historical-metadata">
        <div><dt>Validation scope</dt><dd>{scopeLabel(detail.validation_scope)}</dd></div>
        <div><dt>Recorded mode</dt><dd>{modeLabel(detail.recorded_mode)}</dd></div>
        <div><dt>Guided</dt><dd>{guidedLabel(detail.guided)}</dd></div>
        <div><dt>Finished (UTC)</dt><dd><time dateTime={detail.evidence.finished_at}>{new Date(detail.evidence.finished_at).toISOString()}</time></dd></div>
        <div><dt>Recorded manifest SHA-256</dt><dd><code>{detail.evidence.manifest_sha256 ?? 'Unavailable'}</code></dd></div>
      </dl>
      <p>{detail.validation_scope === 'native_report_pair'
        ? 'Validated against the current native contract, including independent fixture observations. Matching HTTP status alone does not establish a passing assertion.'
        : 'Validated legacy HTTP report only. Native observation validation does not apply.'}
        {' '}Local structural consistency is not attested provenance or production assurance.</p>
      <HistoricalDownloads identity={identity}/>
      <EvidenceDetails view={detail.evidence} recordedMetadata={detail} />
    </>}
  </div>;
}

function RunRow({ run, expanded, toggle, onOpenTrace }: { run: HistoricalRun; expanded: boolean; toggle: () => void; onOpenTrace: (id: string) => void }) {
  const detailId = useId();
  return <li className="lab-card history-run" data-run={runKey(run)}>
    <div className="history-row">
      <button className="history-disclosure" aria-expanded={expanded} aria-controls={expanded ? detailId : undefined} onClick={toggle}>
        <span aria-hidden="true">{expanded ? '▾' : '▸'}</span> {labLabel(run.lab_id)}
        <small className="evidence-id"><code>{run.run_id}</code></small>
      </button>
      <span><b className={`evidence-status ${run.outcome}`}>{run.outcome.toUpperCase()}</b> · {run.passed_assertions}/{run.total_assertions} passed</span>
      <span><time dateTime={run.finished_at}>{new Date(run.finished_at).toLocaleString(undefined,
        { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' })}</time> UTC</span>
      <span>{scopeLabel(run.validation_scope)}<small className="evidence-id">{modeLabel(run.recorded_mode)} · Guided: {guidedLabel(run.guided)}</small>
        <small className={run.manifest_matches ? 'evidence-id' : 'evidence-id history-drift'}>
          {run.manifest_matches ? 'Manifest matches' : 'Manifest differs or unavailable'}
        </small></span>
    </div>
    {expanded && <div id={detailId}><Detail identity={run} onOpenTrace={onOpenTrace}/></div>}
  </li>;
}

const empty: HistoryFilter = { lab_id: '', outcome: '' };
type Request = { filter: HistoryFilter; cursors: [null, ...string[]] };
type PageState = { kind: 'loading' } | { kind: 'error'; message: string } | { kind: 'ready'; page: HistoryPage };

export default function MultiLabEvidence({ onOpenTrace }: { onOpenTrace: (id: string) => void }) {
  const id = useId();
  const [filter, setFilter] = useState<HistoryFilter>(empty);
  const [request, setRequest] = useState<Request>({ filter: empty, cursors: [null] });
  const [state, setState] = useState<PageState>({ kind: 'loading' });
  const [selected, setSelected] = useState<string | null>(null);
  const [lookupLab, setLookupLab] = useState<HistoricalLab>('lab-01');
  const [lookupId, setLookupId] = useState('');
  const [lookup, setLookup] = useState<{ identity: RunIdentity; attempt: number } | null>(null);
  const page = state.kind === 'ready' ? state.page : null;
  const loading = state.kind === 'loading';

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 15000);
    getMultiLabPage(request.filter, request.cursors.at(-1) ?? null, controller.signal)
      .then(page => { if (active) setState({ kind: 'ready', page }); })
      .catch(error => { if (active) setState({ kind: 'error', message: errorMessage(error) }); })
      .finally(() => window.clearTimeout(timer));
    return () => { active = false; controller.abort(); window.clearTimeout(timer); };
  }, [request]);
  function openPage(next: Request) { setState({ kind: 'loading' }); setSelected(null); setRequest(next); }

  return <section className="history" aria-labelledby={`${id}-heading`}>
    <div className="lab-heading history-heading">
      <h2 id={`${id}-heading`}>Multi-lab saved runs</h2>
      <button disabled={loading} onClick={() => openPage({ ...request, cursors: [null] })}>Refresh history</button>
    </div>
    <p>Read-only history for Labs 01 and 05–10. Pinning, retention and date filters remain in the separate Lab 01 archive. Native pairs are not included in that policy.</p>
    <form className="history-filters" onSubmit={event => { event.preventDefault(); openPage({ filter, cursors: [null] }); }}>
      <div><label htmlFor={`${id}-lab`}>Lab</label>
        <select id={`${id}-lab`} value={filter.lab_id} onChange={event => {
          const lab = event.currentTarget.value; setFilter({ ...filter, lab_id: isLab(lab) ? lab : '' });
        }}><LabOptions all/></select></div>
      <div><label htmlFor={`${id}-outcome`}>Outcome</label>
        <select id={`${id}-outcome`} value={filter.outcome} onChange={event => {
          const value = event.currentTarget.value;
          setFilter({ ...filter, outcome: value === 'pass' || value === 'fail' || value === 'error' ? value : '' });
        }}>
          <option value="">All outcomes</option><option value="pass">Pass</option><option value="fail">Fail</option><option value="error">Error</option>
        </select></div>
      <div className="history-actions">
        <button disabled={loading} type="submit">Apply filters</button>
        <button disabled={loading} type="button" onClick={() => { setFilter(empty); openPage({ filter: empty, cursors: [null] }); }}>Clear filters</button>
      </div>
    </form>
    <details className="lab-card historical-lookup">
      <summary>Look up an exact saved run</summary>
      <p>Exact lookup also works when the list exceeds its scan limits.</p>
      <form className="history-filters" onSubmit={event => {
        event.preventDefault();
        if (!isRunId(lookupId)) return;
        setSelected(null);
        setLookup(current => ({ identity: { lab_id: lookupLab, run_id: lookupId }, attempt: (current?.attempt ?? 0) + 1 }));
      }}>
        <div><label htmlFor={`${id}-lookup-lab`}>Run lab</label>
          <select id={`${id}-lookup-lab`} value={lookupLab} onChange={event => {
            if (isLab(event.currentTarget.value)) setLookupLab(event.currentTarget.value);
          }}><LabOptions/></select></div>
        <div className="historical-id-input"><label htmlFor={`${id}-lookup-id`}>Run ID (32 lowercase hex characters)</label>
          <input id={`${id}-lookup-id`} value={lookupId} onChange={event => setLookupId(event.currentTarget.value.trim())}
            pattern="[0-9a-f]{32}" maxLength={32} required/></div>
        <div className="history-actions"><button disabled={!isRunId(lookupId)} type="submit">Look up run</button>
          {lookup && <button type="button" onClick={() => setLookup(null)}>Clear lookup</button>}</div>
      </form>
      {lookup && <Detail key={runKey(lookup.identity) + '/' + lookup.attempt} identity={lookup.identity} onOpenTrace={onOpenTrace}/>}
    </details>
    {loading && <p role="status">Loading saved runs…</p>}
    {state.kind === 'error' && <p role="alert">{state.message}</p>}
    {page && <>
      <p className="history-counts" role="status"><strong>{page.matching_reports} matching runs</strong>
        <span>{page.counts.reduce((n, c) => n + c.invalid_reports, 0)} invalid or incomplete</span>
        <span>{page.counts.reduce((n, c) => n + c.pending_reports, 0)} awaiting run confirmation</span></p>
      <details className="lab-card historical-counts">
        <summary>Counts by lab (before outcome and page filters)</summary>
        <div className="evidence-table-wrap" tabIndex={0} role="region" aria-label="Report counts by lab">
          <table className="evidence-table">
            <thead><tr><th>Lab</th><th>Valid</th><th>Invalid</th><th>Pending</th></tr></thead>
            <tbody>{page.counts.map(count => <tr key={count.lab_id}><td>{labLabel(count.lab_id)}</td>
              <td>{count.valid_reports}</td><td>{count.invalid_reports}</td><td>{count.pending_reports}</td></tr>)}</tbody>
          </table>
        </div>
      </details>
      {page.runs.length ? <ul className="history-list">
        {page.runs.map(run => <RunRow key={runKey(run)} run={run} expanded={selected === runKey(run)} onOpenTrace={onOpenTrace}
          toggle={() => { setLookup(null); setSelected(current => current === runKey(run) ? null : runKey(run)); }}/>)}
      </ul> : <p>No validated saved runs match this page.</p>}
      {(page.next_cursor || request.cursors.length > 1) && <div className="history-actions" role="group" aria-label="Multi-lab evidence pages">
        <button disabled={request.cursors.length === 1} onClick={() => {
          const [first, ...rest] = request.cursors;
          openPage({ ...request, cursors: [first, ...rest.slice(0, -1)] });
        }}>Previous</button>
        <span>Page {request.cursors.length}</span>
        <button disabled={!page.next_cursor} onClick={() => {
          if (page.next_cursor) openPage({ ...request, cursors: [...request.cursors, page.next_cursor] });
        }}>Next</button>
      </div>}
    </>}
  </section>;
}
