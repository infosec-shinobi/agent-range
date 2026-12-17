import { useMemo, useState } from 'react';
import type { SandboxObservation, SandboxScenario, VerifiedSandboxConfiguration } from '../../api';
import TopologyComparison from '../topology/TopologyComparison';
import { compareSandbox } from './comparison';

function Source({ observation }: { observation: SandboxObservation }) {
  return <details className="comparison-source">
    <summary>Observation provenance</summary>
    <dl className="comparison-facts">
      <div><dt>Scope</dt><dd><code>{observation.environment_id}</code></dd></div>
      <div><dt>Revision</dt><dd>{observation.configuration_revision}</dd></div>
      <div><dt>Operation ID</dt><dd><code>{observation.operation_id}</code></dd></div>
      <div><dt>Observed</dt><dd><time dateTime={observation.observed_at}>{new Date(observation.observed_at).toLocaleString()}</time></dd></div>
    </dl>
  </details>;
}

export default function SandboxComparison({ configuration, result, scenario }: {
  configuration: VerifiedSandboxConfiguration | null;
  result: SandboxObservation | null;
  scenario: SandboxScenario;
}) {
  const comparison = useMemo(() => compareSandbox(configuration, result, scenario), [configuration, result, scenario]);
  const [requestedMode, setMode] = useState<'baseline' | 'policy'>('baseline');
  const mode = requestedMode === 'policy' && comparison.policy ? 'policy' : 'baseline';
  const observed = comparison.observation;
  const scenarioLabel = scenario === 'active-read' ? 'Active agent read' : 'Active agent delete';

  return <section className="sandbox-comparison" aria-label="Sandbox architecture comparison">
    <div className="topology-controls" role="group" aria-label="Comparison type">
      <button aria-pressed={mode === 'baseline'} onClick={() => setMode('baseline')}>Baseline vs applied</button>
      <button aria-pressed={mode === 'policy'} disabled={!comparison.policy} onClick={() => setMode('policy')}>Enforcing vs permissive</button>
    </div>
    <p>{comparison.policy
      ? 'The permissive alternative is derived from the same verified delete denial and is never executed.'
      : 'The permissive alternative requires a matching, verified delete denial with policy comparison enabled.'}</p>
    {observed && <Source observation={observed} />}
    {mode === 'policy' && comparison.policy && observed ? <TopologyComparison
      label="Observed and simulated policy comparison"
      left={{ ...comparison.policy.enforcing,
        context: <p className="comparison-fact"><strong>Observed HTTP {observed.gateway_http_status}</strong> · Assertion {observed.assertion.toUpperCase()} · Revision {observed.configuration_revision}</p> }}
      right={{ ...comparison.policy.simulated,
        context: <p className="comparison-fact"><strong>Simulated only</strong> · No observed HTTP status or assertion</p> }}
    /> : <TopologyComparison
      label="Baseline and applied configuration comparison"
      left={{ data: comparison.baseline, initialFlowId: comparison.baseline.flows[0].id, initialFlowMode: 'whole-path',
        context: <p className="comparison-fact"><strong>{scenarioLabel}</strong> · Both switches off · Expected HTTP {scenario === 'active-read' ? 200 : 403}</p> }}
      right={{ ...comparison.applied, context: <div className="comparison-facts-block">
        {configuration ? <>
          <p><strong>Acknowledged revision {configuration.revision}</strong> · {scenarioLabel}</p>
          <p>OPA fault: {configuration.settings.opa_dependency_fault} · Policy comparison: {configuration.settings.policy_comparison}</p>
        </> : <p>Configuration not verified.</p>}
        {observed ? <p><strong>Actual HTTP {observed.gateway_http_status}</strong> · Assertion {observed.assertion.toUpperCase()}</p>
          : <p>No matching observed result.</p>}
      </div> }}
    />}
  </section>;
}
