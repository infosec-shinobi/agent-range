import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import {
  changeSandboxConfiguration, getSandboxConfiguration, runSandboxExperiment, sameSandboxSettings, sandboxBaseline, SandboxRequestError,
  type VerifiedSandboxConfiguration, type SandboxConfiguration, type SandboxObservation, type SandboxScenario, type SandboxSettings,
} from './api';
import Topology from './features/topology/Topology';
import { sandboxDiagram, sandboxOverlay } from './features/sandbox/topology';
import { matchesSandboxObservation, verifiedPolicyProjection } from './features/sandbox/observations';

const SandboxComparison = lazy(() => import('./features/sandbox/SandboxComparison'));

const switches: { key: keyof SandboxSettings; label: string }[] = [
  { key: 'opa_dependency_fault', label: 'OPA dependency fault' },
  { key: 'policy_comparison', label: 'Policy comparison' },
];
const scenarios: Record<SandboxScenario, string> = {
  'active-read': 'Active agent read',
  'active-delete': 'Active agent delete',
};
const presets: { label: string; settings: SandboxSettings; scenario: SandboxScenario }[] = [
  { label: 'Baseline read', settings: sandboxBaseline, scenario: 'active-read' },
  { label: 'OPA outage', settings: { opa_dependency_fault: 'on', policy_comparison: 'off' }, scenario: 'active-read' },
  { label: 'Compare delete policy', settings: { opa_dependency_fault: 'off', policy_comparison: 'on' }, scenario: 'active-delete' },
];
const outcomes: Record<SandboxObservation['outcome'], string> = {
  allowed: 'Allowed',
  policy_denied: 'Policy denied',
  decision_unavailable: 'Decision unavailable',
  authentication_rejected: 'Authentication rejected',
  unknown: 'Unknown',
};
const comparisonText: Record<SandboxObservation['policy_comparison']['status'], string> = {
  disabled: 'Disabled for this experiment.',
  not_applicable: 'Available for the delete scenario.',
  unavailable: 'A verified policy denial is required for this projection.',
  simulated: 'Simulated projection. Under the permissive policy, the protected operation would be reachable.',
};

type Activity = 'read' | 'apply' | 'reset' | 'experiment';
const progress: Record<Activity, string> = {
  read: 'Reading Sandbox configuration…',
  apply: 'Applying settings…',
  reset: 'Resetting Sandbox…',
  experiment: 'Running experiment…',
};

function ExperimentOutcome({ result, configuration }: { result: SandboxObservation; configuration: VerifiedSandboxConfiguration }) {
  const comparisonStatus = result.policy_comparison.status === 'simulated' && !verifiedPolicyProjection(configuration, result)
    ? 'unavailable' : result.policy_comparison.status;
  return <article className="lab-card sandbox-result" aria-labelledby="sandbox-outcome">
    <h2 id="sandbox-outcome">Observed gateway outcome</h2>
    <p>{scenarios[result.scenario]} · Revision {result.configuration_revision} · Isolated fixture</p>
    <dl className="sandbox-facts">
      <div><dt>Outcome</dt><dd>{outcomes[result.outcome]}</dd></div>
      <div><dt>Expected HTTP</dt><dd>{result.expected_http_status}</dd></div>
      <div><dt>Actual HTTP</dt><dd>{result.gateway_http_status}</dd></div>
      <div><dt>Assertion</dt><dd className={`evidence-status ${result.assertion}`}>{result.assertion.toUpperCase()}</dd></div>
      <div><dt>Protected operation reached</dt><dd>{result.protected_operation_reached ? 'Yes' : 'No'}</dd></div>
      <div><dt>OPA fault configured</dt><dd>{result.opa_fault_configured ? 'Yes' : 'No'}</dd></div>
      <div><dt>OPA fault reached</dt><dd>{result.opa_fault_reached ? 'Yes' : 'No'}</dd></div>
      <div><dt>Live OPA availability</dt><dd>Unknown</dd></div>
    </dl>
    <h3>Policy comparison</h3>
    <p>{comparisonText[comparisonStatus]}</p>
    <details>
      <summary>Observation details</summary>
      <p>Environment <code>{result.environment_id}</code></p>
      <p>Operation <code>{result.operation_id}</code></p>
      <p>Observed <time dateTime={result.observed_at}>{new Date(result.observed_at).toLocaleString()}</time></p>
    </details>
  </article>;
}

