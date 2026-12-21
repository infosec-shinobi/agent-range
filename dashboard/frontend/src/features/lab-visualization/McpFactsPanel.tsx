import { useEffect, useState } from 'react';
import { getMcpFacts, type McpFacts } from './factsApi';
import { mcpCounterKeys } from './lab05';
import type { ScenarioObservation } from './model';

type Recorded = Extract<ScenarioObservation, { kind: 'recorded' }>;
type State = { kind: 'loading' } | { kind: 'error'; message: string } | { kind: 'ready'; facts: McpFacts | null };
const labels = { requests: 'Backend requests (after auth)', calls: 'Tool calls', reads: 'Record reads',
  inspections: 'Inspections', rejected_auth: 'Authentication rejections' };

export default function McpFactsPanel({ reference, runFinishedAt }: { reference: Recorded; runFinishedAt: string }) {
  const [state, setState] = useState<State>({ kind: 'loading' });
  const [attempt, retry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const timer = window.setTimeout(() => controller.abort(), 10000);
    getMcpFacts(reference, runFinishedAt, controller.signal)
      .then(facts => { if (active) setState({ kind: 'ready', facts }); })
      .catch(error => { if (active) setState({ kind: 'error', message: error instanceof Error && !controller.signal.aborted
        ? error.message : 'Decision/effect facts unavailable.' }); })
      .finally(() => window.clearTimeout(timer));
    return () => { active = false; controller.abort(); window.clearTimeout(timer); };
  }, [reference, runFinishedAt, attempt]);
  const refresh = () => { setState({kind: 'loading'}); retry(n => n + 1); };
  return <section className="lab-visualization-facts" aria-label="Recorded decision and effect facts">
    <div className="lab-heading"><h4>Recorded decision and effect facts</h4>
      <button disabled={state.kind === 'loading'} onClick={refresh}>Refresh facts</button></div>
    {state.kind === 'loading' ? <p role="status">Revalidating exact saved report pair…</p> :
      state.kind === 'error' ? <p role="alert">{state.message} No observed facts attached.</p> :
      !state.facts ? <p>No HTTP observation was recorded for this assertion. Counter deltas and decisions are unavailable, not zero.</p> : <Facts facts={state.facts}/>}
  </section>;
}

function Facts({ facts }: { facts: McpFacts }) {
  return <>
    <dl className="historical-metadata">
      <div><dt>Expected decision</dt><dd>{facts.expected_decision}</dd></div>
      <div><dt>Actual decision</dt><dd>{facts.actual_decision ?? 'Not recorded'}</dd></div>
      <div><dt>Response verification</dt><dd className={'evidence-status ' + (facts.response_verified ? 'pass' : 'error')}>{facts.response_verified ? 'Verified' : 'Not verified'}</dd></div>
      <div><dt>Effect verification</dt><dd className={'evidence-status ' + (facts.effects_verified ? 'pass' : 'error')}>{facts.effects_verified ? 'Verified' : 'Not verified'}</dd></div>
    </dl>
    <div className="evidence-table-wrap" role="region" aria-label="Scrollable MCP counter deltas" tabIndex={0}>
      <table className="evidence-table">
        <thead><tr><th>Counter delta</th><th>Approved expected</th><th>Approved observed</th><th>Unregistered expected</th><th>Unregistered observed</th></tr></thead>
        <tbody>{mcpCounterKeys.map(key => <tr key={key}>
          <td>{labels[key]}</td><td>{facts.expected_counters[key]}</td>
          <td className={facts.actual_counters[key] !== facts.expected_counters[key] ? 'evidence-status error' : ''}>{facts.actual_counters[key]}</td>
          <td>0</td><td className={facts.unregistered_endpoint_counters[key] !== 0 ? 'evidence-status error' : ''}>{facts.unregistered_endpoint_counters[key]}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <p>Independent counters from the exact validated observation report. Deltas are for the selected assertion, not cumulative totals or per-edge event records.</p>
  </>;
}
