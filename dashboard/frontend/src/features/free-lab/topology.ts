import type { Binding, Plan, Service } from './api';
import type { Node, Edge, Container, TopologyDefinition } from '../topology/model';
import { networksFor, type Network, type PlanState, statePresentation } from './planModel.ts';

const W = 230, H = 62, ROW = 94;
const serviceId = (id: string) => 'service:' + id;
const networkId = (id: Network) => 'network:' + id;
const bindingId = (binding: Binding) => 'binding:' + binding.endpoint_id;
const centerY = (node: Node) => node.y + node.height / 2;
const placement = (x: number, y: number) => ({ x, y, width: W, height: H });
const centeredY = (row: number, count: number, height: number) => 52 + (height - 52 - count * ROW) / 2 + row * ROW;
const list = (values: string[]) => values.length ? values.join(', ') : 'None';
const includedAs = (plan: Plan, service: Service) => plan.requested_service_ids.includes(service.id) ? 'Selected' : 'Dependency';

function serviceNode(plan: Plan, service: Service, x: number, y: number): Node {
  return {
    id: serviceId(service.id), title: service.name, subtitle: includedAs(plan, service),
    containerId: 'project', ...placement(x, y),
    description: service.reason,
    metadata: {
      'Service ID': service.id,
      'Requires': list(service.requires),
      'Conflicts with': list(service.conflicts),
      'Network attachments': list(networksFor(plan, service)),
      'Persistent named volumes': list(service.volumes),
      'Configured endpoints': list(service.endpoints.map(endpoint => endpoint.id + ' · ' + endpoint.container_port + '/tcp · ' + endpoint.scope)),
      'Host bindings': list(plan.bindings.filter(binding => binding.service_id === service.id)
        .map(binding => binding.host_address + ':' + binding.host_port + ' → ' + binding.container_port + '/tcp')),
    },
  };
}

// The API validates the dependency graph before this pure projection is called.
export function dependencyTopology(plan: Plan, scope: string): TopologyDefinition {
  const byId = new Map(plan.services.map(service => [service.id, service]));
  const ranks = new Map<string, number>();
  function rank(id: string): number {
    const prior = ranks.get(id);
    if (prior !== undefined) return prior;
    const value = Math.max(0, ...byId.get(id)!.requires.map(child => rank(child) + 1));
    ranks.set(id, value);
    return value;
  }
  const depth = Math.max(...plan.services.map(service => rank(service.id)));
  const columns = Array.from({ length: depth + 1 }, (_, i) =>
    plan.services.filter(service => rank(service.id) === depth - i));
  const height = Math.max(170, Math.max(...columns.map(column => column.length)) * ROW + 62);
  const width = Math.max(760, columns.length * (W + 100) - 100 + 60);
  const nodes = columns.flatMap((column, index) => column.map((service, row) =>
    serviceNode(plan, service, (width - (columns.length * (W + 100) - 100)) / 2 + index * (W + 100) + 20,
      centeredY(row, column.length, height))));
  const lookup = new Map(nodes.map(node => [node.id, node]));
  const edges: Edge[] = [];
  for (const service of plan.services) {
    const source = lookup.get(serviceId(service.id))!;
    for (const [index, required] of service.requires.entries()) {
      const target = lookup.get(serviceId(required))!;
      const x = source.x + W + 26 + index * (48 / Math.max(1, service.requires.length));
      edges.push({ id: 'requires:' + service.id + ':' + required, source: source.id, target: target.id, type: 'dependency',
        points: [[source.x + W, centerY(source)], [x, centerY(source)], [x, centerY(target)], [target.x, centerY(target)]] });
    }
  }
  return { id: scope + ':dependencies', title: 'Service dependencies',
    description: 'Arrows point from a service to its required dependency. These are declared relationships, not observed requests.',
    containers: [{ id: 'project', title: 'Free Lab project boundary', x: 20, y: 20, width, height }],
    nodes, edges, flows: [] };
}

const networkDescription: Record<Network, string> = {
  control: 'Internal bridge for the security control services and approved relay.',
  workload: 'Internal bridge for workload-facing service attachments.',
  experiment: 'Isolated internal experiment bridge. Use the approved relay; membership does not establish access to a service.',
  ingress: 'Non-internal bridge created by the reviewed gateway publication adapter. Only the approved IPv4 loopback port is published.',
};

