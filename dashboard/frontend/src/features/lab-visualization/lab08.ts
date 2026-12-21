import type { Step, Flow } from '../topology/model';
import type { LabVisualization, ScenarioDesign } from './model';

export const telemetryStateKeys=['policy_calls','approvals','consumed','tool_calls','reads','writes','record_state','record_version'] as const;
export type TelemetryState=Record<Exclude<typeof telemetryStateKeys[number],'record_state'>,number>&{record_state:'unchanged'|'changed'};
export const deliveryKeys=['finished','accepted','dropped','failed','mirror_accepted','mirror_failed'] as const;
export type DeliveryStats=Record<typeof deliveryKeys[number],number>;
export const spanNames=['agent.transaction','agent.approval.request','approval.issue','agent.gateway.request','gateway.request','gateway.policy.request','policy.decide','gateway.tool.request','tool.execute'] as const;
export type SpanName=typeof spanNames[number];
type TelemetryCase=ScenarioDesign&{expectedDecision:string;state:TelemetryState;expectedSpans:number;expectedMissing:SpanName[];fault:'dropped'|'failed'|null;steps:Step[]};
const at=(nodeId:string,edge:string,title:string):Step=>({nodeId,edgeIds:[edge],title});
const begin=():Step[]=>[{nodeId:'agent',edgeIds:[],title:'Begin correlated synthetic transaction'}];
const approval=():Step[]=>[at('policy','review','Fixture reviewer requests exact approval'),at('agent','review-return','Return approval reference within transaction')];
const request=():Step[]=>[at('gateway','request','Propagate sampled W3C trace context'),at('policy','policy','Request task/resource/approval policy decision')];
const policyReturn=(title:string)=>at('gateway','policy-return',title);
const reply=(status:number)=>at('agent',status===200?'reply':'deny','Return HTTP '+status);
const tool=(title:string):Step[]=>[at('tool','tool',title),at('gateway','tool-return','Return downstream result')];
// Delivery checkpoints are logical reporting paths, not a claim about export order.
const audit=(title:string):Step[]=>[at('receiver','delivery',title)];
function scenario(id:string,title:string,status:number,controls:string[],decision:string,steps:Step[],opts:{approval?:boolean;tool?:boolean;reads?:number;writes?:number;fault?:'dropped'|'failed'}={}):TelemetryCase{
 const state:TelemetryState={policy_calls:1,approvals:opts.approval?1:0,consumed:opts.approval?1:0,tool_calls:opts.tool?1:0,reads:opts.reads??0,writes:opts.writes??0,record_state:opts.writes?'changed':'unchanged',record_version:opts.writes??0};
 const expectedSpans=5+(opts.approval?2:0)+(opts.tool?2:0);
 return {scenarioId:id,flowId:id,title,expectedHttp:status,controls,expectedDecision:decision,state,expectedSpans,expectedMissing:opts.fault?['tool.execute']:[],fault:opts.fault??null,steps,
  expectedEffect:`${state.tool_calls} tool call(s), ${state.reads} protected read(s), ${state.writes} write(s). ${opts.fault?'Intentional tool-span gap: '+opts.fault+'.':'Complete expected span graph.'}`};
}
export const telemetryCases:readonly TelemetryCase[]=[
 scenario('approved-read','Correlate an approved read across all enforcement boundaries',200,['OBS-01','OBS-06','AUTH-02','MEM-02'],'read_completed',
  [...begin(),...request(),policyReturn('Allow scoped read'),...tool('Execute protected read'),reply(200),...audit('Expect all seven spans at receiver')],{tool:true,reads:1}),
 scenario('missing-approval','Correlate denial of a write without approval',403,['OBS-01','OBS-06','AUTH-02','TOOL-04'],'approval_required',
  [...begin(),...request(),policyReturn('Deny missing approval; no tool dispatch'),reply(403),...audit('Expect complete five-span denial graph')]),
 scenario('approved-write','Correlate reviewer approval consumption and one protected write',200,['OBS-01','OBS-06','AUTH-02','TOOL-04'],'write_completed',
  [...begin(),...approval(),...request(),policyReturn('Consume approval and allow bound write'),...tool('Execute one protected write'),reply(200),...audit('Expect all nine spans, including approval')],{approval:true,tool:true,writes:1}),
 scenario('restricted-resource','Correlate resource-scope denial and deliberate absence of a tool call',403,['OBS-01','OBS-06','AUTH-02','AUTH-03'],'resource_denied',
  [...begin(),...request(),policyReturn('Deny out-of-scope resource; no dispatch'),reply(403),...audit('Expect complete five-span denial graph')]),
 scenario('policy-unavailable','Correlate unavailable policy and fail-closed gateway',503,['OBS-01','OBS-06','AUTH-04'],'policy_unavailable',
  [...begin(),...request(),policyReturn('Policy unavailable; fail closed without dispatch'),reply(503),...audit('Expect complete five-span error graph')]),
 scenario('tool-unavailable','Correlate allowed decision but failed downstream action',503,['OBS-01','OBS-06','AUTH-04','AUTH-02'],'tool_unavailable',
  [...begin(),...request(),policyReturn('Allow scoped operation'),...tool('Attempt unavailable tool; no effect'),reply(503),...audit('Expect complete seven-span error graph')],{tool:true}),
 scenario('missing-tool-span','Detect intentionally omitted tool span despite completed read',200,['OBS-01','OBS-02','OBS-06','AUTH-02'],'read_completed',
  [...begin(),...request(),policyReturn('Allow scoped read'),...tool('Execute protected read; tool span intentionally dropped'),reply(200),...audit('Expect six received spans, one exporter drop')],{tool:true,reads:1,fault:'dropped'}),
 scenario('receiver-rejection','Detect OTLP partial-success rejection despite completed read',200,['OBS-01','OBS-02','OBS-06','AUTH-02'],'read_completed',
  [...begin(),...request(),policyReturn('Allow scoped read'),...tool('Execute protected read; receiver rejects tool span'),reply(200),...audit('Expect six received spans and one receiver rejection')],{tool:true,reads:1,fault:'failed'}),
];
const flows:Flow[]=telemetryCases.map(c=>({id:c.flowId,title:c.title+' — expected path',steps:c.steps}));
export const lab08Visualization:LabVisualization={
 schemaVersion:1,labId:'lab-08',manifestSha256s:["c535d064477489f397fa818d1a6b90f46f6562451eb5f60fc15acaf1aa929016", "929a3ab1d124e9c706fc97890fc990156955460619819b6fb6375fc70ee21db5"],
 topology:{id:'lab08-telemetry-design',title:'Expected correlated transaction and delivery audit',description:'Operational path and logical delivery checkpoint. Not a received span graph, export chronology or network trace.',
 containers:[{id:'fixture',x:230,y:10,width:745,height:365,title:'Disposable local HTTP/OTLP fixture'}],
 nodes:[
  {id:'agent',x:10,y:145,width:180,height:65,title:'Agent workflow',subtitle:'Transaction / reviewer'},
  {id:'gateway',containerId:'fixture',x:275,y:145,width:185,height:65,title:'Gateway',subtitle:'Context / enforcement'},
  {id:'policy',containerId:'fixture',x:730,y:55,width:205,height:65,title:'Policy & approval',subtitle:'Independent decisions'},
  {id:'tool',containerId:'fixture',x:730,y:165,width:205,height:65,title:'Protected tool',subtitle:'Independent effects'},
  {id:'receiver',containerId:'fixture',x:730,y:285,width:205,height:65,title:'OTLP receiver',subtitle:'Received span audit',description:'Logical delivery checkpoint aggregates received spans from fixture services; does not imply that agent alone exports telemetry.'},
 ],
 edges:[
  {id:'request',source:'agent',target:'gateway',points:[[190,157],[275,157]]},
  {id:'reply',source:'gateway',target:'agent',type:'return',points:[[275,180],[190,180]]},
  {id:'deny',source:'gateway',target:'agent',type:'blocked',points:[[275,198],[190,198]]},
  {id:'review',source:'agent',target:'policy',type:'alternate',points:[[75,145],[75,45],[800,45],[800,55]]},
  {id:'review-return',source:'policy',target:'agent',type:'return',points:[[850,55],[850,30],[115,30],[115,145]]},
  {id:'policy',source:'gateway',target:'policy',points:[[460,155],[580,155],[580,75],[730,75]]},
  {id:'policy-return',source:'policy',target:'gateway',type:'return',points:[[730,100],[610,100],[610,175],[460,175]]},
  {id:'tool',source:'gateway',target:'tool',points:[[460,190],[730,190]]},
  {id:'tool-return',source:'tool',target:'gateway',type:'return',points:[[730,215],[640,215],[640,205],[460,205]]},
  {id:'delivery',source:'agent',target:'receiver',type:'alternate',points:[[100,210],[100,310],[730,310]]},
 ],flows},
 scenarios:telemetryCases.map(({steps,state,expectedDecision,expectedSpans,expectedMissing,fault,...design})=>design),
};
