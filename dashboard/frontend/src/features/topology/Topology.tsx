import { useCallback, useEffect, useId, useRef, useState } from 'react';
import type { KeyboardEvent, ReactNode } from 'react';
import {
  bounds, isDirected, isRelationship, membership, move, orderedContainers, path, relationshipPath, topologyStatuses, validate,
  type Node, type TopologyDefinition, type TopologyHighlight, type TopologyOverlay,
} from './model';
import TopologyLegend, { TopologyArrow } from './TopologyLegend';
import { useTopologyPlayback } from './useTopologyPlayback';

type FlowSelection = { kind: 'flow'; id: string; mode: 'step' | 'whole-path'; index: number; playing: boolean };
type Selection = { kind: 'all' } | { kind: 'node'; id: string } | FlowSelection;

const allComponents: Selection = { kind: 'all' };

function findNode(region: HTMLDivElement | null, nodeId: string) {
  return Array.from(region?.querySelectorAll<SVGGElement>('[data-node]') ?? [])
    .find(node => node.dataset.node === nodeId);
}

export type TopologyProps = {
  data: TopologyDefinition;
  overlay?: TopologyOverlay;
  highlight?: TopologyHighlight;
  initialFlowId?: string;
  initialFlowMode?: FlowSelection['mode'];
  viewportControls?: boolean;
  context?: ReactNode;
  // Node-only annotations preserve authored geometry, edge semantics and selection.
  nodeAnnotations?: Partial<Record<string, { label: string; tone?: Node['tone']; details?: ReactNode }>>;
};

function initialSelection(data: TopologyDefinition, flowId?: string, mode: FlowSelection['mode'] = 'step'): Selection {
  return data.flows.some(flow => flow.id === flowId)
    ? { kind: 'flow', id: flowId!, mode, index: 0, playing: false } : allComponents;
}

export default function Topology(props: TopologyProps) {
  const { data, initialFlowId, initialFlowMode } = props;
  const errors = validate(data);
  if (errors.length) {
    return (
      <section className="lab-card" role="alert">
        <h2>Invalid topology</h2>
        <ul>{errors.map((error, index) => <li key={index}>{error}</li>)}</ul>
      </section>
    );
  }
  return <Diagram key={JSON.stringify([data.id, initialFlowId, initialFlowMode])} {...props} />;
}

