import { useId } from 'react';
import { topologyStatuses, type EdgeType, type RelationshipType } from './model';

const edgeLabels: Record<Exclude<EdgeType, RelationshipType | 'dependency'>, string> = {
  forward: 'Forward',
  return: 'Return',
  alternate: 'Alternate',
  blocked: 'Blocked',
};

export function TopologyArrow({ id }: { id: string }) {
  return (
    <defs>
      <marker id={id} markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto">
        <path d="M0 0 L6 3 L0 6 Z" fill="context-stroke" />
      </marker>
    </defs>
  );
}

const relationshipLabels: Record<RelationshipType, string> = {
  mapping: 'Recorded control mapping',
  catalog: 'Current catalog link',
};

export default function TopologyLegend({ observations, relationships, dependencies = false }: { observations: boolean; relationships: boolean; dependencies?: boolean }) {
  const id = useId();
  const labels = relationships ? relationshipLabels : observations ? topologyStatuses : dependencies ? { dependency: 'Declared dependency' } : edgeLabels;

  return (
    <div className="topology-legend" role="group" aria-labelledby={`${id}-title`}>
      <strong id={`${id}-title`}>Legend</strong>
      <ul>
        {Object.entries(labels).map(([type, label]) => {
          const arrowId = `${id}-${type}`;
          return (
            <li key={type}>
              <svg viewBox="0 0 44 18" aria-hidden="true" focusable="false">
                {!relationships && <TopologyArrow id={arrowId} />}
                <path
                  className={`topology-edge ${observations ? '' : type}`}
                  data-observation={observations ? type : undefined}
                  d="M2 9 H42"
                  markerEnd={relationships ? undefined : `url(#${arrowId})`}
                />
              </svg>
              {label}
            </li>
          );
        })}
        <li>
          <svg viewBox="0 0 44 18" aria-hidden="true" focusable="false">
            <rect className="topology-resource" x="9" y="2" width="26" height="14" rx="4" />
          </svg>
          Resource
        </li>
        {!observations && <li>
          <svg viewBox="0 0 44 18" aria-hidden="true" focusable="false">
            <rect className="topology-resource active" x="9" y="2" width="26" height="14" rx="4" />
          </svg>
          Active resource
        </li>}
        {!relationships && <li>
          <svg viewBox="0 0 44 18" aria-hidden="true" focusable="false">
            <rect className="topology-boundary" x="9" y="2" width="26" height="14" rx="4" />
          </svg>
          Boundary
        </li>}
      </ul>
    </div>
  );
}
