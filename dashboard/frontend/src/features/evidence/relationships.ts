import type { AssertionOutcome, RunEvidence } from '../../api';
import type { Container, Edge, Node, RelationshipType, TopologyDefinition } from '../topology/model';

type Resource = Omit<Node, 'x' | 'y' | 'width' | 'height' | 'containerId'>;
type Link = { source: string; target: string; type: RelationshipType };

const outcomes: Record<AssertionOutcome, { label: string; tone: Node['tone'] }> = {
  pass: { label: 'Pass', tone: 'positive' },
  fail: { label: 'Fail', tone: 'negative' },
  error: { label: 'Error', tone: 'warning' },
  not_run: { label: 'Not run', tone: 'muted' },
};
const assertionId = (id: string) => `assertion:${id}`;
const controlId = (id: string) => `control:${id}`;
const pointId = (point: string) => `point:${point}`;

function column(id: string, title: string, resources: Resource[], x: number, width: number, rowCount: number) {
  const rowHeight = 78;
  const top = 56 + (rowCount - resources.length) * rowHeight / 2;
  const nodes = resources.map((resource, index): Node => ({
    ...resource, x, y: top + index * rowHeight, width, height: 60, containerId: id,
  }));
  const container: Container = {
    id, title, x: x - 12, y: 16, width: width + 24, height: rowCount * rowHeight + 36,
  };
  return { nodes, container };
}

function positionLinks(links: Link[], nodes: Node[]): Edge[] {
  const byId = new Map(nodes.map(node => [node.id, node]));
  const heights = (end: 'source' | 'target') => {
    const counts = new Map<string, number>();
    const visits = new Map<string, number>();
    for (const link of links) counts.set(link[end], (counts.get(link[end]) ?? 0) + 1);
    return (node: Node) => {
      const visit = (visits.get(node.id) ?? 0) + 1;
      visits.set(node.id, visit);
      return node.y + node.height * visit / ((counts.get(node.id) ?? 0) + 1);
    };
  };
  const startHeight = heights('source');
  const endHeight = heights('target');
  return links.map(link => {
    const start = byId.get(link.source)!;
    const end = byId.get(link.target)!;
    const a = start.x + start.width;
    const b = end.x;
    const ay = startHeight(start);
    const by = endHeight(end);
    return {
      ...link,
      id: JSON.stringify([link.source, link.target]),
      points: [[a, ay], [a + 14, ay], [b - 14, by], [b, by]],
    };
  });
}

export function evidenceTopology(evidence: RunEvidence): TopologyDefinition | null {
  const assertions = evidence.scenarios;
  const controlsById = new Map(evidence.controls.map(control => [control.id, control]));
  const controlIds = [...new Set(assertions.flatMap(assertion => assertion.controls))];
  if (controlsById.size !== evidence.controls.length ||
      new Set(assertions.map(assertion => assertion.scenario)).size !== assertions.length ||
      controlIds.some(id => !controlsById.has(id)) ||
      assertions.some(assertion => assertion.controls.length === 0 ||
        new Set(assertion.controls).size !== assertion.controls.length)) {
    return null;
  }

  const controls = controlIds.map(id => controlsById.get(id)!);
  const enforcementPoints = [...new Set(controls.map(control => control.enforcement_point.trim()).filter(Boolean))];

  const assertionNodes = assertions.map((assertion): Resource => {
    const recorded = outcomes[assertion.outcome];
    const actual = assertion.actual === null
      ? assertion.outcome === 'not_run' ? 'Not run' : 'Unknown'
      : String(assertion.actual);
    return {
      id: assertionId(assertion.scenario),
      title: assertion.scenario,
      subtitle: assertion.actual === null && assertion.outcome !== 'not_run' ? `${recorded.label} · HTTP unknown` : recorded.label,
      description: assertion.reason,
      tone: recorded.tone,
      metadata: {
        'Expected HTTP': String(assertion.expected),
        'Actual HTTP': actual,
        'Finished (UTC)': assertion.finished_at
          ? new Date(assertion.finished_at).toISOString()
          : assertion.outcome === 'not_run' ? 'Not run' : 'Unknown',
        'Mapped controls': assertion.controls.join(', '),
      },
    };
  });
  const controlNodes = controls.map((control): Resource => ({
    id: controlId(control.id),
    title: control.id,
    subtitle: control.name,
    description: control.objective,
    metadata: {
      'Enforcement point': control.enforcement_point.trim() || 'Unknown',
      'Effectiveness': 'Not assessed',
    },
  }));
  const enforcementNodes = enforcementPoints.map((point): Resource => ({
    id: pointId(point),
    title: point,
    subtitle: 'Catalog reference',
    metadata: {
      'Mapped controls': controls.filter(control => control.enforcement_point.trim() === point).map(control => control.id).join(', '),
      'Runtime state': 'Unknown',
    },
  }));

  const rowCount = Math.max(assertionNodes.length, controlNodes.length, enforcementNodes.length);
  const columns = [
    column('assertions', 'Recorded assertions', assertionNodes, 22, 194, rowCount),
    column('controls', 'Canonical controls', controlNodes, 318, 216, rowCount),
    column('enforcement', 'Enforcement points', enforcementNodes, 638, 282, rowCount),
  ];
  const nodes = columns.flatMap(item => item.nodes);
  const links: Link[] = [
    ...assertions.flatMap(assertion => assertion.controls.map((id): Link => ({
      source: assertionId(assertion.scenario), target: controlId(id), type: 'mapping',
    }))),
    ...controls.flatMap((control): Link[] => {
      const point = control.enforcement_point.trim();
      return point ? [{ source: controlId(control.id), target: pointId(point), type: 'catalog' }] : [];
    }),
  ];
  return {
    id: `evidence:${evidence.run_id}`,
    title: 'Evidence relationships',
    description: 'Select an assertion, control, or enforcement point to inspect its connected records. Control effectiveness is unassessed.',
    nodes,
    containers: columns.map(item => item.container),
    edges: positionLinks(links, nodes),
    flows: [],
  };
}
