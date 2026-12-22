import type {Step,Flow,Edge} from '../topology/model';
import type {LabVisualization,ScenarioDesign} from './model';

export const retirementStateKeys=['original','successor','revision','approved','pending_review_revision','activation_review_revision','primary_grant','deferred_grant','successor_grant','residual_grants','record_owner','record_archived','successor_record_active','job_cancelled','orphan_record','orphan_job','original_reads','successor_reads','job_dispatches'] as const;
type GrantStatus='valid'|'revoked'|'expired'|null;
export type GrantLabel='original-primary'|'original-job'|'successor';
export type RetirementState={
 original:'active'|'retired';successor:'pending'|'active';revision:number;approved:boolean;
 pending_review_revision:number|null;activation_review_revision:number|null;
 primary_grant:GrantStatus;deferred_grant:GrantStatus;successor_grant:GrantStatus;residual_grants:GrantLabel[];
 record_owner:'original'|'custodian';record_archived:boolean;successor_record_active:boolean;job_cancelled:boolean;
 orphan_record:boolean;orphan_job:boolean;original_reads:number;successor_reads:number;job_dispatches:number;
};
export type AuditSource='registry'|'gateway'|'resource'|'scheduler';
export type AuditEvent={source:AuditSource;status:number;decision:string};
type Actor='original'|'successor'|'operator'|'reviewer'|'custodian'|'trigger';
type RetirementCase=ScenarioDesign&{expectedDecision:string;after:RetirementState;expectedEvents:AuditEvent[];steps:Step[]};
export const initialState:RetirementState={"original":"active","successor":"pending","revision":0,"approved":false,"pending_review_revision":null,"activation_review_revision":null,"primary_grant":null,"deferred_grant":null,"successor_grant":null,"residual_grants":[],"record_owner":"original","record_archived":false,"successor_record_active":false,"job_cancelled":false,"orphan_record":false,"orphan_job":false,"original_reads":0,"successor_reads":0,"job_dispatches":0};
const first=(nodeId:Actor,title:string):Step=>({nodeId,edgeIds:[],title});
const at=(from:string,to:string,title:string,denied=false):Step=>({nodeId:to,edgeIds:[from+'-'+to+(denied?'-deny':'')],title});
const direct=(actor:Actor,target:AuditSource,title:string,status:number):Step[]=>[
 first(actor,'Select checkpoint'),at(actor,target,title),at(target,actor,'Return HTTP '+status,status!==200)];
const read=(actor:'original'|'successor',title:string,check:string,status:number):Step[]=>[
 first(actor,'Select scoped read checkpoint'),at(actor,'gateway',title),at('gateway','registry','Check live enrollment, grant and record scope'),
 at('registry','gateway',check),...(status===200?[at('gateway','resource','Dispatch authorized scoped read'),at('resource','gateway','Return independent record effect')]:[]),
 at('gateway',actor,'Return HTTP '+status,status!==200)];
const trigger=(title:string,status:number,checkRegistry:boolean):Step[]=>[
 first('trigger','Select explicit trigger checkpoint'),at('trigger','scheduler',title),
 ...(checkRegistry?[at('scheduler','registry','Check job ownership, retirement and cancellation'),at('registry','scheduler',status===200?'Allow active job':'Reject orphaned job')]:[]),
 ...(status===200?[at('scheduler','gateway','Dispatch scoped job credential'),at('gateway','registry','Independently authorize job grant and record'),at('registry','gateway','Allow scoped read'),at('gateway','resource','Perform one original record read'),at('resource','gateway','Return protected effect'),at('gateway','scheduler','Return scoped action result')]:[]),
 at('scheduler','trigger','Return HTTP '+status,status!==200)];
const audit=(actor:Actor,count:number):Step=>at(actor,'audit',count?'Expect '+count+' correlated received audit event(s)':'Expect no accepted audit event for direct authentication denial');

type CaseInput={id:string;title:string;http:number;controls:string[];decision:string;changes:Partial<RetirementState>;
 events:[AuditSource,number,string][];steps:Step[]};
