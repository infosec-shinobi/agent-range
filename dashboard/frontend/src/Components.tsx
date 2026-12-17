import { lazy, Suspense, useEffect, useState } from 'react';
import { getServices } from './api';
import Topology from './features/topology/Topology';
import { lab01 } from './features/topology/lab01';
import {
  acceptSamples, approvedUi, components, componentTopology, healthFor, healthLabels, healthTones,
  type Samples,
} from './features/components/catalog';

const FlowComparison = lazy(() => import('./features/topology/FlowComparison'));

function ComponentCatalog() {
  const [samples, setSamples] = useState<Samples>(() => new Map());
  const [elapsed, setElapsed] = useState(() => performance.now());
  const [attempt, setAttempt] = useState(0);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    const timer = window.setInterval(() => setElapsed(performance.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const timer = window.setTimeout(() => controller.abort(), 8000);
    getServices(controller.signal).then(rows => {
      if (!active) return;
      const now = performance.now();
      const wall = Date.now();
      setSamples(previous => acceptSamples(rows, wall, now, previous));
      setElapsed(now);
      setError(false);
    }).catch(() => {
      if (active) setError(true);
    }).finally(() => {
      window.clearTimeout(timer);
      if (active) setBusy(false);
    });
    return () => {
      active = false;
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [attempt]);

  const inventory = components.map(component => ({ component, health: healthFor(component, samples, elapsed) }));
  const annotations = Object.fromEntries(inventory.map(({ component, health }) => {
    const sample = health.sample;
    const ui = approvedUi(component, health);
    return [component.id, {
      label: healthLabels[health.state],
      tone: healthTones[health.state],
      details: <div className="component-details">
        <dl>
          <dt>Deployment / enabled state</dt><dd>Unknown (no scoped inventory)</dd>
          <dt>Declared dependencies</dt><dd>{componentTopology.edges.filter(edge => edge.source === component.id).map(edge => components.find(item => item.id === edge.target)?.title).join(', ') || 'None'}</dd>
          <dt>Health</dt><dd className={'component-health-' + health.state}>{healthLabels[health.state]}</dd>
          <dt>Check scope</dt><dd>{component.probe ? 'Host loopback · project unverified' : 'No host probe'}</dd>
          <dt>Probe</dt><dd>{component.probe ?? 'Not configured'}</dd>
          <dt>Reason</dt><dd>{health.reason}</dd>
          {sample && <>
            <dt>Last sample</dt><dd>{new Date(sample.checked_at).toLocaleString()}</dd>
            {health.state === 'stale' && <><dt>Last known health</dt><dd>{healthLabels[sample.status]}</dd></>}
            <dt>HTTP status</dt><dd>{sample.http_status ?? 'None'}</dd>
            <dt>Duration</dt><dd>{sample.duration_ms === null ? 'Not probed' : sample.duration_ms + ' ms'}</dd>
          </>}
          <dt>Control effectiveness</dt><dd>Not assessed</dd>
        </dl>
        {ui && <p><a href={ui.href} target="_blank" rel="noopener noreferrer">{ui.label} (local, new tab)</a></p>}
      </div>,
    }];
  }));
  return <section className="component-catalog">
    <div className="lab-heading">
      <h2>Service observations</h2>
      <button disabled={busy} onClick={() => { setBusy(true); setError(false); setAttempt(previous => previous + 1); }}>Refresh services</button>
    </div>
    <p>Fixed host-loopback checks. Deployment and enabled state remain unknown for every component. Service availability does not establish control effectiveness.</p>
    {busy && <p role="status">Checking services…</p>}
    {error && <p role="alert">Refresh failed. Last accepted observations retain their original expiry; missing observations are unknown.</p>}
    <div className="lab-stats component-health-summary" aria-label="Observed service health">
      {(['available', 'unavailable', 'unknown', 'stale'] as const).map(state => (
        <span key={state} className={'component-health-' + state}>
          <strong>{inventory.filter(item => item.health.state === state).length}</strong> {healthLabels[state]}
        </span>
      ))}
    </div>
    <Topology data={componentTopology} nodeAnnotations={annotations} />
    <section className="lab-card">
      <h2>Component catalog</h2>
      <div className="evidence-table-wrap">
        <table className="evidence-table">
          <thead><tr><th scope="col">Component</th><th scope="col">Defined profile</th><th scope="col">Deployment</th><th scope="col">Health</th><th scope="col">Last sample</th></tr></thead>
          <tbody>{inventory.map(({ component, health }) => <tr key={component.id}>
            <th scope="row">{component.title}</th><td>{component.profile}</td><td>Unknown</td>
            <td className={'component-health-' + health.state}>{healthLabels[health.state]}</td>
            <td>{health.sample ? new Date(health.sample.checked_at).toLocaleString() : '—'}</td>
          </tr>)}</tbody>
        </table>
      </div>
      <p>Future catalog additions: LiteLLM and Bifrost (planned). No deployment or health claim is made for either provider.</p>
    </section>
  </section>;
}

export default function Components() {
  const [view, setView] = useState<'catalog' | 'flows' | 'compare'>('catalog');
  return <section>
    <div className="topology-controls component-view" role="group" aria-label="Component view">
      <button aria-pressed={view === 'catalog'} onClick={() => setView('catalog')}>Catalog &amp; health</button>
      <button aria-pressed={view === 'flows'} onClick={() => setView('flows')}>Lab 01 flows</button>
      <button aria-pressed={view === 'compare'} onClick={() => setView('compare')}>Compare flows</button>
    </div>
    {view === 'catalog' ? <ComponentCatalog /> : view === 'flows' ? <Topology data={lab01} /> :
      <Suspense fallback={<p role="status">Loading flow comparison…</p>}><FlowComparison /></Suspense>}
  </section>;
}
