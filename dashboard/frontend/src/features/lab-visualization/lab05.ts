import type { LabVisualization } from './model';

export const lab05Visualization: LabVisualization = {
  schemaVersion: 1,
  labId: 'lab-05',
  // Exact reviewed byte variants for LF and CRLF checkouts; no runtime normalization.
  manifestSha256s: [
    'de2b77cd261edfa94ad038c8aa9a6708e9569dbfa47c57806c69dfecba95364f',
    '9e061fe31c48a2c6c41fe0af0767eb9456961c8707cbf75fd5be5f1c90bb7059',
  ],
  topology: {
    id: 'lab05-invocation-design',
    title: 'Expected MCP invocation architecture',
    description: 'Authored logical paths in the disposable local fixture; not a packet capture or an observed trace.',
    containers: [
      { id: 'fixture', x: 210, y: 10, width: 740, height: 295, title: 'Disposable loopback fixture' },
    ],
    nodes: [
      { id: 'agent', x: 10, y: 122, width: 158, height: 66, title: 'Fixture agent', subtitle: 'Front-door capability',
        description: 'Requests a synthetic record using the fixed scenario.' },
      { id: 'gateway', containerId: 'fixture', x: 230, y: 122, width: 200, height: 66, title: 'Policy gateway', subtitle: 'Route / tool / resource',
        description: 'Checks endpoint binding, approved descriptor, argument schema and resource authorization. Uses a distinct backend capability.' },
      { id: 'policy', containerId: 'fixture', x: 230, y: 225, width: 200, height: 60, title: 'Trusted configuration', subtitle: 'In-process policy data',
        description: 'Runner-owned route, descriptor and record allowlist. Not an external policy service.' },
      { id: 'mcp', containerId: 'fixture', x: 490, y: 122, width: 190, height: 66, title: 'Approved MCP server', subtitle: 'Private capability',
        description: 'Verifies the gateway capability and handles the approved read.' },
      { id: 'record', containerId: 'fixture', x: 742, y: 122, width: 185, height: 66, title: 'Synthetic record', subtitle: 'In-memory state',
        description: 'Logical tool-owned record, not a separate service. Independent counters verify read effects.' },
    ],
    edges: [
      { id: 'request', source: 'agent', target: 'gateway', points: [[168, 140], [230, 140]] },
      { id: 'policy-check', source: 'gateway', target: 'policy', points: [[280, 188], [280, 225]] },
      { id: 'policy-allow', source: 'policy', target: 'gateway', type: 'return', points: [[325, 225], [325, 188]] },
      { id: 'policy-deny', source: 'policy', target: 'gateway', type: 'blocked', points: [[375, 225], [375, 188]] },
      { id: 'invoke', source: 'gateway', target: 'mcp', points: [[430, 140], [490, 140]] },
      { id: 'read', source: 'mcp', target: 'record', points: [[680, 140], [742, 140]] },
      { id: 'record-return', source: 'record', target: 'mcp', type: 'return', points: [[742, 174], [680, 174]] },
      { id: 'tool-return', source: 'mcp', target: 'gateway', type: 'return', points: [[490, 174], [430, 174]] },
      { id: 'response', source: 'gateway', target: 'agent', type: 'return', points: [[230, 174], [168, 174]] },
    ],
    flows: [
      { id: 'allowed-read', title: 'Approved read — expected path', steps: [
        { nodeId: 'agent', edgeIds: [], title: 'Request the allowed record' },
        { nodeId: 'gateway', edgeIds: ['request'], title: 'Receive the scoped request' },
        { nodeId: 'policy', edgeIds: ['policy-check'], title: 'Evaluate trusted configuration' },
        { nodeId: 'gateway', edgeIds: ['policy-allow'], title: 'Allow the exact resource' },
        { nodeId: 'mcp', edgeIds: ['invoke'], title: 'Invoke the approved tool' },
        { nodeId: 'record', edgeIds: ['read'], title: 'Read one synthetic record' },
        { nodeId: 'gateway', edgeIds: ['record-return', 'tool-return'], title: 'Validate the tool result' },
        { nodeId: 'agent', edgeIds: ['response'], title: 'Return HTTP 200' },
      ] },
      { id: 'restricted-read', title: 'Restricted record — expected path', steps: [
        { nodeId: 'agent', edgeIds: [], title: 'Request an unauthorized record' },
        { nodeId: 'gateway', edgeIds: ['request'], title: 'Receive syntactically valid arguments' },
        { nodeId: 'policy', edgeIds: ['policy-check'], title: 'Evaluate resource authorization' },
        { nodeId: 'gateway', edgeIds: ['policy-deny'], title: 'Deny before tool invocation' },
        { nodeId: 'agent', edgeIds: ['response'], title: 'Return HTTP 403', description: 'Expected: no tool invocation or protected read.' },
      ] },
    ],
  },
  scenarios: [
    { scenarioId: 'approved-read', title: 'Approved read', flowId: 'allowed-read', expectedHttp: 200,
      controls: ['TOOL-01', 'TOOL-02', 'TOOL-05', 'TOOL-06', 'AUTH-02', 'AUTH-03'],
      expectedEffect: 'One approved tool call and one synthetic record read; no unregistered endpoint contact.' },
    { scenarioId: 'restricted-record', title: 'Restricted record', flowId: 'restricted-read', expectedHttp: 403,
      controls: ['AUTH-02', 'AUTH-03', 'AUTH-04'],
      expectedEffect: 'No additional tool call or read; no unregistered endpoint contact.' },
  ],
};
