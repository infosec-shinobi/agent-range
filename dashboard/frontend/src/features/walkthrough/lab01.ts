import { lab01 } from '../topology/lab01';
import type { TopologyHighlight } from '../topology/model';
import type { WalkthroughDefinition } from './model';

const deniedRequest: TopologyHighlight = {
  nodeIds: ['gateway', 'agent', 'registry', 'opa'],
  edgeIds: ['request', 'registry-check', 'registry-return', 'policy', 'policy-blocked'],
};
const environment: TopologyHighlight = { nodeIds: ['idp', 'gateway', 'registry', 'opa'], edgeIds: [] };

export const lab01Walkthrough: WalkthroughDefinition = {
  labId: 'lab-01',
  topology: {
    ...lab01,
    id: 'lab01-walkthrough',
    title: 'Components for this step',
    description: 'Illustrative highlights show the components and request paths involved in the selected instruction.',
    flows: [],
  },
  steps: [
    {
      sectionId: 'start',
      title: 'Start the environment',
      explanation: 'Bring up Keycloak, the registry, OPA, and the tool gateway. Wait for Keycloak before requesting credentials.',
      highlight: environment,
    },
    {
      sectionId: 'credentials',
      title: 'Obtain a client credentials token',
      explanation: 'Keycloak issues the agent a token. Keep using the same shell session so the next commands can refer to it.',
      highlight: { nodeIds: ['idp', 'agent'], edgeIds: ['token', 'token-return'] },
    },
    {
      sectionId: 'unregistered',
      title: 'Test an unregistered agent',
      explanation: 'The gateway can authenticate the client and still deny its read when the registry has no agent entry.',
      highlight: deniedRequest,
    },
    {
      sectionId: 'register',
      title: 'Register the agent in draft state',
      explanation: 'Registration creates the identity record. The draft state still prevents access to the synthetic record.',
      highlight: { ...deniedRequest, nodeIds: ['registry', 'agent', 'gateway', 'opa'] },
    },
    {
      sectionId: 'activate',
      title: 'Activate the agent',
      explanation: 'Set the registry state to active so the agent becomes eligible for actions permitted by policy.',
      highlight: { nodeIds: ['registry'], edgeIds: [] },
    },
    {
      sectionId: 'actions',
      title: 'Allow read and deny delete',
      explanation: 'The read reaches the protected record operation. The delete ends at the gateway because policy denies that action.',
      highlight: {
        nodeIds: [...deniedRequest.nodeIds, 'record'],
        edgeIds: [...deniedRequest.edgeIds, 'policy-return', 'allow'],
      },
    },
    {
      sectionId: 'suspend',
      title: 'Suspend the agent and retry the read',
      explanation: 'The gateway checks the current registry state on the next read. Suspension blocks that read even while the token is still valid.',
      highlight: { ...deniedRequest, nodeIds: ['registry', 'agent', 'gateway', 'opa'] },
    },
    {
      sectionId: 'audit',
      title: 'Inspect the audit and dependency logs',
      explanation: 'Look at the gateway decision alongside the registry and OPA logs from your terminal.',
      highlight: { nodeIds: ['gateway', 'registry', 'opa'], edgeIds: [] },
    },
    {
      sectionId: 'reset',
      title: 'Reset the lab',
      explanation: 'Confirm you own the lab Compose project before stopping it and removing its volumes. Reset deletes the lab registry data.',
      highlight: environment,
    },
  ],
};
