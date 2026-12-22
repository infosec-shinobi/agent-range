import {useEffect,useState} from 'react';
import ExecutionProgress from './features/autopilot/ExecutionProgress';
import Results from './Results';
import Timeline from './Timeline';
import {executionLabs,isExecutionLab,isNativeExecutionLab,type ExecutionLab} from './features/autopilot/labExecution';
import {streamStatus,useRunEvents} from './features/autopilot/events';
import Manual from './Manual';
import {traceHandoffId} from './traceApi';
import {cancelRun,clearExecutionLock,getRuns,startRun,type Run, type RunEvidence, type RunSnapshot} from './api';

const recoveryGuide='https://github.com/infosec-shinobi/agent-range/blob/main/dashboard/README.md';

export default function Runs({onOpenTrace}:{onOpenTrace:(runId:string)=>void}){
 const [labId,setLabId]=useState<ExecutionLab>('lab-01');
 const [snapshot,setSnapshot]=useState<RunSnapshot|null>(null);
 const [error,setError]=useState('');
 const [starting,setStarting]=useState(false);
 const [recovering,setRecovering]=useState(false);
 const [cancelling,setCancelling]=useState(false);
 const [cancelError,setCancelError]=useState('');
 const [recoveryError,setRecoveryError]=useState('');
 const [recoveryMessage,setRecoveryMessage]=useState('');
 const [attempt,setAttempt]=useState(0);
 useEffect(()=>{
  let active=true;let timer:number|undefined;let controller:AbortController;
  async function poll(){
   controller=new AbortController();
   const timeout=window.setTimeout(()=>controller.abort(),4000);
   try{const v=await getRuns(controller.signal);if(active){setSnapshot(v);setError('')}}
   catch{if(active)setError('Run status unavailable. Refresh before starting or recovering a run.')}
   finally{window.clearTimeout(timeout);if(active)timer=window.setTimeout(poll,2000)}
  }
  void poll();
  return ()=>{active=false;controller?.abort();window.clearTimeout(timer)};
 },[attempt]);
 async function start(){
  if(starting||recovering||cancelling||error||!snapshot||snapshot.blocked||!snapshot.supported_labs.includes(labId))return;
  if(!window.confirm(executionLabs[labId].confirmation))return;
  setStarting(true);setError('');setCancelError('');setRecoveryError('');setRecoveryMessage('');
  const controller=new AbortController();const timer=window.setTimeout(()=>controller.abort(),5000);
  try{await startRun(labId,controller.signal)}
  catch{setError('Start not confirmed. Check current status before retrying.')}
  finally{window.clearTimeout(timer);setSnapshot(null);setStarting(false);setAttempt(a=>a+1)}
 }
 async function cancel(){
  const latest=snapshot?.latest;
  if(cancelling||error||!latest||latest.status!=='running'||latest.cancel_requested||!isNativeExecutionLab(latest.lab_id))return;
  if(!window.confirm('Request cancellation of this exact native run? The current scenario may finish before cleanup.'))return;
  setCancelling(true);setCancelError('');
  const controller=new AbortController();const timer=window.setTimeout(()=>controller.abort(),5000);
  try{
   const ack=await cancelRun(latest.run_id,controller.signal);
   setSnapshot(previous=>previous?.latest?.run_id===latest.run_id&&previous.latest.status==='running'?ack:previous);
  }
  catch{setCancelError('Cancellation not confirmed. Refresh run status before retrying.')}
  finally{window.clearTimeout(timer);setCancelling(false);setAttempt(a=>a+1)}
 }
 async function recover(){
  const runId=snapshot?.lock_recovery_run_id;
  if(!runId||recovering||error)return;
  setRecovering(true);setRecoveryError('');setRecoveryMessage('');
  const controller=new AbortController();const timer=window.setTimeout(()=>controller.abort(),40000);
  try{
   setSnapshot(await clearExecutionLock(runId,controller.signal));
   setRecoveryMessage('Execution lock cleared. Autopilot can run again.');
  }catch(error){
   setRecoveryError(error instanceof Error&&!controller.signal.aborted?error.message:'Lock recovery could not be confirmed. Refresh status.');
  }finally{
   window.clearTimeout(timer);setRecovering(false);setAttempt(a=>a+1);
  }
 }
 const latest=snapshot?.latest;
 return <section>
  <div className="lab-heading"><h2>Automated lab execution</h2><button onClick={()=>setAttempt(a=>a+1)}>Refresh status</button></div>
  <article className="lab-card">
   <label className="autopilot-lab-picker">Lab <select value={labId} onChange={event=>{if(isExecutionLab(event.target.value))setLabId(event.target.value)}} disabled={starting||recovering}>
    {Object.entries(executionLabs).map(([id,lab])=><option key={id} value={id} disabled={!!snapshot&&!snapshot.supported_labs.includes(id)}>{lab.name}</option>)}
   </select></label>
   <h2>{executionLabs[labId].name}</h2>
   <p>{executionLabs[labId].description}</p>
   <button disabled={starting||recovering||cancelling||!!error||!snapshot||snapshot.blocked||!snapshot.supported_labs.includes(labId)} onClick={()=>void start()}>{starting?'Submitting…':executionLabs[labId].runLabel}</button>
   {snapshot?.blocked&&<p role="status">{latest?.status==='running'?'Lab execution in progress.'
     :latest?.recovery_required?'Execution is paused until recovery is complete.'
     :'Execution is locked. A previous run or evidence maintenance may need attention.'}</p>}
   {latest?.status==='running'&&isNativeExecutionLab(latest.lab_id)&&<>
    <button disabled={cancelling||!!error||latest.cancel_requested} onClick={()=>void cancel()}>{cancelling?'Requesting…':latest.cancel_requested?'Cancellation requested':'Request cancellation'}</button>
    {latest.cancel_requested&&<p role="status">Waiting for a safe scenario boundary and cleanup. The final result may reflect normal completion if it won the race.</p>}
   </>}
   {cancelError&&<p role="alert">{cancelError}</p>}
   {snapshot?.lock_recovery_run_id&&<button disabled={recovering||!!error} onClick={()=>void recover()}>{recovering?'Checking Docker…':'Clear execution lock'}</button>}
   {recoveryError&&<p role="alert">{recoveryError}</p>}
   {recoveryMessage&&<p role="status">{recoveryMessage}</p>}
   {snapshot?.blocked&&latest?.status!=='running'&&<details>
    <summary>Recovery instructions</summary>
    {snapshot.lock_recovery_run_id?<p>Keep the dashboard running. If project resources remain, inspect the exact disposable project shown below before cleaning it up, then retry.</p>
     :<p>{latest&&isNativeExecutionLab(latest.lab_id)?'Confirm the exact native child process has stopped; do not run Docker recovery commands for it.':'Confirm the runner, any Compose commands, and evidence maintenance have stopped.'} Stop the dashboard and follow the guide to inspect <code>data/dashboard-run.lock</code>.</p>}
    <a href={recoveryGuide+(snapshot.lock_recovery_run_id?'#inspect-the-disposable-project':'#recover-an-autopilot-run-with-unconfirmed-cleanup')} target="_blank" rel="noopener noreferrer">Open the PowerShell recovery guide</a>
   </details>}
  </article>
  {error&&<p role="alert">{error}</p>}
  {!snapshot&&!error&&<p role="status">Checking run status…</p>}
  {latest&&<article className="lab-card">
   <small>LATEST RUN · {latest.lab_id.toUpperCase()}</small><h2 className={latest.status==='pass'?'service-available':latest.status==='running'?'':'service-unavailable'}>{latest.status.toUpperCase()}</h2>
   <p>{latest.reason}</p><p>Run ID: {latest.run_id}</p><p>{latest.lab_id==='lab-01'?'Project':'Fixture run'}: {latest.project}</p>
   <p>Started: {new Date(latest.started_at).toLocaleString()}</p>
   {latest.finished_at&&<p>Finished: {new Date(latest.finished_at).toLocaleString()}</p>}
   {latest.exit_code!==null&&<p>Exit code: {latest.exit_code}</p>}
   {latest.evidence_path&&<p>Evidence: {latest.evidence_path}</p>}
   {latest.cancel_requested&&latest.status!=='running'&&<p>Cancellation was requested. The final outcome and validated evidence indicate whether execution stopped or completed normally.</p>}
   {latest.status==='error'&&<p>Execution error is not a failed security assertion.</p>}
  </article>}
  {latest&&<RunProgress key={latest.lab_id + "/" + latest.run_id} run={latest} onOpenTrace={onOpenTrace}/>}
  <Manual key={labId} labId={labId}/>
 </section>
}