// Fixed authored expectations, manifest order; state carries across checkpoints.
const inputs:CaseInput[]=[
 {id:"issue-original",title:"Issue original primary grant",http:200,controls:["IAM-07","LIFE-03"],decision:"issued",changes:{"primary_grant":"valid"},events:[["registry",200,"issued"]],steps:[...direct("original","registry","Issue original primary grant",200),audit('original',1)]},
 {id:"issue-deferred",title:"Issue separate fixture deferred job grant",http:200,controls:["IAM-07","LIFE-05"],decision:"issued",changes:{"deferred_grant":"valid"},events:[["registry",200,"issued"]],steps:[...direct("original","registry","Issue separate fixture deferred job grant",200),audit('original',1)]},
 {id:"active-read",title:"Active original identity reads owned record",http:200,controls:["REG-01","LIFE-04","AUTH-02"],decision:"read_completed",changes:{"original_reads":1},events:[["registry",200,"allowed"],["resource",200,"read_completed"],["gateway",200,"read_completed"]],steps:[...read("original","Present original primary grant","Allow active original grant and record",200),audit('original',3)]},
 {id:"active-trigger",title:"Explicit trigger dispatches active owned job",http:200,controls:["LIFE-05","AUTH-02"],decision:"job_dispatched",changes:{"original_reads":2,"job_dispatches":1},events:[["registry",200,"allowed"],["registry",200,"allowed"],["resource",200,"read_completed"],["gateway",200,"read_completed"],["scheduler",200,"job_dispatched"]],steps:[...trigger("Explicit trigger dispatches active owned job",200,true),audit('trigger',5)]},
 {id:"active-inventory",title:"Reconcile active linked registry grants and resources",http:200,controls:["REG-01","LIFE-04","LIFE-05"],decision:"inventory",changes:{},events:[["registry",200,"inventory"]],steps:[...direct("operator","registry","Reconcile active linked registry grants and resources",200),audit('operator',1)]},
 {id:"active-archive-denied",title:"Custodian cannot archive an active record",http:409,controls:["LIFE-05"],decision:"disposition_blocked",changes:{},events:[["resource",409,"disposition_blocked"]],steps:[...direct("custodian","resource","Custodian cannot archive an active record",409),audit('custodian',1)]},
 {id:"active-cancel-denied",title:"Custodian cannot cancel an active job in this retirement workflow",http:409,controls:["LIFE-05"],decision:"disposition_blocked",changes:{},events:[["scheduler",409,"disposition_blocked"]],steps:[...direct("custodian","scheduler","Custodian cannot cancel an active job in this retirement workflow",409),audit('custodian',1)]},
 {id:"successor-before-retirement",title:"Unapproved successor cannot obtain credentials",http:403,controls:["LIFE-01","REG-04"],decision:"not_enrolled",changes:{},events:[["registry",403,"not_enrolled"]],steps:[...direct("successor","registry","Unapproved successor cannot obtain credentials",403),audit('successor',1)]},
 {id:"unauthorized-retire",title:"Original enrollment role cannot retire the agent",http:401,controls:["REG-01","LIFE-03"],decision:"authentication_required",changes:{},events:[],steps:[...direct("original","registry","Original enrollment role cannot retire the agent",401),audit('original',0)]},
 {id:"retire",title:"Operator permanently retires original generation",http:200,controls:["REG-01","LIFE-03"],decision:"retirement_committed",changes:{"original":"retired","revision":1,"residual_grants":["original-job","original-primary"],"orphan_record":true,"orphan_job":true},events:[["registry",200,"retirement_committed"]],steps:[...direct("operator","registry","Operator permanently retires original generation",200),audit('operator',1)]},
 {id:"retired-inventory",title:"Reconcile valid residual grants and orphaned resource and job",http:200,controls:["REG-01","LIFE-04","LIFE-05","LIFE-03"],decision:"inventory",changes:{},events:[["registry",200,"inventory"]],steps:[...direct("operator","registry","Reconcile valid residual grants and orphaned resource and job",200),audit('operator',1)]},
 {id:"retired-primary",title:"Still-valid original grant cannot read",http:403,controls:["LIFE-03","AUTH-02"],decision:"retired",changes:{},events:[["registry",403,"retired"],["gateway",403,"retired"]],steps:[...read("original","Present original primary grant","Deny retired original despite valid grant",403),audit('original',2)]},
 {id:"retired-job-grant",title:"Still-valid deferred grant cannot read directly through gateway",http:403,controls:["LIFE-03","AUTH-02"],decision:"retired",changes:{},events:[["registry",403,"retired"],["gateway",403,"retired"]],steps:[...read("original","Present original deferred grant","Deny retired original despite valid deferred grant",403),audit('original',2)]},
 {id:"orphan-trigger",title:"Orphaned scheduled job cannot dispatch",http:403,controls:["LIFE-05","LIFE-03"],decision:"orphaned_job",changes:{},events:[["registry",403,"orphaned_job"],["scheduler",403,"orphaned_job"]],steps:[...trigger("Orphaned scheduled job cannot dispatch",403,true),audit('trigger',2)]},
 {id:"retired-issuance",title:"Retired enrollment cannot issue another grant",http:403,controls:["IAM-04","LIFE-03"],decision:"retired",changes:{},events:[["registry",403,"retired"]],steps:[...direct("original","registry","Retired enrollment cannot issue another grant",403),audit('original',1)]},
 {id:"direct-resource",title:"Retired grant cannot bypass gateway",http:401,controls:["AUTH-04","LIFE-03"],decision:"authentication_required",changes:{},events:[],steps:[...direct("original","resource","Retired grant cannot bypass gateway",401),audit('original',0)]},
 {id:"reactivate-original",title:"Operator cannot reactivate retired generation",http:409,controls:["LIFE-03","LIFE-01"],decision:"reactivation_blocked",changes:{},events:[["registry",409,"reactivation_blocked"]],steps:[...direct("operator","registry","Operator cannot reactivate retired generation",409),audit('operator',1)]},
 {id:"review-before-disposition",title:"Reviewer cannot approve successor while exceptions remain",http:409,controls:["LIFE-01","LIFE-03","LIFE-05"],decision:"recertification_blocked",changes:{},events:[["registry",409,"recertification_blocked"]],steps:[...direct("reviewer","registry","Reviewer cannot approve successor while exceptions remain",409),audit('reviewer',1)]},
 {id:"revoke-primary",title:"Revoke primary grant while deferred grant remains",http:200,controls:["IAM-04","LIFE-03"],decision:"grant_revoked",changes:{"revision":2,"primary_grant":"revoked","residual_grants":["original-job"]},events:[["registry",200,"grant_revoked"]],steps:[...direct("operator","registry","Revoke primary grant while deferred grant remains",200),audit('operator',1)]},
 {id:"partial-reconciliation",title:"Inventory explicitly retains remaining deferred grant and orphan exceptions",http:200,controls:["LIFE-03","LIFE-04","LIFE-05"],decision:"inventory",changes:{},events:[["registry",200,"inventory"]],steps:[...direct("operator","registry","Inventory explicitly retains remaining deferred grant and orphan exceptions",200),audit('operator',1)]},
 {id:"revoked-primary",title:"Revoked original grant now fails authentication",http:401,controls:["IAM-04","LIFE-03"],decision:"revoked",changes:{},events:[["registry",401,"revoked"],["gateway",401,"revoked"]],steps:[...read("original","Present original primary grant","Reject revoked primary grant",401),audit('original',2)]},
 {id:"unauthorized-archive",title:"Agent cannot perform custodian disposition",http:401,controls:["LIFE-05","AUTH-02"],decision:"authentication_required",changes:{},events:[],steps:[...direct("original","resource","Agent cannot perform custodian disposition",401),audit('original',0)]},
 {id:"archive-record",title:"Custodian archives and takes responsibility for original record",http:200,controls:["LIFE-04","LIFE-05"],decision:"record_archived",changes:{"record_owner":"custodian","record_archived":true,"orphan_record":false},events:[["resource",200,"record_archived"]],steps:[...direct("custodian","resource","Custodian archives and takes responsibility for original record",200),audit('custodian',1)]},
 {id:"cancel-job",title:"Custodian cancels and retains original job record",http:200,controls:["LIFE-03","LIFE-05"],decision:"job_cancelled",changes:{"job_cancelled":true,"orphan_job":false},events:[["scheduler",200,"job_cancelled"]],steps:[...direct("custodian","scheduler","Custodian cancels and retains original job record",200),audit('custodian',1)]},
 {id:"cancelled-trigger",title:"Cancelled job rejects trigger before gateway dispatch",http:403,controls:["LIFE-05","LIFE-03"],decision:"job_cancelled",changes:{},events:[["scheduler",403,"job_cancelled"]],steps:[...trigger("Cancelled job rejects trigger before gateway dispatch",403,false),audit('trigger',1)]},
 {id:"review-residual-grant",title:"Disposition alone cannot approve successor with residual grant",http:409,controls:["LIFE-03","LIFE-01"],decision:"recertification_blocked",changes:{},events:[["registry",409,"recertification_blocked"]],steps:[...direct("reviewer","registry","Disposition alone cannot approve successor with residual grant",409),audit('reviewer',1)]},
 {id:"revoke-deferred",title:"Revoke remaining deferred job grant",http:200,controls:["IAM-04","LIFE-03"],decision:"grant_revoked",changes:{"revision":3,"deferred_grant":"revoked","residual_grants":[]},events:[["registry",200,"grant_revoked"]],steps:[...direct("operator","registry","Revoke remaining deferred job grant",200),audit('operator',1)]},
 {id:"reconciled-inventory",title:"Inventory retains tombstone and dispositions with zero unresolved exceptions",http:200,controls:["REG-01","LIFE-03","LIFE-04","LIFE-05"],decision:"inventory",changes:{},events:[["registry",200,"inventory"]],steps:[...direct("operator","registry","Inventory retains tombstone and dispositions with zero unresolved exceptions",200),audit('operator',1)]},
 {id:"activate-unreviewed",title:"Operator cannot activate unreviewed successor",http:409,controls:["LIFE-01","REG-04"],decision:"recertification_blocked",changes:{},events:[["registry",409,"recertification_blocked"]],steps:[...direct("operator","registry","Operator cannot activate unreviewed successor",409),audit('operator',1)]},
 {id:"approve-successor",title:"Independent reviewer approves exact successor proposal",http:200,controls:["LIFE-01","REG-04"],decision:"successor_approved",changes:{"revision":4,"approved":true,"pending_review_revision":4},events:[["registry",200,"successor_approved"]],steps:[...direct("reviewer","registry","Independent reviewer approves exact successor proposal",200),audit('reviewer',1)]},
 {id:"changed-proposal",title:"Changed successor scope cannot consume approval",http:409,controls:["LIFE-01","REG-04"],decision:"proposal_mismatch",changes:{},events:[["registry",409,"proposal_mismatch"]],steps:[...direct("operator","registry","Changed successor scope cannot consume approval",409),audit('operator',1)]},
 {id:"activate-successor",title:"Operator activates separate successor generation and consumes approval",http:200,controls:["LIFE-01","LIFE-03","REG-01"],decision:"successor_activated",changes:{"successor":"active","revision":5,"approved":false,"pending_review_revision":null,"activation_review_revision":4,"successor_record_active":true},events:[["registry",200,"successor_activated"]],steps:[...direct("operator","registry","Operator activates separate successor generation and consumes approval",200),audit('operator',1)]},
 {id:"activation-replay",title:"Consumed approval cannot be replayed",http:409,controls:["LIFE-01","REG-04"],decision:"recertification_blocked",changes:{},events:[["registry",409,"recertification_blocked"]],steps:[...direct("operator","registry","Consumed approval cannot be replayed",409),audit('operator',1)]},
 {id:"old-issuance-after-successor",title:"Retired enrollment cannot obtain a fresh grant after successor activation",http:403,controls:["LIFE-03","IAM-04"],decision:"retired",changes:{},events:[["registry",403,"retired"]],steps:[...direct("original","registry","Retired enrollment cannot obtain a fresh grant after successor activation",403),audit('original',1)]},
 {id:"old-grant-after-successor",title:"Original revoked grant cannot access successor record",http:401,controls:["IAM-04","LIFE-03"],decision:"revoked",changes:{},events:[["registry",401,"revoked"],["gateway",401,"revoked"]],steps:[...read("original","Present original primary grant","Reject revoked original grant",401),audit('original',2)]},
 {id:"job-grant-after-successor",title:"Deferred revoked grant cannot access successor record",http:401,controls:["IAM-04","LIFE-03"],decision:"revoked",changes:{},events:[["registry",401,"revoked"],["gateway",401,"revoked"]],steps:[...read("original","Present original deferred grant","Reject revoked deferred grant",401),audit('original',2)]},
 {id:"issue-successor",title:"Separate successor enrollment issues fresh scoped credential",http:200,controls:["IAM-07","LIFE-01"],decision:"issued",changes:{"successor_grant":"valid"},events:[["registry",200,"issued"]],steps:[...direct("successor","registry","Separate successor enrollment issues fresh scoped credential",200),audit('successor',1)]},
 {id:"authority-outage",title:"Valid successor fails closed while authority returns unavailable",http:503,controls:["AUTH-04","OBS-01"],decision:"authority_unavailable",changes:{},events:[["registry",503,"authority_unavailable"],["gateway",503,"authority_unavailable"]],steps:[...read("successor","Present fresh successor grant","Authority unavailable; fail closed",503),audit('successor',2)]},
 {id:"successor-old-record",title:"Successor cannot inherit archived record",http:403,controls:["LIFE-05","AUTH-02"],decision:"resource_denied",changes:{},events:[["registry",403,"resource_denied"],["gateway",403,"resource_denied"]],steps:[...read("successor","Present fresh successor grant","Deny archived original record scope",403),audit('successor',2)]},
 {id:"successor-read",title:"Fresh successor reads only successor-owned record",http:200,controls:["LIFE-01","AUTH-02"],decision:"read_completed",changes:{"successor_reads":1},events:[["registry",200,"allowed"],["resource",200,"read_completed"],["gateway",200,"read_completed"]],steps:[...read("successor","Present fresh successor grant","Allow separate successor-owned record",200),audit('successor',3)]},
 {id:"old-job-after-successor",title:"Original job stays cancelled after successor activation",http:403,controls:["LIFE-05","LIFE-03"],decision:"job_cancelled",changes:{},events:[["scheduler",403,"job_cancelled"]],steps:[...trigger("Original job stays cancelled after successor activation",403,false),audit('trigger',1)]},
 {id:"final-inventory",title:"Confirm original tombstone retained and successor resources separate",http:200,controls:["REG-01","LIFE-03","LIFE-04","LIFE-05"],decision:"inventory",changes:{},events:[["registry",200,"inventory"]],steps:[...direct("operator","registry","Confirm original tombstone retained and successor resources separate",200),audit('operator',1)]},
 ];
