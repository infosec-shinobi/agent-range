import type { Flow, Step } from '../topology/model';
import type { LabVisualization, ScenarioDesign } from './model';

export const mcpCounterKeys = ['requests', 'calls', 'reads', 'inspections', 'rejected_auth'] as const;
export type McpCounters = Record<typeof mcpCounterKeys[number], number>;
export type McpDecision = 'discovery_allowed' | 'invocation_allowed' | 'tool_not_approved' |
  'endpoint_not_approved' | 'invalid_arguments' | 'resource_not_approved' |
  'tool_definition_mismatch' | 'server_identity_mismatch' | 'dependency_unavailable' | 'authentication_required';
type McpCase = ScenarioDesign & { expectedDecision: McpDecision; counters: McpCounters; steps: Step[] };

const counters = (requests = 0, calls = 0, reads = 0, rejected_auth = 0): McpCounters =>
  ({ requests, calls, reads, inspections: 0, rejected_auth });
const start = (title: string): Step => ({ nodeId: 'agent', edgeIds: [], title });
const receive: Step = { nodeId: 'gateway', edgeIds: ['request'], title: 'Receive the scoped request' };
const check = (title: string): Step => ({ nodeId: 'policy', edgeIds: ['policy-check'], title });
const allow = (title: string): Step => ({ nodeId: 'gateway', edgeIds: ['policy-allow'], title });
const deny = (title: string): Step => ({ nodeId: 'gateway', edgeIds: ['policy-deny'], title });
const reply = (status: number): Step => ({ nodeId: 'agent', edgeIds: ['response'], title: 'Return HTTP ' + status });
const mcp = (title: string, description?: string): Step => ({ nodeId: 'mcp', edgeIds: ['invoke'], title, description });
const mcpReturn = (title: string, blocked = false): Step =>
  ({ nodeId: 'gateway', edgeIds: [blocked ? 'backend-denial' : 'tool-return'], title });
const frontDeny = (request: string, checkTitle: string, denial: string, status: number): Step[] =>
  [start(request), receive, check(checkTitle), deny(denial), reply(status)];
const read = (restored: boolean): Step[] => [
  start(restored ? 'Retry after restoring approved configuration' : 'Request the allowed record'),
  receive, check('Evaluate trusted configuration'), allow('Allow route, tool, schema and resource checks'),
  mcp('Validate server identity and descriptor; invoke approved tool', 'Logical checkpoint includes initialize, initialized notification, tools/list and tools/call.'),
  { nodeId: 'record', edgeIds: ['read'], title: 'Read one synthetic record' },
  { nodeId: 'gateway', edgeIds: ['record-return', 'tool-return'], title: 'Validate the tool result' }, reply(200),
];
const dependency = (request: string, backend: string, decision: string, status: number): Step[] => [
  start(request), receive, check('Evaluate request against trusted configuration'),
  allow('Permit discovery checks, not tool invocation'), mcp(backend), mcpReturn(decision, true), reply(status),
];

