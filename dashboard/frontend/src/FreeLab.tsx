import { useEffect, useRef, useState } from 'react';
import {
  changeEnvironment, FreeLabError, getCatalog, inspectEnvironment, listEnvironments, operationId,
  portableConfiguration, previewConfiguration, previewSelection, saveEnvironment, selectionFromPlan,
} from './features/free-lab/api';
import type { Catalog, Environment, Observation, Operation, Plan, Selection, Service } from './features/free-lab/api';
import DeploymentPlan from './features/free-lab/DeploymentPlan';
import PlanTopology from './features/free-lab/PlanTopology';
import { sameObservation } from './features/free-lab/planModel';
import { downloadBlob } from './download';

const presets = [
  { name: 'Core security', services: ['gateway'] },
  { name: 'Identity and policy', services: ['keycloak', 'opa'] },
  { name: 'Registry only', services: ['registry'] },
  { name: 'Workload identity', services: ['spire-server', 'spire-agent'] },
];

const statusLabel = {
  unknown: 'Unknown', absent: 'Absent', partial: 'Partial', running: 'Running', stopped: 'Stopped',
  unapplied: 'Unapplied',
};
const operationLabel = { apply: 'Apply environment', stop: 'Stop', resume: 'Resume', reconcile: 'Recheck recovery' };
const operationProgress = {
  apply: 'Applying environment. The first build may take several minutes.',
  stop: 'Stopping environment…',
  resume: 'Resuming environment…',
  reconcile: 'Checking Docker resources for recovery…',
};
const operationSuccess = {
  apply: 'Environment applied.', stop: 'Environment stopped. Its volumes and reservations are retained.',
  resume: 'Environment resumed.', reconcile: 'Recovery verified.',
};

type Review = { selection: Selection; plan: Plan; requestId: string };

function errorMessage(error: unknown, fallback: string) {
  return error instanceof FreeLabError ? error.message : fallback;
}

function remember(list: Environment[], environment: Environment) {
  const existing = list.find(item => item.id === environment.id);
  if (!existing) return [...list, environment];
  // Lifecycle transitions do not replace an approved plan or its assigned generation.
  // Preserve the accepted plan if a competing response contradicts its identity.
  if (existing.revision >= environment.revision || existing.project !== environment.project ||
      existing.plan.plan_digest !== environment.plan.plan_digest ||
      (existing.generation !== null && existing.generation !== environment.generation)) return list;
  return list.map(item => item.id === environment.id ? { ...environment, plan: existing.plan } : item);
}

function eligibleEndpoints(services: Service[], serviceIds: string[]) {
  const byId = new Map(services.map(service => [service.id, service]));
  const included = new Set<string>();
  function include(id: string) {
    if (included.has(id)) return;
    const service = byId.get(id);
    if (service?.status !== 'preview') return;
    included.add(id);
    service.requires.forEach(include);
  }
  serviceIds.forEach(include);
  return services.flatMap(service => included.has(service.id)
    ? service.endpoints.filter(endpoint => endpoint.scope === 'loopback_optional').map(endpoint => ({ service, endpoint }))
    : []);
}

function toggle(values: string[], value: string) {
  return values.includes(value) ? values.filter(item => item !== value) : [...values, value];
}