export function networkTopology(plan: Plan, scope: string): TopologyDefinition {
  const usedNetworks = new Set(plan.services.flatMap(service => networksFor(plan, service)));
  const groups: Network[] = (['experiment', 'control', 'workload', 'ingress'] as const).filter(network => usedNetworks.has(network));
  const hasBindings = plan.bindings.length > 0;
  const projectX = hasBindings ? 285 : 20;
  const height = Math.max(172, Math.max(plan.services.length, groups.length, plan.bindings.length) * ROW + 62);
  const nodes: Node[] = plan.services.map((service, index) =>
    serviceNode(plan, service, projectX + 30, centeredY(index, plan.services.length, height)));
  const nets = groups.map((network, index): Node => ({
    id: networkId(network), title: network[0].toUpperCase() + network.slice(1) + ' network', subtitle: network === 'ingress' ? 'Published gateway bridge' : 'Internal bridge',
    description: networkDescription[network], containerId: 'project',
    ...placement(projectX + 380, centeredY(index, groups.length, height)),
    metadata: { 'Attached services': list(plan.services.filter(service => networksFor(plan, service).includes(network)).map(service => service.name)),
      'Network ID': network },
  }));
  const bindings = plan.bindings.map((binding): Node => ({
    id: bindingId(binding), title: binding.host_address + ':' + binding.host_port, subtitle: 'TCP loopback binding',
    description: 'A saved or proposed port mapping. This does not establish application reachability.',
    containerId: 'host', ...placement(25, nodes.find(node => node.id === serviceId(binding.service_id))!.y),
    metadata: { 'Endpoint': binding.endpoint_id, 'Service': binding.service_id, 'Container target': binding.container_port + '/tcp' },
  }));
  nodes.push(...nets, ...bindings);
  const lookup = new Map(nodes.map(node => [node.id, node]));
  const edges: Edge[] = [];
  // Allocate a distinct lane and attachment point for each edge. Sharing a
  // vertical segment can look like a network connection that isn't in the plan.
  const attachments = plan.services.flatMap(service => networksFor(plan, service).map(network => ({ service, network })));
  const portY = (node: Node, index: number, total: number) => node.y + 10 + (H - 20) * (index + 1) / (total + 1);
  attachments.forEach(({ service, network }, index) => {
    const source = lookup.get(serviceId(service.id))!;
    const target = lookup.get(networkId(network))!;
    const outgoing = attachments.filter(edge => edge.service.id === service.id);
    const incoming = attachments.filter(edge => edge.network === network);
    const sourceY = portY(source, outgoing.findIndex(edge => edge.network === network), outgoing.length);
    const targetY = portY(target, incoming.findIndex(edge => edge.service.id === service.id), incoming.length);
    const x = source.x + W + 10 + (target.x - source.x - W - 20) * (index + 1) / (attachments.length + 1);
    edges.push({ id: 'attached:' + service.id + ':' + network, source: source.id, target: target.id, type: 'attachment',
      points: [[source.x + W, sourceY], [x, sourceY], [x, targetY], [target.x, targetY]] });
  });
  for (const binding of plan.bindings) {
    const source = lookup.get(bindingId(binding))!;
    const target = lookup.get(serviceId(binding.service_id))!;
    const x = (source.x + W + target.x) / 2;
    edges.push({ id: 'published:' + binding.endpoint_id, source: source.id, target: target.id, type: 'binding',
      points: [[source.x + W, centerY(source)], [x, centerY(source)], [x, centerY(target)], [target.x, centerY(target)]] });
  }
  const containers: Container[] = [
    { id: 'project', title: 'Free Lab project boundary', x: projectX, y: 20, width: 640, height },
    ...(hasBindings ? [{
      id: 'host', title: 'Host loopback', x: 10, y: Math.min(...bindings.map(node => node.y)) - 38, width: 260,
      height: Math.max(...bindings.map(node => node.y + H)) - Math.min(...bindings.map(node => node.y)) + 58,
    }] : []),
  ];
  return { id: scope + ':networks', title: 'Networks and host bindings',
    description: 'Each service appears once. Lines show declared network membership and port mappings, not traffic, direct access, or security verdicts.',
    containers, nodes, edges, flows: [] };
}

export function planAnnotations(plan: Plan, state: PlanState) {
  const display = statePresentation[state];
  const services = plan.services.map(service => [serviceId(service.id), {
    label: includedAs(plan, service) + (display.nodeLabel ? ' · ' + display.nodeLabel : ''), tone: display.tone,
  }] as const);
  const bindings = plan.bindings.map(binding => [bindingId(binding), {
    label: state === 'preview' ? 'Proposed · TCP' : state === 'running' ? 'Binding verified · TCP' :
      state === 'stopped' ? 'Reserved · stopped' : 'Reserved · unverified',
    tone: state === 'running' ? 'positive' as const : state === 'preview' ? undefined : 'muted' as const,
  }] as const);
  return Object.fromEntries([...services, ...bindings]);
}