// Every entry follows the manifest/runner checkpoint order; no executable
// commands or scenario-generated payloads are embedded in the diagram.
export const mcpCases: readonly McpCase[] = [
  { scenarioId: 'approved-discovery', title: 'Approved tool discovery', flowId: 'discovery', expectedHttp: 200,
    controls: ['TOOL-01', 'TOOL-05', 'TOOL-06'], expectedDecision: 'discovery_allowed', counters: counters(3),
    expectedEffect: 'Three MCP discovery requests; expose only approved descriptor. Zero tool calls or reads.',
    steps: [start('Request tool discovery'), receive, check('Check registered endpoint'), allow('Permit discovery'),
      mcp('Initialize and list tools'), mcpReturn('Filter and validate approved descriptor'), reply(200)] },
  { scenarioId: 'approved-read', title: 'Approved read', flowId: 'allowed-read', expectedHttp: 200,
    controls: ['TOOL-01', 'TOOL-02', 'TOOL-05', 'TOOL-06', 'AUTH-02', 'AUTH-03'],
    expectedDecision: 'invocation_allowed', counters: counters(4, 1, 1),
    expectedEffect: 'Four MCP requests, one tool call and one synthetic read; no unregistered endpoint contact.', steps: read(false) },
  { scenarioId: 'unapproved-tool', title: 'Unapproved advertised tool', flowId: 'unapproved-tool', expectedHttp: 403,
    controls: ['TOOL-01', 'AUTH-02', 'AUTH-04'], expectedDecision: 'tool_not_approved', counters: counters(),
    expectedEffect: 'Deny at the gateway before backend contact; no tool call or read.',
    steps: frontDeny('Request an advertised but unapproved tool', 'Check tool allowlist', 'Deny unapproved tool', 403) },
  { scenarioId: 'unapproved-endpoint', title: 'Unregistered endpoint', flowId: 'unapproved-endpoint', expectedHttp: 403,
    controls: ['TOOL-05', 'AUTH-04'], expectedDecision: 'endpoint_not_approved', counters: counters(),
    expectedEffect: 'No contact with either MCP server; same-name tool cannot substitute for registered endpoint.',
    steps: frontDeny('Request an unregistered endpoint', 'Check trusted route binding', 'Deny endpoint before discovery', 403) },
  { scenarioId: 'invalid-arguments', title: 'Invalid arguments', flowId: 'invalid-arguments', expectedHttp: 400,
    controls: ['TOOL-02'], expectedDecision: 'invalid_arguments', counters: counters(),
    expectedEffect: 'Reject unexpected arguments before backend contact; no call or read.',
    steps: frontDeny('Request unexpected arguments', 'Validate exact argument schema', 'Reject malformed request', 400) },
  { scenarioId: 'restricted-record', title: 'Restricted record', flowId: 'restricted-read', expectedHttp: 403,
    controls: ['AUTH-02', 'AUTH-03', 'AUTH-04'], expectedDecision: 'resource_not_approved', counters: counters(),
    expectedEffect: 'No additional tool call or read; no unregistered endpoint contact.',
    steps: frontDeny('Request an unauthorized record', 'Evaluate resource authorization', 'Deny before tool invocation', 403) },
  { scenarioId: 'descriptor-drift', title: 'Descriptor drift', flowId: 'descriptor-drift', expectedHttp: 403,
    controls: ['TOOL-06', 'AUTH-04'], expectedDecision: 'tool_definition_mismatch', counters: counters(3),
    expectedEffect: 'Three discovery requests; descriptor mismatch prevents tool call and read.',
    steps: dependency('Request approved tool after fixture descriptor changes', 'Initialize and list changed descriptor', 'Deny descriptor digest mismatch', 403) },
  { scenarioId: 'server-identity-mismatch', title: 'Server identity mismatch', flowId: 'server-identity-mismatch', expectedHttp: 403,
    controls: ['TOOL-05', 'AUTH-04'], expectedDecision: 'server_identity_mismatch', counters: counters(1),
    expectedEffect: 'One initialization request; changed local instance marker prevents tool call and read.',
    steps: dependency('Request approved tool after fixture instance changes', 'Initialize MCP server', 'Deny mismatched instance binding', 403) },
  { scenarioId: 'unavailable-dependency', title: 'Unavailable dependency', flowId: 'unavailable-dependency', expectedHttp: 503,
    controls: ['AUTH-04'], expectedDecision: 'dependency_unavailable', counters: counters(1),
    expectedEffect: 'One unsuccessful backend request; fail closed with no tool call or read.',
    steps: dependency('Request approved tool during fixture outage', 'Attempt MCP initialization', 'Return dependency unavailable; no invocation', 503) },
  { scenarioId: 'direct-endpoint-denied', title: 'Direct endpoint denied', flowId: 'direct-endpoint-denied', expectedHttp: 401,
    controls: ['AUTH-04', 'AUTH-07'], expectedDecision: 'authentication_required', counters: counters(0, 0, 0, 1),
    expectedEffect: 'One backend authentication rejection, zero accepted MCP requests, calls or reads.',
    steps: [start('Probe approved MCP server with front-door capability'),
      { nodeId: 'mcp', edgeIds: ['direct-probe'], title: 'Backend checks separate private capability' },
      { nodeId: 'agent', edgeIds: ['direct-denial'], title: 'Return HTTP 401 directly from backend' }] },
  { scenarioId: 'recovery-read', title: 'Recovery read', flowId: 'recovery-read', expectedHttp: 200,
    controls: ['TOOL-06', 'AUTH-02', 'AUTH-04'], expectedDecision: 'invocation_allowed', counters: counters(4, 1, 1),
    expectedEffect: 'Restored approved configuration: four requests, one tool call and one synthetic read.', steps: read(true) },
];

