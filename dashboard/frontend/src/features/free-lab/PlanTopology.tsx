import { useMemo, useState } from 'react';
import Topology from '../topology/Topology';
import type { Environment, Observation, Plan } from './api';
import { planIssues, planState, statePresentation } from './planModel';
import { dependencyTopology, networkTopology, planAnnotations } from './topology';

type Props = {
  plan: Plan;
  environment?: Environment;
  observation?: Observation | null;
  checking?: boolean;
  failed?: boolean;
};

export default function PlanTopology({ plan, environment, observation = null, checking, failed }: Props) {
  const [view, setView] = useState<'dependencies' | 'networks'>('dependencies');
  // Include the actual environment identity, not a display name or service list.
  const scope = (environment ? environment.id : 'preview') + ':' + plan.plan_digest;
  const issues = useMemo(() => planIssues(plan), [plan]);
  const definitions = useMemo(() => issues.length ? null : {
    dependencies: dependencyTopology(plan, scope), networks: networkTopology(plan, scope),
  }, [plan, scope, issues]);
  const state = planState(environment, observation, checking, failed);
  const display = statePresentation[state];
  if (!definitions) return <section className="lab-card" role="alert">
    <h2>Deployment topology unavailable</h2>
    <ul>{issues.map(issue => <li key={issue}>{issue}</li>)}</ul>
  </section>;

  return <section className="free-lab-plan-graph" aria-label="Deployment topology">
    <div className="lab-heading free-lab-card-heading"><h2>Deployment topology</h2></div>
    <div className="free-lab-topology-context">
      <div>
        <strong className="free-lab-topology-state" data-plan-state={state}>{display.title}</strong>
        <p>{display.description}</p>
      </div>
      <div className="topology-controls" role="group" aria-label="Deployment diagram view">
        <button aria-pressed={view === 'dependencies'} onClick={() => setView('dependencies')}>Dependencies</button>
        <button aria-pressed={view === 'networks'} onClick={() => setView('networks')}>Networks &amp; bindings</button>
      </div>
      <details className="free-lab-plan-identity">
        <summary>Plan identity</summary>
        <dl className="free-lab-facts">
          <div><dt>Environment</dt><dd>{environment ? <code>{environment.id}</code> : 'Not saved'}</dd></div>
          <div><dt>Revision</dt><dd>{environment?.revision ?? 'Not assigned'}</dd></div>
          <div><dt>Generation</dt><dd>{environment?.generation ? <code>{environment.generation}</code> : 'Not assigned'}</dd></div>
          <div><dt>Catalog version</dt><dd>{plan.catalog_version}</dd></div>
          <div><dt>Plan digest</dt><dd><code>{plan.plan_digest}</code></dd></div>
        </dl>
      </details>
    </div>
    <Topology data={definitions[view]} nodeAnnotations={planAnnotations(plan, state)} />
  </section>;
}
