import Topology, { type TopologyProps } from './Topology';

type Panel = Omit<TopologyProps, 'viewportControls'>;

// The two panels intentionally own separate renderer instances. Domain adapters
// supply their own provenance and never share interaction or playback state.
export default function TopologyComparison({ label, left, right }: {
  label: string;
  left: Panel;
  right: Panel;
}) {
  return <div className="topology-comparison" role="group" aria-label={label}>
    <Topology key={'left:' + left.data.id} {...left} viewportControls />
    <Topology key={'right:' + right.data.id} {...right} viewportControls />
  </div>;
}