function Diagram({ data, overlay, highlight, nodeAnnotations, initialFlowId, initialFlowMode, viewportControls, context }: TopologyProps) {
  const id = useId();
  const region = useRef<HTMLDivElement>(null);
  const packet = useRef<SVGCircleElement>(null);
  const [stepDuration, setStepDuration] = useState(2000);
  const [zoom, setZoom] = useState<'fit' | 'readable' | 'large'>(() =>
    window.matchMedia('(min-width: 1200px)').matches ? 'fit' : 'readable');
  const [state, setState] = useState<{ data: TopologyDefinition; selection: Selection }>({
    data,
    selection: initialSelection(data, initialFlowId, initialFlowMode),
  });
  const selection = state.data === data ? state.selection : initialSelection(data, initialFlowId, initialFlowMode);
  if (state.data !== data) {
    setState({ data, selection });
  }

  const selectedFlow = selection.kind === 'flow' ? selection : undefined;
  const flow = data.flows.find(candidate => candidate.id === selectedFlow?.id);
  const index = selectedFlow?.index ?? 0;
  const wholePath = selectedFlow?.mode === 'whole-path';
  const step = wholePath ? undefined : flow?.steps[index];
  const playing = selectedFlow?.playing === true;
  const inspected = selection.kind === 'node'
    ? data.nodes.find(node => node.id === selection.id)
    : undefined;
  const members = flow ? membership(data, flow) : undefined;
  const relationships = data.edges.some(edge => isRelationship(edge.type));
  const adjacent = inspected
    ? relationships ? relationshipPath(data.edges, inspected.id)
      : data.edges.filter(edge => edge.source === inspected.id || edge.target === inspected.id)
    : [];
  const adjacentIds = new Set(adjacent.map(edge => edge.id));
  const related = new Set(adjacent.flatMap(edge => [edge.source, edge.target]));
  if (inspected) {
    related.add(inspected.id);
  }
  const highlighted = highlight ? new Set(highlight.edgeIds) : wholePath ? members?.edges : new Set(step?.edgeIds);
  const scrollTarget = step?.nodeId ?? highlight?.nodeIds[0];
  const canGoBack = Boolean(flow && index > 0);
  const canGoNext = Boolean(flow && index < flow.steps.length - 1);
  const arrowId = id + 'arrow';
  const arrow = `url(#${arrowId})`;

  const select = (selection: Selection) => setState({ data, selection });
  const clear = () => select(allComponents);

  const finishStep = useCallback(() => {
    if (!flow || !selectedFlow?.playing) return;
    setState(current => {
      if (current.data !== data || current.selection !== selectedFlow) return current;
      const atEnd = selectedFlow.index === flow.steps.length - 1;
      return {
        data,
        selection: {
          ...selectedFlow,
          index: atEnd ? selectedFlow.index : selectedFlow.index + 1,
          playing: !atEnd,
        },
      };
    });
  }, [data, flow, selectedFlow]);
  useTopologyPlayback(playing ? step : undefined, packet, stepDuration, finishStep);

  const togglePlayback = () => {
    if (!flow || !selectedFlow) return;
    const index = !playing && selectedFlow.index === flow.steps.length - 1 ? 0 : selectedFlow.index;
    select({ ...selectedFlow, mode: 'step', index, playing: !playing });
  };

  const advance = (delta: number) => {
    if (!flow) return;
    setState(current => {
      const selection = current.selection;
      if (current.data !== data || selection.kind !== 'flow' || selection.id !== flow.id) return current;
      const next = move(selection.index, delta, flow.steps.length);
      if (next === selection.index && !selection.playing) return current;
      return { data, selection: { ...selection, mode: 'step', index: next, playing: false } };
    });
  };

  const closeInspector = () => {
    const button = inspected && findNode(region.current, inspected.id);
    clear();
    button?.focus();
  };

  const handleKey = (event: KeyboardEvent<HTMLElement>) => {
    const target = event.target;
    if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey ||
        (target instanceof Element && target.closest('input, select, textarea, [contenteditable]'))) {
      return;
    }
    if (event.key === 'Escape' && selection.kind !== 'all') {
      event.preventDefault();
      if (inspected && target instanceof Element && target.closest('.topology-inspector')) {
        closeInspector();
      } else {
        clear();
      }
    } else if (flow && (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) {
      event.preventDefault();
      advance(event.key === 'ArrowLeft' ? -1 : 1);
    }
  };

  useEffect(() => {
    const viewport = region.current;
    if (!viewport || !scrollTarget) return;
    const target = findNode(viewport, scrollTarget);
    if (!target) return;

    const nodeBounds = target.getBoundingClientRect();
    const viewportBounds = viewport.getBoundingClientRect();
    if (nodeBounds.left < viewportBounds.left || nodeBounds.right > viewportBounds.right) {
      viewport.scrollLeft += (nodeBounds.left + nodeBounds.right - viewportBounds.left - viewportBounds.right) / 2;
    }
  }, [step, scrollTarget, zoom]);

  return (
    <section className="lab-card topology" aria-labelledby={id + 'heading'} onKeyDown={handleKey}>
      <h2 id={id + 'heading'}>{data.title}</h2>
      <p>{data.description}</p>
      {context}
      {overlay && <p>{overlay.summary}</p>}
      {viewportControls && <div className="topology-controls topology-zoom">
        <label>Diagram zoom{' '}
          <select aria-label="Diagram zoom" value={zoom}
            onChange={event => setZoom(event.target.value as typeof zoom)}>
            <option value="fit">Fit diagram</option>
            <option value="readable">Readable size</option>
            <option value="large">Enlarged</option>
          </select>
        </label>
      </div>}
      {data.flows.length > 0 && <div className="topology-controls">
        <label>
          Flow{' '}
          <select
            aria-label="Flow"
            value={selectedFlow?.id ?? ''}
            onChange={event => select(event.target.value
              ? { kind: 'flow', id: event.target.value, mode: 'step', index: 0, playing: false }
              : allComponents)}
          >
            <option value="">All components</option>
            {data.flows.map(candidate => <option key={candidate.id} value={candidate.id}>{candidate.title}</option>)}
          </select>
        </label>
        <button disabled={!canGoBack} onClick={() => advance(-1)}>Back</button>
        <button disabled={!canGoNext} onClick={() => advance(1)}>Next</button>
        <button disabled={!flow} onClick={togglePlayback}>{playing ? 'Pause' : 'Play'}</button>
        <label>
          Speed{' '}
          <select
            aria-label="Playback speed"
            value={stepDuration}
            disabled={!flow}
            onChange={event => setStepDuration(Number(event.target.value))}
          >
            <option value={4000}>0.5×</option>
            <option value={2000}>1×</option>
            <option value={1000}>2×</option>
          </select>
        </label>
        <button
          disabled={!selectedFlow}
          aria-pressed={wholePath}
          onClick={() => selectedFlow && select({ ...selectedFlow, mode: wholePath ? 'step' : 'whole-path', playing: false })}
        >
          Whole path
        </button>
        <button
          disabled={!selectedFlow}
          onClick={() => selectedFlow && select({ ...selectedFlow, mode: 'step', index: 0, playing: false })}
        >
          Reset
        </button>
        <button onClick={clear}>Clear</button>
      </div>}
      <TopologyLegend observations={!!overlay} relationships={relationships} edgeTypes={data.edges.map(edge => edge.type ?? 'forward')} />
      <div className="topology-scroll" ref={region} tabIndex={0} aria-label="Scrollable topology" data-zoom={viewportControls ? zoom : undefined}>
        <svg viewBox={bounds(data)} role="group" aria-labelledby={id + 'title'} aria-describedby={id + 'desc'}>
          <title id={id + 'title'}>{data.title}</title>
          <desc id={id + 'desc'}>{data.description}</desc>
          <TopologyArrow id={arrowId} />
          <g className="topology-containers">
            {orderedContainers(data).map(container => (
              <g key={container.id}>
                <rect className="topology-boundary" x={container.x} y={container.y} width={container.width} height={container.height} rx="8" />
                <text x={container.x + 12} y={container.y + 20}>{container.title}</text>
              </g>
            ))}
          </g>
          <g className="topology-edges">
            {data.edges.map(edge => {
              const dimmed = !overlay && (highlight ? !highlighted?.has(edge.id)
                : members ? !members.edges.has(edge.id) : inspected && !adjacentIds.has(edge.id));
              const status = overlay ? overlay.edges[edge.id] ?? 'unknown' : undefined;
              return (
                <path
                  key={edge.id}
                  data-edge-id={edge.id}
                  data-observation={status}
                  d={path(edge)}
                  className={`topology-edge ${edge.type ?? 'forward'}${dimmed ? ' dim' : ''}`}
                  markerEnd={isDirected(edge.type) ? arrow : undefined}
                />
              );
            })}
          </g>
          <g className="topology-highlighted-edges" pointerEvents="none" aria-hidden="true">
            {!overlay && data.edges.filter(edge => highlighted?.has(edge.id) || (!highlight && adjacentIds.has(edge.id))).map(edge => (
              <path key={edge.id} d={path(edge)} className={`topology-edge active ${edge.type ?? 'forward'}`} markerEnd={isDirected(edge.type) ? arrow : undefined} />
            ))}
          </g>
          <g className="topology-nodes">
            {data.nodes.map(node => {
              const current = step?.nodeId === node.id;
              const active = inspected?.id === node.id || current;
              const inFlow = members?.nodes.has(node.id);
              const inHighlight = highlight?.nodeIds.includes(node.id);
              const dimmed = !overlay && (highlight ? !inHighlight : members ? !inFlow : inspected && !related.has(node.id));
              const annotation = overlay?.nodes[node.id];
              const status = overlay ? annotation?.status ?? 'unknown' : undefined;
              const nodeAnnotation = nodeAnnotations?.[node.id];
              const subtitle = overlay ? annotation?.label ?? topologyStatuses.unknown : nodeAnnotation?.label ?? node.subtitle;
              const choose = () => select({ kind: 'node', id: node.id });
              return (
                <g
                  key={node.id}
                  data-node={node.id}
                  role="button"
                  tabIndex={0}
                  aria-label={node.title}
                  aria-description={overlay || relationships || nodeAnnotation ? subtitle : inHighlight ? 'Highlighted for this step' : undefined}
                  data-observation={status}
                  data-tone={nodeAnnotation?.tone ?? node.tone}
                  aria-pressed={active}
                  aria-current={current ? 'step' : undefined}
                  className={`topology-node${active ? ' active' : ''}${inFlow || inHighlight ? ' in-flow' : ''}${dimmed ? ' dim' : ''}`}
                  onClick={choose}
                  onKeyDown={event => {
                    if (event.key === 'Enter' || event.key === ' ') {
                      event.preventDefault();
                      choose();
                    }
                  }}
                >
                  <rect className="topology-focus-ring" x={node.x - 4} y={node.y - 4} width={node.width + 8} height={node.height + 8} rx="10" />
                  <rect className="topology-resource" x={node.x} y={node.y} width={node.width} height={node.height} rx="7" />
                  <text x={node.x + node.width / 2} y={node.y + 25} textAnchor="middle">{node.title}</text>
                  <text className="topology-subtitle" x={node.x + node.width / 2} y={node.y + 45} textAnchor="middle">{subtitle}</text>
                </g>
              );
            })}
          </g>
          <g className="topology-step-markers" pointerEvents="none" aria-hidden="true">
            {flow && data.nodes.map(node => {
              const visits = flow.steps.flatMap((step, index) => step.nodeId === node.id ? [index] : []);
              return visits.length > 0 && (
                <text key={node.id} x={node.x + 5} y={node.y - 7}>
                  {visits.map((visit, position) => (
                    <tspan key={visit} className={step && visit === index ? 'current-visit' : undefined}>
                      {position > 0 && ' · '}{visit + 1}
                    </tspan>
                  ))}
                </text>
              );
            })}
          </g>
          {data.flows.length > 0 && <g className="topology-packets" aria-hidden="true" pointerEvents="none">
            <circle ref={packet} className="topology-packet" r="5" visibility="hidden" />
          </g>}
        </svg>
      </div>
      <div aria-live="polite" aria-atomic="true">
        {flow && step && (
          <div className="topology-detail">
            <small>Step {index + 1} of {flow.steps.length}</small>
            <h3>{step.title}</h3>
            {step.description && <p>{step.description}</p>}
          </div>
        )}
        {flow && wholePath && (
          <div className="topology-detail">
            <small>Whole path · {flow.steps.length} {flow.steps.length === 1 ? 'step' : 'steps'}</small>
            <h3>{flow.title}</h3>
            {flow.description && <p>{flow.description}</p>}
          </div>
        )}
      </div>
      <div aria-live="polite">
        {inspected && (
          <div className="topology-detail topology-inspector">
            <h3>{inspected.title}</h3>
            {inspected.description && <p>{inspected.description}</p>}
            <p>{inspected.group ?? inspected.subtitle}</p>
            {overlay && <p>{overlay.nodes[inspected.id]?.status === 'simulated' ? 'Simulation' : 'Observation'} · {overlay.nodes[inspected.id]?.label ?? topologyStatuses.unknown}</p>}
            {Object.entries(inspected.metadata ?? {}).map(([key, value]) => <p key={key}>{key}: {value}</p>)}
            {nodeAnnotations?.[inspected.id]?.details}
            <button onClick={closeInspector}>Close inspector</button>
          </div>
        )}
      </div>
    </section>
  );
}
