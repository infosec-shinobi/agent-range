import { useMemo, useState } from 'react';
import type { RunEvidence } from '../../api';
import Topology from '../topology/Topology';
import { evidenceTopology } from './relationships';

export default function EvidenceRelationships({ evidence }: { evidence: RunEvidence }) {
  const [open, setOpen] = useState(false);
  const topology = useMemo(() => open && evidence.scenarios.length ? evidenceTopology(evidence) : null, [open, evidence]);
  const manifestStatus = evidence.manifest_matches
    ? 'Current manifest matches'
    : evidence.manifest_sha256 ? 'Manifest differs · historical mappings' : 'Manifest hash unavailable · historical mappings';

  return <details className="evidence-relationships" open={open} onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Relationship diagram</summary>
    {open && <>
      <dl className="relationship-provenance">
        <div><dt>Run</dt><dd><code>{evidence.run_id}</code></dd></div>
        {evidence.lab_id && <div><dt>Lab</dt><dd>{evidence.lab_id}</dd></div>}
        <div><dt>Manifest</dt><dd>{manifestStatus}</dd></div>
        <div><dt>Recorded SHA-256</dt><dd><code>{evidence.manifest_sha256 ?? 'Unavailable'}</code></dd></div>
      </dl>
      {evidence.scenarios.length === 0 ? <p>No assertion records are available to diagram for this run.</p>
        : topology ? <Topology data={topology} />
        : <p role="alert">The run’s relationship mappings could not be verified.</p>}
    </>}
  </details>;
}
