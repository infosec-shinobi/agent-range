import { useEffect, useState } from 'react';
import { getApprovalFacts, type ApprovalFacts, type ApprovalMode } from './approvalFactsApi';
import type { Recorded } from './factsApi';
import { approvalSnapshotKeys } from './lab06';

type State = { kind:'loading' } | { kind:'error'; message:string } | { kind:'ready'; facts:ApprovalFacts|null };
const labels = { attempts:'Mutation attempts',mutations:'Protected writes',rejected_auth:'Authentication rejections',
  status:'Record status',version:'Record version' };
const stages = [
  { label:'Initial', expected:'expected_start', actual:'start' },
  { label:'Before selected action', expected:'expected_before', actual:'before' },
  { label:'After selected action', expected:'expected_after', actual:'after' },
] as const;

export default function ApprovalFactsPanel({reference,runFinishedAt,mode}:{
  reference:Recorded;runFinishedAt:string;mode:ApprovalMode;
}) {
  const [state,setState]=useState<State>({kind:'loading'});
  const [attempt,retry]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    let active=true;
    const timer=window.setTimeout(()=>controller.abort(),10000);
    getApprovalFacts(reference,runFinishedAt,mode,controller.signal)
      .then(facts=>{if(active)setState({kind:'ready',facts});})
      .catch(error=>{if(active)setState({kind:'error',message:error instanceof Error&&!controller.signal.aborted?
        error.message:'Approval decision/effect facts unavailable.'});})
      .finally(()=>window.clearTimeout(timer));
    return()=>{active=false;controller.abort();window.clearTimeout(timer);};
  },[reference,runFinishedAt,mode,attempt]);
  return <section className="lab-visualization-facts" aria-label="Recorded approval decision and effect facts">
    <div className="lab-heading"><h4>Recorded approval decision and effects</h4>
      <button disabled={state.kind==='loading'} onClick={()=>{setState({kind:'loading'});retry(n=>n+1);}}>Refresh facts</button></div>
    <p>Recorded review mode: <strong>{mode==='scripted_reviewer'?'Scripted fixture reviewer':'Guided terminal reviewer'}</strong>.
      {' '}Not evidence of enterprise identity proof or signed human consent.</p>
    {state.kind==='loading'?<p role="status">Revalidating exact saved report pair…</p>:
      state.kind==='error'?<p role="alert">{state.message} No observed facts attached.</p>:
      !state.facts?<p>No HTTP observation was recorded for this assertion. Decision and state snapshots are unavailable, not zero.</p>:
      <Facts facts={state.facts}/>}
  </section>;
}

function Facts({facts}:{facts:ApprovalFacts}) {
  return <>
    <dl className="historical-metadata">
      <div><dt>Expected decision</dt><dd>{facts.expected_decision}</dd></div>
      <div><dt>Actual decision</dt><dd>{facts.actual_decision??'Not recorded'}</dd></div>
      <div><dt>Response verification</dt><dd className={'evidence-status '+(facts.response_verified?'pass':'error')}>{facts.response_verified?'Verified':'Not verified'}</dd></div>
      <div><dt>Effect verification</dt><dd className={'evidence-status '+(facts.effects_verified?'pass':'error')}>{facts.effects_verified?'Verified':'Not verified'}</dd></div>
      <div><dt>Reviewer preview check</dt><dd>{facts.reviewer_verified?'Verified':'Not verified'}</dd></div>
      <div><dt>Preview reference</dt><dd>{facts.preview_reference_recorded?'Recorded':'Not recorded'}</dd></div>
      <div><dt>Approval reference</dt><dd>{facts.approval_reference_recorded?'Recorded':'Not recorded'}</dd></div>
      <div><dt>Reviewer reference</dt><dd>{facts.reviewer_reference_recorded?'Recorded':'Not recorded'}</dd></div>
    </dl>
    <div className="evidence-table-wrap" role="region" aria-label="Scrollable expected and observed protected state snapshots" tabIndex={0}>
      <table className="evidence-table">
        <thead><tr><th>Protected state</th>{stages.map(s=><th key={s.actual}>{s.label} (expected / observed)</th>)}</tr></thead>
        <tbody>{approvalSnapshotKeys.map(key=><tr key={key}><td>{labels[key]}</td>
          {stages.map(s=><td key={s.actual}>{facts[s.expected][key]} / <strong className={facts[s.actual][key]!==facts[s.expected][key]?'evidence-status error':''}>{facts[s.actual][key]}</strong></td>)}
        </tr>)}</tbody>
      </table>
    </div>
    <p>Selected action counter deltas (after minus before): {facts.after.attempts-facts.before.attempts} mutation attempt(s) and {facts.after.mutations-facts.before.mutations} write(s).
      {' '}Before includes any setup operations; compare before and after rather than attributing setup writes to the selected action. Negative deltas, if recorded, indicate counter disagreement rather than negative operations.</p>
    <p>Reference presence is not proof of approval validity or current lifecycle state. Snapshots are bounded fixture evidence, not an observed event sequence.</p>
  </>;
}
