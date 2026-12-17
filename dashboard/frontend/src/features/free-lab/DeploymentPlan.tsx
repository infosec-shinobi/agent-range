import type { Plan } from './api';
import { networksFor } from './planModel';

export default function DeploymentPlan({ plan }: { plan: Plan }) {
  return <>
    <div className="free-lab-table" tabIndex={0} role="region" aria-label="Deployment services">
      <table>
        <thead>
          <tr><th scope="col">Service</th><th scope="col">Included as</th><th scope="col">Networks</th><th scope="col">Persistent volumes</th></tr>
        </thead>
        <tbody>{plan.services.map(service => (
          <tr key={service.id}>
            <th scope="row">{service.name}</th>
            <td>{plan.requested_service_ids.includes(service.id) ? 'Selected' : 'Dependency'}</td>
            <td>{networksFor(plan, service).join(', ') || 'None'}</td>
            <td>{service.volumes.length ? service.volumes.map(volume => <code key={volume}>{volume}</code>) : 'None'}</td>
          </tr>
        ))}</tbody>
      </table>
    </div>
    <h3>Host bindings</h3>
    {plan.bindings.length > 0 ? (
      <ul className="free-lab-bindings">{plan.bindings.map(binding => (
        <li key={binding.endpoint_id}>
          <code>{binding.endpoint_id}</code>
          <span><code>{binding.host_address}:{binding.host_port}</code> → container port {binding.container_port}/{binding.protocol}</span>
        </li>
      ))}</ul>
    ) : <p>None. Services stay on the environment’s internal networks.</p>}
  </>;
}
