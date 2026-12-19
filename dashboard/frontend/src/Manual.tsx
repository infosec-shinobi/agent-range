import { useEffect, useId, useState } from 'react';
import { lab01Walkthrough } from './features/walkthrough/lab01';
import ManualMarkdown from './features/walkthrough/ManualMarkdown';
import Walkthrough from './features/walkthrough/Walkthrough';

type ManualView = 'guide' | 'walkthrough';

export default function Manual({ labId }: { labId: string }) {
  const id = useId();
  const [view, setView] = useState<ManualView | null>(null);
  const [guide, setGuide] = useState('');
  const [error, setError] = useState(false);
  const open = view !== null;
  const walkthrough = labId === lab01Walkthrough.labId ? lab01Walkthrough : undefined;

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    let active = true;
    setGuide('');
    setError(false);
    const timer = window.setTimeout(() => controller.abort(), 5000);
    fetch('/api/v1/labs/' + encodeURIComponent(labId) + '/manual', { signal: controller.signal, cache: 'no-store' })
      .then(response => {
        if (!response.ok) throw new Error('Manual unavailable');
        return response.text();
      })
      .then(source => {
        if (!source.trim()) throw new Error('Empty manual');
        if (active) setGuide(source);
      })
      .catch(() => { if (active) setError(true); })
      .finally(() => window.clearTimeout(timer));
    return () => {
      active = false;
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [open, labId]);

  function toggle(next: ManualView) {
    if (view === next) {
      setGuide('');
      setError(false);
      setView(null);
    } else {
      setView(next);
    }
  }

  return <section className="lab-card">
    <h3>Manual mode</h3>
    <p>Run commands yourself from the repository root. Use one shell variant per step. Never run manual labs concurrently with Autopilot. {labId==='lab-01'?'Confirm project ownership before destructive reset. Do not paste tokens into logs.':'Use the native terminal guide for its interactive prompts and local evidence verification.'}</p>
    <div className="manual-controls">
      <button aria-expanded={view === 'guide'} aria-controls={id} onClick={() => toggle('guide')}>
        {view === 'guide' ? 'Hide manual guide' : 'Open Bash / PowerShell guide'}
      </button>
      {walkthrough && <button aria-expanded={view === 'walkthrough'} aria-controls={id} onClick={() => toggle('walkthrough')}>
        {view === 'walkthrough' ? 'Hide guided walkthrough' : 'Open guided walkthrough'}
      </button>}
    </div>
    <div id={id} hidden={!open}>
      {open && (error ? <p role="alert">Manual unavailable. Close and reopen to retry.</p>
        : !guide ? <p role="status">Loading guide…</p>
        : view === 'walkthrough' && walkthrough ? <Walkthrough guide={guide} walkthrough={walkthrough} />
        : <ManualMarkdown source={guide} />)}
    </div>
  </section>;
}