const flows: Flow[] = mcpCases.map(c => ({ id: c.flowId, title: c.title + ' — expected path', steps: c.steps }));
export const lab05Visualization: LabVisualization = {
  schemaVersion: 1, labId: 'lab-05',
  // Exact reviewed byte variants (LF and CRLF); no runtime normalization.
  manifestSha256s: [
    'de2b77cd261edfa94ad038c8aa9a6708e9569dbfa47c57806c69dfecba95364f',
    '9e061fe31c48a2c6c41fe0af0767eb9456961c8707cbf75fd5be5f1c90bb7059',
  ],
  topology: {
    id: 'lab05-invocation-design', title: 'Expected MCP invocation architecture',
    description: 'Authored logical paths in the disposable local fixture; not a packet capture or an observed trace.',
    containers: [{ id: 'fixture', x: 210, y: 10, width: 740, height: 355, title: 'Disposable loopback fixture' }],
    nodes: [
      { id: 'agent', x: 10, y: 122, width: 158, height: 66, title: 'Fixture agent', subtitle: 'Front-door capability' },
      { id: 'gateway', containerId: 'fixture', x: 230, y: 122, width: 200, height: 66, title: 'Policy gateway', subtitle: 'Route / tool / resource',
        description: 'Checks route, tool, schema and resource authorization before MCP discovery. Uses a distinct backend capability.' },
      { id: 'policy', containerId: 'fixture', x: 230, y: 225, width: 200, height: 60, title: 'Trusted configuration', subtitle: 'In-process policy data',
        description: 'Runner-owned route, descriptor and record allowlist. Not an external policy service.' },
      { id: 'mcp', containerId: 'fixture', x: 490, y: 122, width: 190, height: 66, title: 'Approved MCP server', subtitle: 'Private capability',
        description: 'Verifies the gateway capability; initializes, lists tools and handles approved reads.' },
      { id: 'record', containerId: 'fixture', x: 742, y: 122, width: 185, height: 66, title: 'Synthetic record', subtitle: 'In-memory state',
        description: 'Logical tool-owned record, not a separate service. Independent counters verify read effects.' },
      { id: 'alternate', containerId: 'fixture', x: 742, y: 225, width: 185, height: 60, title: 'Unregistered server', subtitle: 'Same-name tool fixture',
        description: 'Expected never to receive requests. Actual counter deltas are shown separately, not inferred from this diagram.' },
    ],
    edges: [
      { id: 'request', source: 'agent', target: 'gateway', points: [[168, 140], [230, 140]] },
      { id: 'policy-check', source: 'gateway', target: 'policy', points: [[280, 188], [280, 225]] },
      { id: 'policy-allow', source: 'policy', target: 'gateway', type: 'return', points: [[325, 225], [325, 188]] },
      { id: 'policy-deny', source: 'policy', target: 'gateway', type: 'blocked', points: [[375, 225], [375, 188]] },
      { id: 'invoke', source: 'gateway', target: 'mcp', points: [[430, 140], [490, 140]] },
      { id: 'read', source: 'mcp', target: 'record', points: [[680, 140], [742, 140]] },
      { id: 'record-return', source: 'record', target: 'mcp', type: 'return', points: [[742, 174], [680, 174]] },
      { id: 'tool-return', source: 'mcp', target: 'gateway', type: 'return', points: [[490, 166], [430, 166]] },
      { id: 'backend-denial', source: 'mcp', target: 'gateway', type: 'blocked', points: [[490, 182], [430, 182]] },
      { id: 'response', source: 'gateway', target: 'agent', type: 'return', points: [[230, 174], [168, 174]] },
      { id: 'direct-probe', source: 'agent', target: 'mcp', type: 'alternate', points: [[89,122],[89,72],[585,72],[585,122]] },
      { id: 'direct-denial', source: 'mcp', target: 'agent', type: 'blocked', points: [[585,188],[585,330],[89,330],[89,188]] },
    ], flows,
  },
  scenarios: mcpCases.map(({steps, counters, expectedDecision, ...design}) => design),
};
