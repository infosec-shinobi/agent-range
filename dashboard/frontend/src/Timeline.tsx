import { eventLabels, type RunEvent } from './features/autopilot/events';

export default function Timeline({ rows }: { rows: RunEvent[] }) {
  return <details className="autopilot-timeline">
    <summary>Execution timeline ({rows.length})</summary>
    {rows.length === 0 && <p>No execution events received.</p>}
    <ol>{rows.map(row => <li key={row.sequence}>
      <small>{new Date(row.observed_at).toLocaleTimeString()} · #{row.sequence}</small>
      <p>{eventLabels[row.kind]}
        {row.kind === 'assertion' && <> — {row.scenario} · {row.outcome.toUpperCase()} (expected {row.expected}, actual {row.actual ?? 'unknown'})</>}
        {row.kind === 'completed' && <> · {row.outcome.toUpperCase()}{row.recovery_required && ' · recovery required'}</>}
      </p>
    </li>)}</ol>
  </details>;
}
