import type { TopologyDefinition, TopologyHighlight } from '../topology/model';

export type ManualShell = 'bash' | 'powershell';

type WalkthroughStep = {
  sectionId: string;
  title: string;
  explanation: string;
  highlight: TopologyHighlight;
};

export type WalkthroughDefinition = {
  labId: string;
  topology: TopologyDefinition;
  steps: readonly [WalkthroughStep, ...WalkthroughStep[]];
};