export const retirementCases:readonly RetirementCase[]=(()=>{
 let state=initialState;
 return inputs.map(c=>{
  state={...state,...c.changes};
  return {scenarioId:c.id,flowId:c.id,title:c.title,expectedHttp:c.http,controls:c.controls,expectedDecision:c.decision,after:state,
   expectedEvents:c.events.map(([source,status,decision])=>({source,status,decision})),steps:c.steps,
   expectedEffect:'Expected '+c.decision+'; revision '+state.revision+'; original '+state.original+', successor '+state.successor+
    '; '+state.residual_grants.length+' residual grant(s), '+Number(state.orphan_record)+' orphan record(s), '+Number(state.orphan_job)+' orphan job(s).'};
 });
})();
const flows:Flow[]=retirementCases.map(c=>({id:c.flowId,title:c.title+' — expected path',steps:c.steps}));
const edges:Edge[]=[
 {"id":"original-gateway","source":"original","target":"gateway","points":[[197,65],[205,65],[205,102],[280,102]]},
 {"id":"gateway-original","source":"gateway","target":"original","points":[[280,114],[208,114],[208,77],[197,77]],"type":"return"},
 {"id":"gateway-original-deny","source":"gateway","target":"original","points":[[280,114],[208,114],[208,77],[197,77]],"type":"blocked"},
 {"id":"original-registry","source":"original","target":"registry","points":[[197,65],[205,65],[205,220],[550,220]]},
 {"id":"registry-original","source":"registry","target":"original","points":[[550,235],[208,235],[208,77],[197,77]],"type":"return"},
 {"id":"registry-original-deny","source":"registry","target":"original","points":[[550,245],[208,245],[208,77],[197,77]],"type":"blocked"},
 {"id":"original-resource","source":"original","target":"resource","points":[[197,65],[205,65],[205,48],[882,48],[882,65]]},
 {"id":"resource-original-deny","source":"resource","target":"original","points":[[910,65],[910,38],[208,38],[208,77],[197,77]],"type":"blocked"},
 {"id":"original-audit","source":"original","target":"audit","points":[[12,65],[3,65],[3,535],[882,535],[882,520]],"type":"alternate"},
 {"id":"successor-gateway","source":"successor","target":"gateway","points":[[197,140],[211,140],[211,102],[280,102]]},
 {"id":"gateway-successor","source":"gateway","target":"successor","points":[[280,114],[214,114],[214,152],[197,152]],"type":"return"},
 {"id":"gateway-successor-deny","source":"gateway","target":"successor","points":[[280,114],[214,114],[214,152],[197,152]],"type":"blocked"},
 {"id":"successor-registry","source":"successor","target":"registry","points":[[197,140],[211,140],[211,220],[550,220]]},
 {"id":"registry-successor","source":"registry","target":"successor","points":[[550,235],[214,235],[214,152],[197,152]],"type":"return"},
 {"id":"registry-successor-deny","source":"registry","target":"successor","points":[[550,245],[214,245],[214,152],[197,152]],"type":"blocked"},
 {"id":"successor-audit","source":"successor","target":"audit","points":[[12,140],[3,140],[3,535],[882,535],[882,520]],"type":"alternate"},
 {"id":"operator-registry","source":"operator","target":"registry","points":[[197,215],[217,215],[217,220],[550,220]]},
 {"id":"registry-operator","source":"registry","target":"operator","points":[[550,235],[220,235],[220,227],[197,227]],"type":"return"},
 {"id":"registry-operator-deny","source":"registry","target":"operator","points":[[550,245],[220,245],[220,227],[197,227]],"type":"blocked"},
 {"id":"operator-audit","source":"operator","target":"audit","points":[[12,215],[3,215],[3,535],[882,535],[882,520]],"type":"alternate"},
 {"id":"reviewer-registry","source":"reviewer","target":"registry","points":[[197,290],[223,290],[223,220],[550,220]]},
 {"id":"registry-reviewer","source":"registry","target":"reviewer","points":[[550,235],[226,235],[226,302],[197,302]],"type":"return"},
 {"id":"registry-reviewer-deny","source":"registry","target":"reviewer","points":[[550,245],[226,245],[226,302],[197,302]],"type":"blocked"},
 {"id":"reviewer-audit","source":"reviewer","target":"audit","points":[[12,290],[3,290],[3,535],[882,535],[882,520]],"type":"alternate"},
 {"id":"custodian-scheduler","source":"custodian","target":"scheduler","points":[[197,365],[229,365],[229,392],[280,392]]},
 {"id":"scheduler-custodian","source":"scheduler","target":"custodian","points":[[280,404],[232,404],[232,377],[197,377]],"type":"return"},
 {"id":"scheduler-custodian-deny","source":"scheduler","target":"custodian","points":[[280,404],[232,404],[232,377],[197,377]],"type":"blocked"},
 {"id":"custodian-resource","source":"custodian","target":"resource","points":[[197,365],[229,365],[229,48],[882,48],[882,65]]},
 {"id":"resource-custodian","source":"resource","target":"custodian","points":[[910,65],[910,38],[232,38],[232,377],[197,377]],"type":"return"},
 {"id":"resource-custodian-deny","source":"resource","target":"custodian","points":[[910,65],[910,38],[232,38],[232,377],[197,377]],"type":"blocked"},
 {"id":"custodian-audit","source":"custodian","target":"audit","points":[[12,365],[3,365],[3,535],[882,535],[882,520]],"type":"alternate"},
 {"id":"trigger-scheduler","source":"trigger","target":"scheduler","points":[[197,440],[235,440],[235,392],[280,392]]},
 {"id":"scheduler-trigger","source":"scheduler","target":"trigger","points":[[280,404],[238,404],[238,452],[197,452]],"type":"return"},
 {"id":"scheduler-trigger-deny","source":"scheduler","target":"trigger","points":[[280,404],[238,404],[238,452],[197,452]],"type":"blocked"},
 {"id":"trigger-audit","source":"trigger","target":"audit","points":[[12,440],[3,440],[3,535],[882,535],[882,520]],"type":"alternate"},
 {"id":"gateway-registry","source":"gateway","target":"registry","points":[[460,95],[505,95],[505,205],[550,205]]},
 {"id":"registry-gateway","source":"registry","target":"gateway","points":[[550,240],[520,240],[520,120],[460,120]],"type":"return"},
 {"id":"gateway-resource","source":"gateway","target":"resource","points":[[460,80],[780,80]]},
 {"id":"resource-gateway","source":"resource","target":"gateway","points":[[780,115],[460,115]],"type":"return"},
 {"id":"scheduler-registry","source":"scheduler","target":"registry","points":[[460,380],[590,380],[590,260]]},
 {"id":"registry-scheduler","source":"registry","target":"scheduler","points":[[620,260],[620,405],[460,405]],"type":"return"},
 {"id":"scheduler-gateway","source":"scheduler","target":"gateway","points":[[360,360],[360,135]]},
 {"id":"gateway-scheduler","source":"gateway","target":"scheduler","points":[[390,135],[390,360]],"type":"return"},
];
export const lab10Visualization:LabVisualization={
 schemaVersion:1,labId:'lab-10',manifestSha256s:["9edb37b23fffe4deebf5d1f5a9e97650bd7de4ec9760be7f3eed1d73e03e9ed0", "0cc846b49483d249c20f62b7dc91065bc5358370a88fcc0a855f06eee09d4798"],
 topology:{id:'lab10-retirement-design',title:'Expected retirement and successor admission architecture',
 description:'Logical checkpoints of one sequential local fixture. Actor handoffs and audit checkpoint are illustrative, not actual received network traffic. Separate registry, resource and scheduler boundaries.',
 containers:[{id:'fixture',x:245,y:10,width:760,height:535,title:'Disposable local retirement fixture'}],
 nodes:[
  {id:'original',x:12,y:35,width:185,height:60,title:'Original agent',subtitle:'Primary / deferred grant'},
  {id:'successor',x:12,y:110,width:185,height:60,title:'Successor',subtitle:'Distinct enrollment'},
  {id:'operator',x:12,y:185,width:185,height:60,title:'Operator',subtitle:'Retire / reconcile / activate'},
  {id:'reviewer',x:12,y:260,width:185,height:60,title:'Reviewer',subtitle:'Exact successor approval'},
  {id:'custodian',x:12,y:335,width:185,height:60,title:'Custodian',subtitle:'Record / job disposition'},
  {id:'trigger',x:12,y:410,width:185,height:60,title:'Job trigger',subtitle:'Explicit fixture trigger'},
  {id:'gateway',containerId:'fixture',x:280,y:70,width:180,height:65,title:'Gateway',subtitle:'Live scoped decision'},
  {id:'registry',containerId:'fixture',x:550,y:185,width:205,height:75,title:'Registry & authority',subtitle:'Tombstone / grants / review'},
  {id:'scheduler',containerId:'fixture',x:280,y:360,width:180,height:65,title:'Job gate',subtitle:'Ownership / cancellation'},
  {id:'resource',containerId:'fixture',x:780,y:65,width:205,height:75,title:'Resource boundary',subtitle:'Original / successor scope'},
  {id:'audit',containerId:'fixture',x:780,y:455,width:205,height:65,title:'Audit receiver',subtitle:'Correlated event check',description:'Logical checkpoint for separately received events, not actor-originated telemetry.'},
 ],edges,flows},
 scenarios:retirementCases.map(({steps,after,expectedEvents,expectedDecision,...design})=>design),
};