export default function Sandbox() {
  const [configuration, setConfiguration] = useState<SandboxConfiguration | null>(null);
  const [draft, setDraft] = useState<SandboxSettings | null>(null);
  const [scenario, setScenario] = useState<SandboxScenario>('active-read');
  const [result, setResult] = useState<SandboxObservation | null>(null);
  const [topologyView, setTopologyView] = useState<'observation' | 'comparison'>('observation');
  const [activity, setActivity] = useState<Activity | null>('read');
  const [refreshRequired, setRefreshRequired] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const request = useRef<AbortController | null>(null);

  function acknowledge(next: SandboxConfiguration) {
    setConfiguration(next);
    setDraft(next.settings);
    setRefreshRequired(false);
    setResult(previous => next.configuration_status === 'verified' &&
      matchesSandboxObservation(next, previous) ? previous : null);
  }

  async function perform(action: Activity, work: (signal: AbortSignal) => Promise<void>) {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setActivity(action);
    setError('');
    setNotice('');
    const timeout = window.setTimeout(() => controller.abort(), 8000);
    try {
      await work(controller.signal);
    } catch (failure) {
      if (request.current !== controller) return;
      if (failure instanceof SandboxRequestError && failure.configuration) {
        acknowledge(failure.configuration);
      } else if (action !== 'experiment' && !(failure instanceof SandboxRequestError && failure.busy && action !== 'read')) {
        setRefreshRequired(true);
        setResult(null);
      }
      const message = failure instanceof SandboxRequestError ? failure.message : 'Sandbox API unavailable.';
      setError(controller.signal.aborted ? 'Sandbox request timed out.' : message);
    } finally {
      window.clearTimeout(timeout);
      if (request.current === controller) {
        request.current = null;
        setActivity(null);
      }
    }
  }

  function refresh() {
    return perform('read', async signal => {
      const next = await getSandboxConfiguration(signal);
      if (!signal.aborted) acknowledge(next);
    });
  }

  useEffect(() => {
    void refresh();
    return () => {
      const current = request.current;
      request.current = null;
      current?.abort();
    };
  }, []);

  const verified = configuration?.configuration_status === 'verified' && !refreshRequired ? configuration : null;
  const busy = activity !== null;
  // A new configuration acknowledgment or experiment is needed before a
  // pending request can alter the observed comparison.
  const comparisonConfiguration = activity === 'apply' || activity === 'reset' || activity === 'read' ? null : verified;
  const currentResult = matchesSandboxObservation(comparisonConfiguration, result, scenario) ? result : null;
  const ready = verified !== null && !busy;
  const dirty = !!(draft && configuration?.settings && !sameSandboxSettings(draft, configuration.settings));

  function change(settings: SandboxSettings | null) {
    if (!ready || !verified) return;
    void perform(settings ? 'apply' : 'reset', async signal => {
      const next = await changeSandboxConfiguration(verified, settings, signal);
      if (signal.aborted) return;
      acknowledge(next);
      if (settings) {
        setNotice(`Settings applied at revision ${next.revision}.`);
      } else {
        setResult(null);
        setScenario('active-read');
        setNotice(`Sandbox reset to baseline at revision ${next.revision}.`);
      }
    });
  }

  function run() {
    if (!ready || !verified || dirty) return;
    void perform('experiment', async signal => {
      setResult(null);
      const observed = await runSandboxExperiment(verified, scenario, signal);
      if (signal.aborted) return;
      setResult(observed);
      setNotice(`Experiment complete. Assertion ${observed.assertion === 'pass' ? 'passed' : 'failed'}.`);
    });
  }

  return <section className="sandbox" aria-label="Sandbox experiments">
    <article className="lab-card">
      <div className="lab-heading sandbox-heading">
        <h2>Configuration</h2>
        <button disabled={busy} onClick={() => void refresh()}>Reload configuration</button>
      </div>
      <p>Experiments use an isolated Lab 01 fixture and the shared gateway. Service health is available in Services.</p>
      {configuration?.settings && <p>
        <code>{configuration.environment_id}</code> · {verified ? 'Acknowledged' : 'Last verified'} revision {configuration.revision}
        {verified && ' · Fixture ready'}
      </p>}
      {configuration?.configuration_status === 'recovery_required' &&
        <p>Recovery required. Experiments are paused until the backend verifies the configuration.</p>}
      {refreshRequired && <p>Reload configuration to verify the current settings before continuing.</p>}
      {draft && configuration?.settings && <>
        <fieldset className="sandbox-fieldset" disabled={!ready}>
          <legend>Scenario presets</legend>
          <div className="sandbox-actions">
            {presets.map(preset => <button key={preset.label} onClick={() => {
              setDraft(preset.settings);
              if (scenario !== preset.scenario) setResult(null);
              setScenario(preset.scenario);
              setNotice(`${preset.label} loaded.`);
            }}>{preset.label}</button>)}
          </div>
        </fieldset>
        <fieldset className="sandbox-fieldset" disabled={!ready}>
          <legend>Draft switch settings</legend>
          <div className="sandbox-switches">
            {switches.map(({ key, label }) => <div key={key}>
              <label><input type="checkbox" checked={draft[key] === 'on'} onChange={event => {
                setDraft({ ...draft, [key]: event.currentTarget.checked ? 'on' : 'off' });
                setNotice('');
              }} /> {label}</label>
              <span>{verified ? 'Applied' : 'Last verified'} · {configuration.settings?.[key] === 'on' ? 'On' : 'Off'}</span>
              <span>Baseline · {sandboxBaseline[key] === 'on' ? 'On' : 'Off'}</span>
            </div>)}
          </div>
        </fieldset>
        <div className="sandbox-actions">
          <button disabled={!ready || !dirty} onClick={() => draft && change(draft)}>Apply settings</button>
          <button disabled={!ready} onClick={() => change(null)}>Reset Sandbox settings</button>
        </div>
        {dirty && ready && <p>Apply the draft settings before running an experiment.</p>}
      </>}
    </article>
    <article className="lab-card">
      <h2>Experiment</h2>
      <div className="sandbox-actions">
        <label>Request scenario <select disabled={!ready} value={scenario} onChange={event => {
          setScenario(event.currentTarget.value === 'active-delete' ? 'active-delete' : 'active-read');
          setResult(null);
          setNotice('');
        }}>
          <option value="active-read">{scenarios['active-read']}</option>
          <option value="active-delete">{scenarios['active-delete']}</option>
        </select></label>
        <button disabled={!ready || dirty} onClick={run}>Run experiment</button>
      </div>
      {error && <p className="sandbox-error" role="alert">{error}</p>}
      <p role="status">{activity ? progress[activity] : notice}</p>
    </article>
    {comparisonConfiguration && currentResult && <ExperimentOutcome result={currentResult} configuration={comparisonConfiguration} />}
    <div className="topology-controls" role="group" aria-label="Sandbox topology view">
      <button aria-pressed={topologyView === 'observation'} onClick={() => setTopologyView('observation')}>Current observation</button>
      <button aria-pressed={topologyView === 'comparison'} onClick={() => setTopologyView('comparison')}>Compare architecture</button>
    </div>
    {topologyView === 'observation'
      ? <Topology key={currentResult?.operation_id ?? 'idle'} data={sandboxDiagram} overlay={sandboxOverlay(comparisonConfiguration, currentResult)} />
      : <Suspense fallback={<p role="status">Loading architecture comparison…</p>}>
        <SandboxComparison key={JSON.stringify([comparisonConfiguration?.environment_id, comparisonConfiguration?.revision, scenario, currentResult?.operation_id])}
          configuration={comparisonConfiguration} result={currentResult} scenario={scenario} />
      </Suspense>}
  </section>;
}
