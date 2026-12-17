import { lab01 } from './lab01.ts';
import type { TopologyDefinition } from './model';

// Two authored examples of the same logical architecture. No observation,
// evidence version, or inferred control change is attached to either side.
export const referenceFlowDiagram: TopologyDefinition = {
  ...lab01, id: 'lab01-reference-flow', title: 'Reference flow',
  description: 'Illustrative expected behavior. Select a flow and inspect or play it independently.',
};
export const variantFlowDiagram: TopologyDefinition = {
  ...lab01, id: 'lab01-comparison-flow', title: 'Comparison flow',
  description: 'Illustrative expected behavior. This panel has independent selection, playback and zoom.',
};
