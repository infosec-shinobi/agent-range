import { useEffect, useId, useRef, useState } from 'react';
import {
  EvidenceHistoryError, getEvidenceExport, getEvidencePage,
  type EvidenceFormat, type EvidencePage, type HistoryFilters, type SavedRun,
} from './api';
import Results from './Results';
import { pinEvidence } from './retentionApi';
import { downloadBlob } from './download';
import MultiLabEvidence from './MultiLabEvidence';

const emptyFilters: HistoryFilters = { lab_id: '', outcome: '', from_date: '', to_date: '' };
type PageRequest = { filters: HistoryFilters; cursors: [null, ...string[]] };
type LoadState = { kind: 'loading' } | { kind: 'ready'; page: EvidencePage } | { kind: 'error'; message: string };

function ExportActions({ runId }: { runId: string }) {
  const active = useRef<AbortController | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  useEffect(() => () => {
    const controller = active.current;
    active.current = null;
    controller?.abort();
  }, []);

  async function download(format: EvidenceFormat) {
    if (active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setError(false);
    setBusy(true);
    const timeout = window.setTimeout(() => controller.abort(), 5000);
    try {
      const contents = await getEvidenceExport(runId, format, controller.signal);
      controller.signal.throwIfAborted();
      downloadBlob(contents, `agent-range-${runId}.${format === 'json' ? 'json' : 'md'}`);
    } catch {
      if (active.current === controller) setError(true);
    } finally {
      window.clearTimeout(timeout);
      if (active.current === controller) {
        active.current = null;
        setBusy(false);
      }
    }
  }

  return <>
    <div className="history-actions">
      <button disabled={busy} onClick={() => void download('json')}>Download JSON</button>
      <button disabled={busy} onClick={() => void download('markdown')}>Download Markdown</button>
    </div>
    {busy && <p role="status">Preparing download…</p>}
    {error && <p role="alert">The evidence download is unavailable. Check the saved run and try again.</p>}
  </>;
}

function HistoryRun({ run, expanded, toggle }: { run: SavedRun; expanded: boolean; toggle: () => void }) {
  const detailId = useId();
  const pinRequest = useRef<AbortController | null>(null);
  const [pinned, setPinned] = useState(run.pinned ?? null);
  const [pinBusy, setPinBusy] = useState(false);
  const [pinError, setPinError] = useState(false);

  useEffect(() => () => {
    const active = pinRequest.current;
    pinRequest.current = null;
    active?.abort();
  }, []);

  async function changePin() {
    if (pinned === null || pinRequest.current) return;
    const controller = new AbortController();
    pinRequest.current = controller;
    setPinError(false);
    setPinBusy(true);
    try {
      await pinEvidence(run.run_id, !pinned, controller.signal);
      controller.signal.throwIfAborted();
      setPinned(!pinned);
    } catch {
      if (pinRequest.current === controller) setPinError(true);
    } finally {
      if (pinRequest.current === controller) {
        pinRequest.current = null;
        setPinBusy(false);
      }
    }
  }

  return <li className="lab-card history-run" data-run={run.run_id}>
    <div className="history-row">
      <button className="history-disclosure" aria-expanded={expanded} aria-controls={expanded ? detailId : undefined}
        onClick={toggle}>
        <span aria-hidden="true">{expanded ? '▾' : '▸'}</span> Run <code>{run.run_id}</code>
        {pinned && <span className="pin-label">Pinned</span>}
      </button>
      <span><b className={`evidence-status ${run.outcome}`}>{run.outcome.toUpperCase()}</b> · {run.passed_assertions}/{run.total_assertions} passed</span>
      <span>{run.lab_id.toUpperCase()} · <time dateTime={run.finished_at}>
        {new Date(run.finished_at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' })}
      </time> UTC</span>
      <span className={run.manifest_matches ? undefined : 'history-drift'}>
        {run.manifest_matches ? 'Manifest matches' : 'Manifest differs or is unavailable'}
      </span>
    </div>
    {expanded && <div id={detailId} className="history-detail">
      <div className="history-actions">
        {pinned === null ? <span>Pin status unavailable</span> : <button disabled={pinBusy}
          onClick={() => void changePin()}>{pinBusy ? 'Saving pin…' : pinned ? 'Unpin run' : 'Pin run'}</button>}
        <ExportActions runId={run.run_id} />
      </div>
      {pinError && <p role="alert">The pin change could not be confirmed. Refresh history before trying again.</p>}
      <Results runId={run.run_id} initiallyExpanded timeZone="UTC" showRelationships archiveOnly />
    </div>}
  </li>;
}

function LegacyEvidence() {
  const formId = useId();
  const [filters, setFilters] = useState<HistoryFilters>(emptyFilters);
  const [request, setRequest] = useState<PageRequest>({ filters: emptyFilters, cursors: [null] });
  const [load, setLoad] = useState<LoadState>({ kind: 'loading' });
  const [labIds, setLabIds] = useState<string[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const invalidRange = !!(filters.from_date && filters.to_date && filters.from_date > filters.to_date);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const timer = window.setTimeout(() => controller.abort(), 8000);
    getEvidencePage(request.filters, request.cursors.at(-1) ?? null, controller.signal)
      .then(page => {
        if (active) {
          setLabIds(page.lab_ids);
          setLoad({ kind: 'ready', page });
        }
      })
      .catch(error => {
        if (active) setLoad({ kind: 'error', message: error instanceof EvidenceHistoryError ? error.message : 'Saved run evidence is unavailable.' });
      })
      .finally(() => window.clearTimeout(timer));
    return () => {
      active = false;
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [request]);

  function openPage(next: PageRequest) {
    setLoad({ kind: 'loading' });
    setSelected(null);
    setRequest(next);
  }

  const page = load.kind === 'ready' ? load.page : null;
  const cursor = page?.next_cursor;
  const loading = load.kind === 'loading';
  return <section className="history" aria-labelledby="history-heading">
    <div className="lab-heading history-heading">
      <h2 id="history-heading">Saved runs</h2>
      <button disabled={loading} onClick={() => openPage({ ...request, cursors: [null] })}>Refresh history</button>
    </div>
    <form className="history-filters" onSubmit={event => {
      event.preventDefault();
      if (!invalidRange) openPage({ filters, cursors: [null] });
    }}>
      <div>
        <label htmlFor={`${formId}-lab`}>Lab</label>
        <select id={`${formId}-lab`} value={filters.lab_id} onChange={event => setFilters({ ...filters, lab_id: event.currentTarget.value })}>
          <option value="">All labs</option>
          {labIds.map(lab => <option key={lab} value={lab}>{lab.toUpperCase()}</option>)}
        </select>
      </div>
      <div>
        <label htmlFor={`${formId}-outcome`}>Outcome</label>
        <select id={`${formId}-outcome`} value={filters.outcome} onChange={event => {
          const outcome = event.currentTarget.value;
          setFilters({ ...filters, outcome: outcome === 'pass' || outcome === 'fail' || outcome === 'error' ? outcome : '' });
        }}>
          <option value="">All outcomes</option>
          <option value="pass">Pass</option>
          <option value="fail">Fail</option>
          <option value="error">Error</option>
        </select>
      </div>
      <div>
        <label htmlFor={`${formId}-from`}>Finished from (UTC)</label>
        <input id={`${formId}-from`} type="date" value={filters.from_date}
          onChange={event => setFilters({ ...filters, from_date: event.currentTarget.value })} />
      </div>
      <div>
        <label htmlFor={`${formId}-to`}>Finished through (UTC)</label>
        <input id={`${formId}-to`} type="date" value={filters.to_date}
          onChange={event => setFilters({ ...filters, to_date: event.currentTarget.value })} />
      </div>
      <div className="history-actions">
        <button type="submit" disabled={loading || invalidRange}>Apply filters</button>
        <button type="button" disabled={loading} onClick={() => {
          setFilters(emptyFilters);
          openPage({ filters: emptyFilters, cursors: [null] });
        }}>Clear filters</button>
      </div>
    </form>
    {invalidRange && <p role="alert">The end date must be on or after the start date.</p>}
    {loading && <p role="status">Loading saved runs…</p>}
    {load.kind === 'error' && <p role="alert">{load.message}</p>}
    {page && <>
      <p className="history-counts" role="status">
        <span>{page.matching_reports} matching {page.matching_reports === 1 ? 'run' : 'runs'}</span>
        {page.invalid_reports > 0 && <span>{page.invalid_reports} invalid {page.invalid_reports === 1 ? 'report' : 'reports'}</span>}
        {page.pending_reports > 0 && <span>{page.pending_reports} awaiting runner confirmation</span>}
      </p>
      {page.runs.length > 0 ? <ul className="history-list">
        {page.runs.map(run => <HistoryRun key={run.run_id} run={run} expanded={selected === run.run_id}
          toggle={() => setSelected(current => current === run.run_id ? null : run.run_id)} />)}
      </ul> : <p>No saved runs match this page.</p>}

      {(cursor || request.cursors.length > 1) && <div className="history-actions" role="group" aria-label="Evidence pages">
        <button disabled={request.cursors.length === 1} onClick={() => {
          const [first, ...rest] = request.cursors;
          openPage({ ...request, cursors: [first, ...rest.slice(0, -1)] });
        }}>Previous</button>
        <span>Page {request.cursors.length}</span>
        <button disabled={!cursor} onClick={() => {
          if (cursor) openPage({ ...request, cursors: [...request.cursors, cursor] });
        }}>Next</button>
      </div>}
    </>}
  </section>;
}


export default function Evidence({ onOpenTrace }: { onOpenTrace: (id: string) => void }) {
  const [scope, setScope] = useState<'multi' | 'legacy'>('multi');
  return <>
    <div className="history-actions evidence-scope" role="group" aria-label="Evidence archive scope">
      <button aria-pressed={scope === 'multi'} onClick={() => setScope('multi')}>Multi-lab history</button>
      <button aria-pressed={scope === 'legacy'} onClick={() => setScope('legacy')}>Lab 01 archive &amp; pins</button>
    </div>
    {scope === 'multi' ? <MultiLabEvidence onOpenTrace={onOpenTrace}/> : <LegacyEvidence/>}
  </>;
}
