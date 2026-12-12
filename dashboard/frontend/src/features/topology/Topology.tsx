import {useId,useState,useRef,useEffect} from 'react';
import type {TopologyDefinition} from './model';
import TopologyLegend, { TopologyArrow } from './TopologyLegend';
import {validate,path,bounds,orderedContainers,membership,move} from './model';
export default function Topology({data}:{data:TopologyDefinition}){const errors=validate(data);return errors.length?<section className="lab-card" role="alert"><h2>Invalid topology</h2><ul>{errors.map((e,i)=><li key={i}>{e}</li>)}</ul></section>:<Diagram key={data.id} data={data}/>}
function Diagram({data}:{data:TopologyDefinition}){
 const uid=useId(),[flowId,setFlow]=useState(''),[index,setIndex]=useState(0),[selected,setSelected]=useState('');
 const region=useRef<HTMLDivElement>(null);
 useEffect(()=>{setFlow('');setIndex(0);setSelected('')},[data]);
 const flow=data.flows.find(f=>f.id===flowId),step=flow?.steps[index],node=data.nodes.find(n=>n.id===selected);
 const members=flow?membership(data,flow):undefined;
 const adjacent=new Set(data.edges.filter(e=>e.source===selected||e.target===selected).map(e=>e.id));
 const related=new Set([selected]);for(const e of data.edges)if(adjacent.has(e.id)){related.add(e.source);related.add(e.target)}
 const clear=()=>{setFlow('');setSelected('');setIndex(0)};
 const advance=(d:number)=>{if(flow)setIndex(i=>move(i,d,flow.steps.length))};
 useEffect(()=>{const el=region.current;if(!el||!step)return;const target=Array.from(el.querySelectorAll('[data-node]')).find(n=>n.getAttribute('data-node')===step.nodeId);if(target){const a=target.getBoundingClientRect(),b=el.getBoundingClientRect();if(a.left<b.left||a.right>b.right)el.scrollLeft+=(a.left+a.right-b.left-b.right)/2}},[step]);
 return <section className="lab-card topology" onKeyDown={e=>{if(e.target instanceof HTMLSelectElement||e.target instanceof HTMLInputElement)return;if(e.key==='Escape'){clear();e.preventDefault()}else if(flow&&(e.key==='ArrowLeft'||e.key==='ArrowRight')){advance(e.key==='ArrowLeft'?-1:1);e.preventDefault()}}}>
 <h2>{data.title}</h2><p>{data.description}</p>
 <div className="topology-controls"><label>Flow <select value={flowId} onChange={e=>{setFlow(e.target.value);setIndex(0);setSelected('')}}><option value="">All components</option>{data.flows.map(f=><option key={f.id} value={f.id}>{f.title}</option>)}</select></label><button disabled={!flow||index===0} onClick={()=>advance(-1)}>Back</button><button disabled={!flow||index===flow.steps.length-1} onClick={()=>advance(1)}>Next</button><button onClick={clear}>Clear</button></div>
 <TopologyLegend />
 <div className="topology-scroll" ref={region} tabIndex={0} aria-label="Scrollable topology">
 <svg viewBox={bounds(data)} role="group" aria-labelledby={uid+'title'} aria-describedby={uid+'desc'}>
 <title id={uid+'title'}>{data.title}</title><desc id={uid+'desc'}>{data.description}</desc>
 <TopologyArrow id={uid+'arrow'} />
 <g className="topology-containers">{orderedContainers(data).map(c=><g key={c.id}><rect className="topology-boundary" x={c.x} y={c.y} width={c.width} height={c.height} rx="8"/><text x={c.x+12} y={c.y+20}>{c.title}</text></g>)}</g>
 <g className="topology-edges">{data.edges.map(e=><path key={e.id} d={path(e)} className={`topology-edge ${e.type||'forward'} ${members&&!members.edges.has(e.id)||node&&!adjacent.has(e.id)?'dim':''}`} markerEnd={`url(#${uid}arrow)`}/>)}</g>
 <g className="topology-highlighted-edges" pointerEvents="none">{data.edges.filter(e=>step?.edgeIds.includes(e.id)||adjacent.has(e.id)).map(e=><path key={e.id} d={path(e)} className={`topology-edge active ${e.type||'forward'}`} markerEnd={`url(#${uid}arrow)`}/>)}</g>
 <g className="topology-nodes">{data.nodes.map(n=>{const active=selected===n.id||step?.nodeId===n.id;const choose=()=>{setFlow('');setIndex(0);setSelected(n.id)};return <g key={n.id} data-node={n.id} role="button" tabIndex={0} aria-label={n.title} aria-pressed={active} className={`topology-node ${active?'active':''} ${members&&!members.nodes.has(n.id)||node&&!related.has(n.id)?'dim':''}`} onClick={choose} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();choose()}}}><rect className="topology-resource" x={n.x} y={n.y} width={n.width} height={n.height} rx="7"/><text x={n.x+n.width/2} y={n.y+25} textAnchor="middle">{n.title}</text><text className="topology-subtitle" x={n.x+n.width/2} y={n.y+45} textAnchor="middle">{n.subtitle}</text></g>})}</g>
 <g className="topology-step-markers" pointerEvents="none" aria-hidden="true">{flow&&data.nodes.map(n=>{const visits=flow.steps.flatMap((s,i)=>s.nodeId===n.id?[i+1]:[]);return visits.length?<text key={n.id} x={n.x+5} y={n.y-5}>{visits.join(' · ')}</text>:null})}</g>
 </svg></div>
 {step&&<div className="topology-detail" aria-live="polite"><small>Step {index+1} of {flow?.steps.length}</small><h3>{step.title}</h3><p>{step.description}</p></div>}
 {node&&<div className="topology-detail"><h3>{node.title}</h3><p>{node.description}</p><p>{node.group||node.subtitle}</p>{Object.entries(node.metadata||{}).map(([k,v])=><p key={k}>{k}: {v}</p>)}<button onClick={()=>{const target=Array.from(region.current?.querySelectorAll<SVGGElement>('[data-node]')||[]).find(n=>n.getAttribute('data-node')===selected);clear();target?.focus()}}>Close inspector</button></div>}
 </section>
}
