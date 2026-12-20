import { useEffect, useRef, useState } from 'react';
import {
  activateRetention, cleanUpEvidence, getRetentionPreview, getSettings, protectionLabels, reasonLabels,
  RetentionRequestError, samePolicy, saveRetentionPolicy,
  type CleanupResult, type PlannedRun, type RetentionPolicy, type RetentionPreview, type SettingsSnapshot,
} from './retentionApi';

type PolicyDraft = Omit<RetentionPolicy, 'max_saved_runs' | 'max_age_days'> & { max_saved_runs: string; max_age_days: string };
type Confirmation = 'activate' | 'cleanup';
type Operation = 'load' | 'preview' | 'save' | Confirmation;

const pendingText: Record<Operation, string> = {
  load: 'Loading settings…', preview: 'Refreshing preview…', save: 'Saving policy…',
  activate: 'Activating automatic cleanup…', cleanup: 'Removing eligible reports…',
};
const errorText: Record<Operation, string> = {
  load: 'Settings could not be loaded.',
  preview: 'The retention preview is unavailable.',
  save: 'The save could not be confirmed. Reload settings to check the saved policy.',
  activate: 'Activation could not be confirmed. Reload settings to check the policy.',
  cleanup: 'Cleanup could not be confirmed. Refresh the preview and check the retention audit log.',
};

function draftFor(policy: RetentionPolicy): PolicyDraft {
  return { ...policy, max_saved_runs: String(policy.max_saved_runs ?? ''), max_age_days: String(policy.max_age_days ?? '') };
}

function parseLimit(text: string) {
  const value = text.trim();
  if (!value) return null;
  const count = Number(value);
  return /^[0-9]+$/.test(value) && Number.isSafeInteger(count) && count > 0 ? count : undefined;
}

function parsePolicy(draft: PolicyDraft): RetentionPolicy | null {
  const count = parseLimit(draft.max_saved_runs);
  const age = parseLimit(draft.max_age_days);
  return count === undefined || age === undefined ? null : { ...draft, max_saved_runs: count, max_age_days: age };
}

function diskSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KiB`;
  return `${(bytes / 1024 ** 2).toFixed(1)} MiB`;
}

function PreviewTable({ title, rows, pinned, protectedRows = false }: {
  title: string;
  rows: PlannedRun[];
  pinned: Set<string>;
  protectedRows?: boolean;
}) {
  if (!rows.length) return null;
  return <div className="retention-table-wrap" role="region" aria-label={title} tabIndex={0}>
    <table className="retention-table">
      <caption>{title} ({rows.length})</caption>
      <thead>
        <tr><th scope="col">Run</th><th scope="col">Finished (UTC)</th><th scope="col">Outcome</th>
          <th scope="col">Policy match</th>{protectedRows && <th scope="col">Protection</th>}</tr>
      </thead>
      <tbody>{rows.map(run => <tr key={run.run_id}>
        <th scope="row"><code>{run.run_id}</code>{pinned.has(run.run_id) && <span className="pin-label">Pinned</span>}</th>
        <td><time dateTime={run.finished_at}>{new Date(run.finished_at).toLocaleString(undefined, {
          dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC',
        })}</time></td>
        <td className={`evidence-status ${run.outcome}`}>{run.outcome.toUpperCase()}</td>
        <td>{run.reasons.map(reason => reasonLabels[reason]).join(', ')}</td>
        {protectedRows && <td>{run.protections.map(protection => protectionLabels[protection]).join(', ')}</td>}
      </tr>)}</tbody>
    </table>
  </div>;
}

export default function Settings() {
  const request = useRef<AbortController | null>(null);
  const cancelConfirmation = useRef<HTMLButtonElement>(null);
  const reviewTrigger = useRef<HTMLButtonElement | null>(null);
  const [saved, setSaved] = useState<SettingsSnapshot | null>(null);
  const [draft, setDraft] = useState<PolicyDraft | null>(null);
  const [preview, setPreview] = useState<RetentionPreview | null>(null);
  const [operation, setOperation] = useState<Operation | null>('load');
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [result, setResult] = useState<CleanupResult | null>(null);

  async function perform(kind: Operation, work: (signal: AbortSignal) => Promise<void>) {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setOperation(kind);
    reviewTrigger.current = null;
    setConfirmation(null);
    setError('');
    setNotice('');
    const timer = kind === 'load' || kind === 'preview' ? window.setTimeout(() => controller.abort(), 10000) : undefined;
    try {
      await work(controller.signal);
    } catch (failure) {
      if (request.current !== controller) return;
      if (failure instanceof RetentionRequestError && failure.kind === 'limit') {
        setError('The archive exceeds the retention scan limits.');
      } else if (failure instanceof RetentionRequestError && failure.kind === 'conflict') {
        setError(kind === 'save'
          ? 'The policy changed or settings are busy. Reload settings before saving.'
          : 'The preview changed or a run is active. Refresh the preview before proceeding.');
      } else {
        setError(errorText[kind]);
      }
    } finally {
      window.clearTimeout(timer);
      if (request.current === controller) {
        request.current = null;
        setOperation(null);
      }
    }
  }

  async function refreshPreview(revision: number, signal: AbortSignal) {
    setPreview(null);
    try {
      const next = await getRetentionPreview(signal);
      signal.throwIfAborted();
      if (next.settings_revision !== revision) {
        setError('The preview belongs to a different policy revision. Reload settings to continue.');
        return;
      }
      setPreview(next);
    } catch (failure) {
      signal.throwIfAborted();
      setError(failure instanceof RetentionRequestError && failure.kind === 'limit'
        ? 'The archive exceeds the retention scan limits.' : errorText.preview);
    }
  }

  async function load(signal: AbortSignal) {
    setPreview(null);
    const current = await getSettings(signal);
    signal.throwIfAborted();
    setSaved(current);
    setDraft(draftFor(current.evidence_retention));
    await refreshPreview(current.revision, signal);
  }

  useEffect(() => {
    void perform('load', load);
    return () => {
      const controller = request.current;
      request.current = null;
      controller?.abort();
    };
  }, []);

  useEffect(() => {
    if (confirmation) cancelConfirmation.current?.focus();
    else if (reviewTrigger.current) {
      reviewTrigger.current.focus();
      reviewTrigger.current = null;
    }
  }, [confirmation]);

  const policy = draft && parsePolicy(draft);
  const dirty = !!(saved && (!policy || !samePolicy(saved.evidence_retention, policy)));
  const ready = !operation && !dirty && !!preview?.preview_token;
  const pinned = new Set(preview?.pinned_run_ids);
  const candidateCount = preview?.candidates.length ?? 0;
  const reportLabel = candidateCount === 1 ? 'report' : 'reports';

  function edit(change: Partial<PolicyDraft>) {
    setDraft(current => current && { ...current, ...change });
    setConfirmation(null);
    setNotice('');
  }

  function save() {
    if (!saved || !policy || !dirty) return;
    void perform('save', async signal => {
      setPreview(null);
      const current = await saveRetentionPolicy(saved, policy, signal);
      signal.throwIfAborted();
      setSaved(current);
      setDraft(draftFor(current.evidence_retention));
      setNotice(`Policy revision ${current.revision} saved.`);
      setOperation('preview');
      await refreshPreview(current.revision, signal);
    });
  }

  function confirm(kind: Confirmation) {
    if (!ready || !preview || confirmation !== kind) return;
    void perform(kind, async signal => {
      setPreview(null);
      if (kind === 'activate') {
        const current = await activateRetention(preview, signal);
        signal.throwIfAborted();
        setPreview(current);
        setNotice(`Automatic cleanup is active for revision ${current.settings_revision}.`);
      } else {
        setResult(null);
        const cleanup = await cleanUpEvidence(preview, signal);
        signal.throwIfAborted();
        setResult(cleanup);
        setOperation('preview');
        await refreshPreview(preview.settings_revision, signal);
      }
    });
  }

  return <section className="retention-settings" aria-labelledby="retention-heading">
    <div className="lab-heading">
      <h2 id="retention-heading">Lab 01 evidence retention</h2>
      <button disabled={!!operation} onClick={() => void perform('load', load)}>Reload settings</button>
    </div>
    <p>Policy, pins, storage totals and cleanup below apply only to the legacy Lab 01 archive. Native Labs 05–10 retain both evidence and observation files and are excluded from automatic and manual cleanup.</p>
    {operation && <p role="status">{pendingText[operation]}</p>}
    {notice && <p role="status">{notice}</p>}
    {error && <p role="alert" className="retention-error">{error}</p>}
    <div className="retention-panels">
      {saved && draft && <form className="lab-card retention-policy" onSubmit={event => { event.preventDefault(); save(); }}>
        <h3>Policy</h3>
        <fieldset disabled={!!operation}>
          <div className="retention-limits">
            <label>Maximum saved runs
              <input inputMode="numeric" value={draft.max_saved_runs} placeholder="Unlimited"
                onChange={event => edit({ max_saved_runs: event.currentTarget.value })} />
            </label>
            <label>Maximum age (days)
              <input inputMode="numeric" value={draft.max_age_days} placeholder="Unlimited"
                onChange={event => edit({ max_age_days: event.currentTarget.value })} />
            </label>
          </div>
          <p>Leave a limit blank for unlimited retention. Protected runs may exceed the run target.</p>
          <label className="retention-check">
            <input type="checkbox" checked={draft.preserve_failed_runs}
              onChange={event => edit({ preserve_failed_runs: event.currentTarget.checked })} /> Preserve failed and errored runs
          </label>
          <label className="retention-check">
            <input type="checkbox" checked={draft.preserve_pinned_runs}
              onChange={event => edit({ preserve_pinned_runs: event.currentTarget.checked })} /> Preserve pinned runs
          </label>
          <label className="retention-check">
            <input type="checkbox" checked={draft.enabled}
              onChange={event => edit({ enabled: event.currentTarget.checked })} /> Allow automatic cleanup after confirmed Lab 01 dashboard runs
          </label>
          <div className="retention-actions">
            <button type="submit" disabled={!dirty || !policy}>Save policy</button>
            {dirty && <button type="button" onClick={() => edit(draftFor(saved.evidence_retention))}>Discard changes</button>}
          </div>
          {!policy && <p role="alert">Enter a positive whole number or leave the limit blank.</p>}
        </fieldset>
      </form>}

      {preview && <section className="lab-card retention-storage" aria-labelledby="retention-storage-heading">
        <h3 id="retention-storage-heading">Lab 01 evidence storage</h3>
        <dl>
          <div><dt>Validated reports</dt><dd>{preview.saved_reports}</dd></div>
          <div><dt>Validated storage</dt><dd>{diskSize(preview.saved_bytes)}</dd></div>
          <div><dt>Pinned runs</dt><dd>{preview.pinned_run_ids.length}</dd></div>
          <div><dt>Protected candidates</dt><dd>{preview.protected.length}</dd></div>
          {preview.invalid_reports > 0 && <div><dt>Invalid reports</dt><dd>{preview.invalid_reports}</dd></div>}
          {preview.pending_reports > 0 && <div><dt>Awaiting confirmation</dt><dd>{preview.pending_reports}</dd></div>}
        </dl>
        <p>Automatic cleanup <strong>{preview.automatic_active ? 'Active' : 'Inactive'}</strong> · Revision {preview.settings_revision}</p>
      </section>}
    </div>
    {saved && <section className="lab-card retention-preview" aria-labelledby="retention-preview-heading">
      <div className="retention-actions retention-preview-heading">
        <h3 id="retention-preview-heading">Cleanup preview</h3>
        <button disabled={!!operation} onClick={() => void perform('preview', signal => refreshPreview(saved.revision, signal))}>
          Refresh preview
        </button>
      </div>
      {result && <div className="retention-result" role="status">
        <strong>Last cleanup</strong>
        <p>Removed {result.removed_run_ids.length} {result.removed_run_ids.length === 1 ? 'report' : 'reports'}.
          {' '}{result.failed_run_ids.length} {result.failed_run_ids.length === 1 ? 'removal' : 'removals'} failed.</p>
        {result.failed_run_ids.length > 0 && <p>Failed run IDs: {result.failed_run_ids.join(', ')}</p>}
        {result.audit_incomplete && <p>Cleanup stopped because the audit log could not be completed.</p>}
      </div>}
      {preview && <>
        {preview.blocked && <p>Cleanup is paused while a run is active or recovery is required.</p>}
        {dirty && <p>Save or discard your changes before applying the preview.</p>}
        {preview.candidates.length === 0 && <p>No reports qualify for removal.</p>}
        <PreviewTable title="Eligible reports" rows={preview.candidates} pinned={pinned} />
        <PreviewTable title="Protected reports" rows={preview.protected} pinned={pinned} protectedRows />
        <div className="retention-actions">
          {saved.evidence_retention.enabled && !preview.automatic_active &&
            <button disabled={!ready} aria-expanded={confirmation === 'activate'} onClick={event => {
              reviewTrigger.current = event.currentTarget;
              setConfirmation('activate');
            }}>Review automatic activation</button>}
          <button disabled={!ready || preview.candidates.length === 0} aria-expanded={confirmation === 'cleanup'}
            onClick={event => {
              reviewTrigger.current = event.currentTarget;
              setConfirmation('cleanup');
            }}>Review manual cleanup</button>
        </div>
        {confirmation && <div className="retention-confirmation">
          <p role="status">{confirmation === 'activate'
            ? `Activate revision ${preview.settings_revision}. Cleanup will run after future confirmed Lab 01 dashboard runs.`
            : `Permanently remove the ${candidateCount} eligible Lab 01 ${reportLabel} listed above?`}</p>
          <div className="retention-actions">
            <button disabled={!ready} className={confirmation === 'cleanup' ? 'retention-danger' : undefined}
              onClick={() => confirm(confirmation)}>
              {confirmation === 'activate' ? 'Activate automatic cleanup' : `Remove ${candidateCount} ${reportLabel}`}
            </button>
            <button ref={cancelConfirmation} onClick={() => setConfirmation(null)}>Cancel</button>
          </div>
        </div>}
      </>}
    </section>}
  </section>;
}