function RunProgress({run,onOpenTrace}:{run:Run;onOpenTrace:(runId:string)=>void}){
 const [evidence,setEvidence]=useState<RunEvidence|null>(null);
 const traceId=traceHandoffId(run);
 return <>
  {run.lab_id==='lab-01'?<ExecutionProgress run={run} evidence={evidence}/>:<NativeProgress run={run}/>}
  {run.status!=='running'&&run.evidence_path&&<Results runId={run.run_id} expectedLab={run.lab_id} onEvidence={setEvidence}/>}
  {traceId&&<section className="lab-card"><h3>Trace audit</h3><p>Open this exact run for received spans, expected topology and independent effects. Expected trace gaps do not imply failed security assertions.</p><button onClick={()=>onOpenTrace(traceId)}>Open in Trace Explorer</button></section>}
  {isNativeExecutionLab(run.lab_id)&&run.evidence_path&&<p>Fixture decisions and effects: <code>data/{run.lab_id}/observations/{run.run_id}.json</code>. This run is not part of the Lab 01 archive or scorecard.</p>}
 </>;
}


function NativeProgress({run}:{run:Run}){
 const [attempt,setAttempt]=useState(0);
 const events=useRunEvents(run.run_id,attempt,run.lab_id);
 return <section className="lab-card">
  <h2>Execution progress</h2>
  {run.lab_id==='lab-06'&&<p>Scripted reviewer (not a live human approval). Each scenario starts and tears down its own fixture; provisioning and cleanup events refer to those individual fixtures.</p>}
  {run.lab_id==='lab-07'&&<p>Deterministic proposal stub (not an actual prompt injection or model evaluation). Each scenario starts and tears down its own fixture; deferred context and recovery are exercised within their respective scenarios.</p>}
  {run.lab_id==='lab-08'&&<p>Native OTLP receiver, no Collector mirror. Each scenario has its own fixture lifecycle. A passing assertion can include a deliberately missing or rejected span; trace completeness is audited separately in Trace Explorer.</p>}
  {run.lab_id==='lab-09'&&<p>One shared fixture keeps the original credential across suspension, revocation and recovery. Both gateways consult the live authority; recovery uses a scripted reviewer. The local report records sequential commit-to-observed-denial bounds, not a distributed SLA or runtime isolation.</p>}
  {run.lab_id==='lab-10'&&<p>One shared fixture retains the original tombstone, separate grant/ownership records and consumed successor review. The job gate uses an explicit HTTP trigger, not a real scheduler; review is scripted, not periodic or live human certification. The local report retains inventory, audit and independent effect observations.</p>}
  <p role="status">{streamStatus(events)}</p>
  {(events.connection==='unavailable'||events.connection==='invalid')&&<button onClick={()=>setAttempt(a=>a+1)}>Replay execution events</button>}
  <Timeline rows={events.rows}/>
 </section>;
}
