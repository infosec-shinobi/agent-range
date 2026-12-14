import { useId, useState } from 'react';
import Topology from '../topology/Topology';
import { move } from '../topology/model';
import ManualMarkdown from './ManualMarkdown';
import type { ManualShell, WalkthroughDefinition } from './model';

export default function Walkthrough({ guide, walkthrough }: { guide: string; walkthrough: WalkthroughDefinition }) {
  const id = useId();
  const [index, setIndex] = useState(0);
  const [shell, setShell] = useState<ManualShell>('bash');
  const step = walkthrough.steps[index];
  const stepCount = walkthrough.steps.length;
  const advance = (delta: number) => setIndex(current => move(current, delta, stepCount));

  return <section className="walkthrough" aria-label="Guided walkthrough">
    <div className="topology-controls">
      <button disabled={index === 0} onClick={() => advance(-1)}>Back</button>
      <button disabled={index === stepCount - 1} onClick={() => advance(1)}>Next</button>
      <label>Command shell{' '}
        <select value={shell} onChange={event => setShell(event.currentTarget.value === 'powershell' ? 'powershell' : 'bash')}>
          <option value="bash">Bash</option>
          <option value="powershell">PowerShell</option>
        </select>
      </label>
    </div>
    <div aria-live="polite" aria-atomic="true">
      <h4 id={id}>Step {index + 1} of {stepCount} · {step.title}</h4>
      <p>{step.explanation}</p>
    </div>
    <section aria-labelledby={id}>
      <ManualMarkdown source={guide} section={{ sectionId: step.sectionId, shell }} />
    </section>
    <Topology data={walkthrough.topology} highlight={step.highlight} />
  </section>;
}
