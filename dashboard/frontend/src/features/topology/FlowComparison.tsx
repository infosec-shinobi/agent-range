import TopologyComparison from './TopologyComparison';
import { referenceFlowDiagram, variantFlowDiagram } from './comparison';

export default function FlowComparison() {
  return <>
    <p>Compare authored request paths in the same logical Lab 01 architecture. Read and delete are different requests; neither panel represents observed evidence or a measured change in control effectiveness.</p>
    <TopologyComparison label="Illustrative Lab 01 request flow comparison"
      left={{ data: referenceFlowDiagram, initialFlowId: 'allowed', initialFlowMode: 'whole-path' }}
      right={{ data: variantFlowDiagram, initialFlowId: 'blocked-delete', initialFlowMode: 'whole-path' }} />
  </>;
}
