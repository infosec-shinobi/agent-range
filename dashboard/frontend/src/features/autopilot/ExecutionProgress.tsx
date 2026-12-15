import { useState } from 'react';
import type { Run, RunEvidence } from '../../api';
import Timeline from '../../Timeline';
import Topology from '../topology/Topology';
import { streamStatus, useRunEvents } from './events';
import { projectProgress, serviceTopology } from './progress';

export default function ExecutionProgress({ run, evidence }: { run: Run; evidence: RunEvidence | null }) {
  const [attempt, setAttempt] = useState(0);
  const events = useRunEvents(run.run_id, attempt);
  const report = evidence?.run_id === run.run_id ? evidence : null;
  const { checkpoints, results, missing, overlay } = projectProgress(events, run.status !== 'running', report);
  const retry = events.connection === 'unavailable' || events.connection === 'invalid';

  return <section className="lab-card autopilot-progress">
    <h2>Execution progress</h2>
    <p role="status">{streamStatus(events)}</p>
    {retry && <button onClick={() => setAttempt(current => current + 1)}>Replay execution events</button>}
    <ol className="autopilot-checkpoints" aria-label="Execution checkpoints">
      {checkpoints.map(checkpoint => <li key={checkpoint.title} data-state={checkpoint.state}>
        <strong>{checkpoint.title}</strong>
        <span>{checkpoint.label}</span>
      </li>)}
    </ol>
    <h3>Assertions</h3>
    <p>{report ? 'Results from validated evidence for this run.' : 'Results reported by the execution stream.'}</p>
    <div className="evidence-table-wrap" role="region" aria-label="Scrollable Autopilot assertions" tabIndex={0}>
      <table className="evidence-table autopilot-assertions" aria-label="Autopilot assertions">
        <thead><tr><th scope="col">Assertion</th><th scope="col">Result</th><th scope="col">Expected HTTP</th><th scope="col">Actual HTTP</th></tr></thead>
        <tbody>{results.map(result => <tr key={result.id}>
          <th scope="row">{result.title}</th>
          <td className={result.outcome ? 'evidence-status ' + result.outcome : undefined}>
            {result.outcome?.replace('_', ' ').toUpperCase() ?? missing}
          </td>
          <td>{result.expected ?? '—'}</td>
          <td>{result.actual ?? (result.outcome === 'error' ? 'Unknown' : '—')}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <details>
      <summary>Service observations</summary>
      <Topology data={serviceTopology} overlay={overlay} />
    </details>
    <Timeline rows={events.rows} />
  </section>;
}
