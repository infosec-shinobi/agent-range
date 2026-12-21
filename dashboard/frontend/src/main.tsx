import {StrictMode,Suspense,lazy,useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {getHealth} from './api';
import './style.css';
import logoDark from './branding/agent-range-logo-dark.svg';
import logoLight from './branding/agent-range-logo-light.svg';
import Labs from './Labs';
import Services from './Services';
import Runs from './Runs';
import FreeLab from './FreeLab';
import Controls from './Controls';
import Evidence from './Evidence';
import Settings from './Settings';
import Components from './Components';
import { TraceNavigation } from './TraceNavigation';

const TraceExplorer = lazy(() => import('./TraceExplorer'));
const Sandbox = lazy(() => import('./Sandbox'));

const pages = [
 ['Overview','B01','A hands-on lab for AI agent security.'],
 ['Labs','B02','Discover available labs and their manual instructions.'],
 ['Components','J01–J04, J12','Explore component dependencies, service observations and illustrative request flows.'],
 ['Services','B03','Inspect actual service availability.'],
 ['Autopilot','B04–B06','Run automated security assertions and inspect results.'],
 ['Sandbox','C01–C07','Explore controlled security experiments.'],
 ['Free Lab','I04','Configure and manage persistent local lab environments.'],
 ['Controls','F01–F02','Review canonical controls and supporting evidence.'],
 ['Frameworks','G01–G06','Explore versioned mappings to external frameworks.'],
 ['Trace Explorer','E05','Inspect Lab 08 trace continuity, audit decisions and independent effects.'],
 ['Evidence','F03, E08.3','Browse and export multi-lab history; manage Lab 01 pins separately.'],
 ['Settings','F07–F09','Manage evidence storage and retention.']
] as const;
type Page = typeof pages[number][0];
function App(){
 const [page,setPage]=useState<Page>('Overview');
 const [traceRunId,setTraceRunId]=useState<string|null>(null);
 const [traceScenarioId,setTraceScenarioId]=useState<string|undefined>();
 function navigate(next:Page){setTraceRunId(null);setTraceScenarioId(undefined);setPage(next)}
 function openTrace(runId:string,scenarioId?:string){setTraceRunId(runId);setTraceScenarioId(scenarioId);setPage('Trace Explorer')}
 const [dark,setDark]=useState(()=>{try{return localStorage.getItem('eas-theme')!=='light'}catch{return true}});
 const [status,setStatus]=useState<'checking'|'connected'|'unavailable'>('checking');
 const [attempt,setAttempt]=useState(0);
 useEffect(()=>{document.documentElement.dataset.theme=dark?'dark':'light';try{localStorage.setItem('eas-theme',dark?'dark':'light')}catch{}},[dark]);
 useEffect(()=>{
  const controller=new AbortController();
  let active=true;
  setStatus('checking');
  const timer=window.setTimeout(()=>controller.abort(),4000);
  getHealth(controller.signal).then(()=>{if(active)setStatus('connected')}).catch(()=>{if(active)setStatus('unavailable')}).finally(()=>window.clearTimeout(timer));
  return ()=>{active=false;window.clearTimeout(timer);controller.abort()};
 },[attempt]);
 const selected=pages.find(p=>p[0]===page)!;
 return <TraceNavigation.Provider value={openTrace}><div className="shell">
  <aside><div className="brand"><img src={dark ? logoDark : logoLight} alt="Agent Range" width="192" height="47"/></div><nav aria-label="Main navigation">{pages.map(p=><button key={p[0]} aria-current={page===p[0]?'page':undefined} onClick={()=>navigate(p[0])}>{p[0]}</button>)}</nav></aside>
  <main><header><span>Workspace / {page}</span><button onClick={()=>setDark(!dark)}>{dark?'Light mode':'Dark mode'}</button></header>
  <section className="intro"><h1>{page==='Overview'?'Agent Range':page}</h1><p>{selected[2]}</p></section>
  <div className="status"><div><small>LOCAL API</small><strong role="status" className={status}>{status==='connected'?'Connected':status==='checking'?'Checking…':'Unavailable'}</strong><p>API connectivity only; lab services are not checked.</p></div><button onClick={()=>setAttempt(a=>a+1)}>Refresh</button></div>
  {page==='Overview'?<><h2>Explore the workspace</h2><div className="cards">{pages.slice(1).map(p=><button className="tile" key={p[0]} onClick={()=>navigate(p[0])}><small>{p[1]} · {p[0]==='Frameworks'?'PLANNED':'AVAILABLE'}</small><h3>{p[0]}</h3><p>{p[2]}</p><span>Explore →</span></button>)}</div></>:page==='Labs'?<Labs/>:page==='Components'?<Components/>:page==='Services'?<Services/>:page==='Autopilot'?<Runs onOpenTrace={openTrace}/>:page==='Sandbox'?<Suspense fallback={<p role="status">Loading Sandbox…</p>}><Sandbox/></Suspense>:page==='Free Lab'?<FreeLab/>:page==='Controls'?<Controls/>:page==='Trace Explorer'?<Suspense fallback={<p role="status">Loading Trace Explorer…</p>}><TraceExplorer key={traceRunId+'/'+traceScenarioId} initialRunId={traceRunId} initialScenarioId={traceScenarioId}/></Suspense>:page==='Evidence'?<Evidence onOpenTrace={openTrace}/>:page==='Settings'?<Settings/>:<section className="placeholder"><small>{selected[1]} · PLANNED</small><h2>Canonical controls, multiple frameworks</h2><p>Native controls will remain the source of truth. Versioned external mappings will link framework outcomes to controls and evidence. No mappings or compliance results are loaded in B01.</p><button onClick={()=>navigate('Overview')}>Back to overview</button></section>}
  </main></div></TraceNavigation.Provider>
}
createRoot(document.getElementById('root')!).render(<StrictMode><App/></StrictMode>);