export default function FreeLab() {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [environments, setEnvironments] = useState<Environment[]>([]);
  const [catalogError, setCatalogError] = useState('');
  const [listError, setListError] = useState('');
  const [loadingDirectory, setLoadingDirectory] = useState(true);
  const [directoryAttempt, setDirectoryAttempt] = useState(0);
  const [selectedId, setSelectedId] = useState('');
  const [services, setServices] = useState<string[]>([]);
  const [endpoints, setEndpoints] = useState<string[]>([]);
  const [review, setReview] = useState<Review | null>(null);
  const [observation, setObservation] = useState<Observation | null>(null);
  const [inspectionError, setInspectionError] = useState('');
  const [inspectionAttempt, setInspectionAttempt] = useState(0);
  const [busy, setBusy] = useState('');
  const action = useRef(false);
  const configurationFile = useRef<HTMLInputElement>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const loadCatalog = getCatalog(signal).then(result => {
      if (!signal.aborted) setCatalog(result);
    }).catch(failure => {
      if (!signal.aborted) setCatalogError(errorMessage(failure, 'The Free Lab catalog is unavailable.'));
    });
    const loadEnvironments = listEnvironments(signal).then(result => {
      if (!signal.aborted) setEnvironments(current => result.reduce(remember, current));
    }).catch(failure => {
      if (!signal.aborted) setListError(errorMessage(failure, 'Saved environments are unavailable.'));
    });
    void Promise.all([loadCatalog, loadEnvironments]).then(() => {
      if (!signal.aborted) setLoadingDirectory(false);
    });
    return () => controller.abort();
  }, [directoryAttempt]);

  useEffect(() => {
    if (!selectedId) return;
    const controller = new AbortController();
    const { signal } = controller;
    inspectEnvironment(selectedId, signal).then(result => {
      if (signal.aborted) return;
      setObservation(result);
      setEnvironments(current => remember(current, result.environment));
    }).catch(failure => {
      if (!signal.aborted) setInspectionError(errorMessage(failure, 'Docker observation is unavailable.'));
    });
    return () => controller.abort();
  }, [selectedId, inspectionAttempt]);

  function refreshDirectory() {
    setLoadingDirectory(true);
    setCatalog(null);
    setCatalogError('');
    setListError('');
    setServices([]);
    setEndpoints([]);
    setReview(null);
    setError('');
    setNotice('');
    setDirectoryAttempt(attempt => attempt + 1);
  }

  function refreshObservation() {
    setObservation(null);
    setInspectionError('');
    setInspectionAttempt(attempt => attempt + 1);
  }

  function selectEnvironment(id: string) {
    setSelectedId(id);
    setObservation(null);
    setInspectionError('');
    setError('');
    setNotice('');
  }

  function updateDraft(nextServices: string[], nextEndpoints: string[]) {
    setServices(nextServices);
    const eligible = eligibleEndpoints(catalog?.services ?? [], nextServices);
    setEndpoints(nextEndpoints.filter(id => eligible.some(row => row.endpoint.id === id)));
    setReview(null);
    setError('');
    setNotice('');
  }

  async function perform(progress: string, fallback: string, execute: () => Promise<void>) {
    if (action.current) return;
    action.current = true;
    setBusy(progress);
    setError('');
    setNotice('');
    try {
      await execute();
    } catch (failure) {
      setError(errorMessage(failure, fallback));
    } finally {
      action.current = false;
      setBusy('');
    }
  }

  function preview() {
    if (!catalog || !services.length) return;
    const selection = { catalog_version: catalog.catalog_version, service_ids: services, publish_endpoint_ids: endpoints };
    void perform('Checking deployment plan…', 'The deployment plan could not be previewed.', async () => {
      setReview(null);
      const plan = await previewSelection(selection);
      acceptPreview(selection, plan);
    });
  }

  function acceptPreview(selection: Selection, plan: Plan) {
    setReview({ selection, plan, requestId: review?.plan.plan_digest === plan.plan_digest ? review.requestId : operationId() });
  }

  function importConfiguration(file: File) {
    if (!catalog) return;
    void perform('Checking the imported configuration…', 'The configuration could not be imported.', async () => {
      const plan = await previewConfiguration(file, catalog);
      const selection = selectionFromPlan(plan);
      setServices(selection.service_ids);
      setEndpoints(selection.publish_endpoint_ids);
      acceptPreview(selection, plan);
      setNotice('Configuration imported. Review this deployment plan before saving.');
    });
  }

  function exportConfiguration(plan: Plan) {
    downloadBlob(portableConfiguration(plan), 'agent-range-free-lab.json');
  }

  function save() {
    if (!review) return;
    void perform('Saving the reviewed plan…', 'Save could not be confirmed. Retry Save plan to check the same request.', async () => {
      try {
        const saved = await saveEnvironment(review.selection, review.plan, review.requestId);
        setEnvironments(current => remember(current, saved));
        selectEnvironment(saved.id);
        updateDraft([], []);
        setNotice('Plan saved. Apply it when you are ready to start the environment.');
      } catch (failure) {
        if (failure instanceof FreeLabError && (failure.code === 'preview_changed' || failure.code === 'catalog_changed')) {
          setReview(null);
        }
        throw failure;
      }
    });
  }

  function transition(current: Observation, operation: Operation) {
    const requestId = operation === 'reconcile' ? current.pending_operation_id : operationId();
    if (!requestId) return;
    void perform(operationProgress[operation], 'Operation could not be confirmed. Review the refreshed environment state.', async () => {
      setObservation(null);
      try {
        const result = await changeEnvironment(current.environment, operation, requestId);
        setEnvironments(items => remember(items, result));
        setNotice(operationSuccess[operation]);
      } finally {
        refreshObservation();
      }
    });
  }

  const selected = environments.find(item => item.id === selectedId);
  const inspected = selected && sameObservation(selected, observation) ? observation : null;
  const observationStale = observation !== null && inspected === null;
  const available = catalog?.services.filter(service => service.status === 'preview') ?? [];
  const pending = catalog?.services.filter(service => service.status === 'pending') ?? [];
  const publishing = eligibleEndpoints(available, services);
  const unavailable = Boolean(busy);
  const canOperate = inspected && !unavailable && !inspected.pending_operation_id;
  const readyToApply = canOperate && inspected.environment.generation === null &&
    (inspected.observed_state === 'unknown' || inspected.observed_state === 'absent');
  const canStop = canOperate && inspected.environment.generation !== null && inspected.observed_state === 'running';
  const canResume = canOperate && inspected.environment.generation !== null && inspected.observed_state === 'stopped';

  return <section className="free-lab" aria-label="Free Lab workspace">
    <div className="lab-heading free-lab-actions">
      <label className="free-lab-picker">
        Environment
        <select aria-label="Environment" value={selectedId} onChange={event => selectEnvironment(event.target.value)} disabled={unavailable}>
          <option value="">New environment</option>
          {environments.map(item => <option key={item.id} value={item.id}>
            {item.plan.services.filter(service => item.plan.requested_service_ids.includes(service.id))
              .map(service => service.name).join(', ')} · {item.id.slice(0, 8)}
          </option>)}
        </select>
      </label>
      <button disabled={unavailable || loadingDirectory} onClick={refreshDirectory}>Reload catalog and environments</button>
    </div>
    {listError && <p className="free-lab-error" role="alert">{listError}</p>}
    <p className="free-lab-message" role="status">{busy || notice || (loadingDirectory ? 'Loading Free Lab…' : '')}</p>
    {error && <p className="free-lab-error" role="alert">{error}</p>}

    {selected ? <>
      <section className="lab-card">
        <div className="lab-heading free-lab-actions free-lab-card-heading">
          <h2>Environment lifecycle</h2>
          <button disabled={unavailable} onClick={refreshObservation}>Refresh environment</button>
        </div>
        <dl className="free-lab-facts">
          <div><dt>Compose project</dt><dd><code>{selected.project}</code></dd></div>
          <div><dt>Last verified state</dt><dd>{statusLabel[selected.last_verified_state]} · revision {selected.revision}</dd></div>
          <div><dt>Observed Docker state</dt><dd role="status" data-state={inspected?.observed_state}>
            {inspected ? statusLabel[inspected.observed_state] : observationStale ? 'Stale' :
              inspectionError ? 'Unavailable' : busy ? 'Checking after operation' : 'Checking…'}
          </dd></div>
        </dl>
        {inspectionError && <p className="free-lab-error" role="alert">{inspectionError}</p>}
        {observationStale && <p>The inspection does not match the saved environment. Refresh to verify the current Docker state.</p>}
        {inspected?.pending_operation_id && <div className="free-lab-warning" role="status">
          <strong>{inspected.recovery_required ? 'Recovery required' : 'Operation pending'}</strong>
          <p>Operation <code>{inspected.pending_operation_id}</code></p>
          <p>{inspected.can_reconcile ? 'Recheck the recorded operation against the original Docker Engine.' :
            inspected.recovery_required ? 'Review the saved project on the original Docker Engine before manual recovery.' :
            'The host has a pending lifecycle operation. Refresh after the operation finishes.'}</p>
        </div>}
        {inspected?.observed_state === 'unknown' && selected.generation &&
          <p>Start or reconnect the original local Docker Engine, then refresh this environment.</p>}
        {inspected?.observed_state === 'partial' && !inspected.pending_operation_id &&
          <p>Docker resources differ from the recorded environment. Inspect the Compose project before continuing.</p>}
        {selected.generation && <p>Stop preserves the environment’s containers, named volumes, and port reservations.</p>}
        <div className="free-lab-actions">
          {!selected.generation ? (
            <button className="free-lab-primary" disabled={!readyToApply}
              onClick={() => readyToApply && transition(inspected, 'apply')}>{operationLabel.apply}</button>
          ) : <>
            <button disabled={!canStop} onClick={() => canStop && transition(inspected, 'stop')}>{operationLabel.stop}</button>
            <button className="free-lab-primary" disabled={!canResume}
              onClick={() => canResume && transition(inspected, 'resume')}>{operationLabel.resume}</button>
          </>}
          {inspected?.can_reconcile && <button disabled={unavailable} onClick={() => transition(inspected, 'reconcile')}>
            {operationLabel.reconcile}
          </button>}
        </div>
      </section>
      <PlanTopology key={selected.id + ':' + selected.plan.plan_digest} plan={selected.plan} environment={selected}
        observation={observation} checking={unavailable} failed={Boolean(inspectionError)} />
      <section className="lab-card">
        <div className="lab-heading free-lab-actions free-lab-card-heading">
          <h2>Saved deployment plan</h2>
          <button disabled={unavailable} onClick={() => exportConfiguration(selected.plan)}>Export configuration</button>
        </div>
        <DeploymentPlan plan={selected.plan} />
      </section>
      {inspected?.observed_state === 'running' && !inspected.pending_operation_id &&
        selected.plan.requested_service_ids.includes('experiment') && (
          <section className="lab-card">
            <h2>Experiment terminal</h2>
            <p>From a terminal on the same Docker context, open the experiment container. Save your scripts in <code>/workspace</code>.</p>
            <p><code>docker exec -it {selected.project}-experiment-1 sh</code></p>
            <p>List the starter requests with <code>python /opt/agent-range/starter.py --help</code>.</p>
          </section>
        )}
    </> : <>
      {catalogError && <p className="free-lab-error" role="alert">{catalogError}</p>}
      {catalog && <div className="free-lab-grid">
        <section className="lab-card">
          <h2>Configure environment</h2>
          <fieldset className="free-lab-fieldset" disabled={unavailable}>
            <legend>Presets</legend>
            <div className="free-lab-actions">
              {presets.map(preset => <button key={preset.name} type="button"
                disabled={!preset.services.every(id => available.some(service => service.id === id))}
                onClick={() => updateDraft(preset.services, [])}>{preset.name}</button>)}
              <button type="button" onClick={() => configurationFile.current?.click()}>Import configuration</button>
              <input ref={configurationFile} type="file" accept=".json,application/json" hidden
                onChange={event => {
                  const file = event.currentTarget.files?.[0];
                  event.currentTarget.value = '';
                  if (file) importConfiguration(file);
                }} />
            </div>
          </fieldset>
          <fieldset className="free-lab-fieldset" disabled={unavailable}>
            <legend>Services</legend>
            <div className="free-lab-choices">{available.map(service => <label key={service.id}>
              <input type="checkbox" checked={services.includes(service.id)}
                aria-describedby={`free-lab-service-${service.id}`}
                onChange={() => updateDraft(toggle(services, service.id), endpoints)} />
              <span><strong>{service.name}</strong><span id={`free-lab-service-${service.id}`}>{service.reason}</span></span>
            </label>)}</div>
          </fieldset>
          {publishing.length > 0 && <fieldset className="free-lab-fieldset" disabled={unavailable}>
            <legend>Optional loopback access</legend>
            <div className="free-lab-choices">{publishing.map(({ service, endpoint }) => (
              <label key={endpoint.id}>
                <input type="checkbox" checked={endpoints.includes(endpoint.id)}
                  onChange={() => updateDraft(services, toggle(endpoints, endpoint.id))} />
                <span><strong>Publish {service.name} · {endpoint.id}</strong><span>Bind to 127.0.0.1. The preview assigns a host port.</span></span>
              </label>
            ))}</div>
          </fieldset>}
          <button className="free-lab-primary" disabled={unavailable || !services.length} onClick={preview}>Preview deployment</button>
          {pending.length > 0 && <details>
            <summary>Pending adapters ({pending.length})</summary>
            <ul className="free-lab-pending">{pending.map(service => (
              <li key={service.id}><strong>{service.name}</strong><p>{service.reason}</p>
                {service.conflicts.length > 0 && <p>Conflicts with: {service.conflicts.map(id => catalog.services.find(item => item.id === id)?.name ?? id).join(', ')}</p>}</li>
            ))}</ul>
          </details>}
        </section>
        <section className="lab-card">
          <h2>Deployment preview</h2>
          {review ? <>
            <DeploymentPlan plan={review.plan} />
            <p>Save this plan to reserve its bindings. Start the services separately with Apply environment.</p>
            <div className="free-lab-actions">
              <button className="free-lab-primary" disabled={unavailable} onClick={save}>Save plan</button>
              <button disabled={unavailable} onClick={() => exportConfiguration(review.plan)}>Export configuration</button>
            </div>
          </> : <p>Preview your selection to review dependencies, persistent volumes, and proposed bindings.</p>}
        </section>
      </div>}
      {review && <PlanTopology key={'preview:' + review.plan.plan_digest} plan={review.plan} />}
    </>}
  </section>;
}
