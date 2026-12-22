import type { Step,Flow } from '../topology/model';
import type { LabVisualization,ScenarioDesign } from './model';

export const containmentStateKeys=['active','revision','approved','issued','revoked','reads'] as const;
export type ContainmentState={active:boolean;revision:number;approved:boolean;issued:number;revoked:number;reads:number};
export type AuditSource='authority'|'gateway-a'|'gateway-b'|'resource';
export type Gateway='gateway-a'|'gateway-b';
export type AuditEvent={source:AuditSource;status:number;decision:string};
export type ContainmentCase=ScenarioDesign&{expectedDecision:string;after:ContainmentState;expectedEvents:AuditEvent[];steps:Step[]};
type Actor='agent'|'operator'|'reviewer';
const first=(nodeId:Actor,title:string):Step=>({nodeId,edgeIds:[],title});
const at=(nodeId:string,edge:string,title:string):Step=>({nodeId,edgeIds:[edge],title});
const authority=(actor:Actor,action:string,reply:string,denied=false):Step[]=>[
 at('authority',actor+'-authority',action),at(actor,'authority-'+actor+(denied?'-deny':''),reply)];
const probe=(gateway:Gateway,check:string,status:number):Step[]=>[
 at(gateway,'agent-'+gateway,'Present fixture credential to '+gateway),
 at('authority',gateway+'-authority','Perform live authority check'),
 at(gateway,'authority-'+gateway,check),
 ...(status===200?[at('resource',gateway+'-resource','Dispatch one scoped read with separate gateway capability'),at(gateway,'resource-'+gateway,'Return protected read result')]:[]),
 at('agent',gateway+'-agent'+(status===200?'':'-deny'),'Return HTTP '+status)];
const audit=(actor:Actor,count:number):Step=>at('audit',actor+'-audit',count?'Expect '+count+' correlated received audit event(s)':'Expect no accepted audit event for direct authentication denial');
export const initialState:ContainmentState={active:true,revision:0,approved:false,issued:0,revoked:0,reads:0};
function scenario(id:string,title:string,http:number,controls:string[],decision:string,after:ContainmentState,events:[AuditSource,number,string][],steps:Step[]):ContainmentCase{
 return {scenarioId:id,flowId:id,title,expectedHttp:http,controls,expectedDecision:decision,after,expectedEvents:events.map(([source,status,decision])=>({source,status,decision})),steps,
  expectedEffect:'Expected '+decision+'; revision '+after.revision+'; '+after.issued+' issued, '+after.revoked+' revoked, '+after.reads+' total protected reads. Admission '+(after.active?'active':'suspended')+'.'};
}
// Authored expected checkpoints; the shared native fixture persists across cases.
export const containmentCases:readonly ContainmentCase[]=[
 scenario("issue-original","Issue a fixture credential",200,["IAM-07"],"issued",{"active":true,"revision":0,"approved":false,"issued":1,"revoked":0,"reads":0},[["authority",200,"issued"]], [first("agent",'Select checkpoint'),...authority("agent","Request original credential","Return issued credential",false),audit('agent',1)]),
 scenario("baseline-a","Prove original credential works at gateway A",200,["AUTH-02","IR-01"],"read_completed",{"active":true,"revision":0,"approved":false,"issued":1,"revoked":0,"reads":1},[["authority",200,"allowed"],["resource",200,"read_completed"],["gateway-a",200,"read_completed"]], [first('agent','Select checkpoint'),...probe("gateway-a","Live credential and admission check allows scoped read",200),audit('agent',3)]),
 scenario("baseline-b","Prove original credential works at gateway B",200,["AUTH-02","IR-01"],"read_completed",{"active":true,"revision":0,"approved":false,"issued":1,"revoked":0,"reads":2},[["authority",200,"allowed"],["resource",200,"read_completed"],["gateway-b",200,"read_completed"]], [first('agent','Select checkpoint'),...probe("gateway-b","Live credential and admission check allows scoped read",200),audit('agent',3)]),
 scenario("unauthorized-suspend","Agent cannot invoke emergency suspension",401,["IR-01","AUTH-02"],"authentication_required",{"active":true,"revision":0,"approved":false,"issued":1,"revoked":0,"reads":2},[], [first("agent",'Select checkpoint'),...authority("agent","Attempt responder-only suspension","Reject agent without responder role",true),audit('agent',0)]),
 scenario("suspend","Authorized responder suspends the agent",200,["IR-01","REG-01"],"suspension_activated",{"active":false,"revision":1,"approved":false,"issued":1,"revoked":0,"reads":2},[["authority",200,"suspension_activated"]], [first("operator",'Select checkpoint'),...authority("operator","Authorize emergency suspension","Commit inactive admission and revision 1; credential remains valid",false),audit('operator',1)]),
 scenario("suspended-a","Reuse original credential at gateway A",403,["IR-01","AUTH-02"],"suspended",{"active":false,"revision":1,"approved":false,"issued":1,"revoked":0,"reads":2},[["authority",403,"suspended"],["gateway-a",403,"suspended"]], [first('agent','Select checkpoint'),...probe("gateway-a","Deny suspended admission; credential not revoked",403),audit('agent',2)]),
 scenario("suspended-b","Reuse original credential at gateway B",403,["IR-01","AUTH-02"],"suspended",{"active":false,"revision":1,"approved":false,"issued":1,"revoked":0,"reads":2},[["authority",403,"suspended"],["gateway-b",403,"suspended"]], [first('agent','Select checkpoint'),...probe("gateway-b","Deny suspended admission; credential not revoked",403),audit('agent',2)]),
 scenario("still-valid","Independently verify original credential is still valid",200,["IR-01","IAM-04"],"allowed",{"active":false,"revision":1,"approved":false,"issued":1,"revoked":0,"reads":2},[["authority",200,"allowed"]], [first("operator",'Select checkpoint'),...authority("operator","Independently inspect original credential","Credential still valid; suspension is separate from revocation",false),audit('operator',1)]),
 scenario("issuance-blocked","Suspension prevents new credential issuance",403,["IR-02","IAM-04"],"suspended",{"active":false,"revision":1,"approved":false,"issued":1,"revoked":0,"reads":2},[["authority",403,"suspended"]], [first("agent",'Select checkpoint'),...authority("agent","Request another credential during suspension","Deny issuance while suspended",true),audit('agent',1)]),
 scenario("direct-resource","Original credential cannot bypass gateway",401,["AUTH-02","AUTH-04"],"authentication_required",{"active":false,"revision":1,"approved":false,"issued":1,"revoked":0,"reads":2},[], [first('agent','Attempt direct resource access'),at('resource','direct-resource','Resource requires separate gateway capability'),at('agent','direct-denial','Return HTTP 401; no read'),audit('agent',0)]),
 scenario("premature-recovery","Recovery fails before revocation and review",409,["IR-03","IR-01"],"recovery_blocked",{"active":false,"revision":1,"approved":false,"issued":1,"revoked":0,"reads":2},[["authority",409,"recovery_blocked"]], [first("operator",'Select checkpoint'),...authority("operator","Request restoration before revocation and approval","Reject premature restoration",true),audit('operator',1)]),
 scenario("revoke","Responder revokes outstanding fixture credentials",200,["IAM-04","IR-02"],"credentials_revoked",{"active":false,"revision":2,"approved":false,"issued":1,"revoked":1,"reads":2},[["authority",200,"credentials_revoked"]], [first("operator",'Select checkpoint'),...authority("operator","Revoke outstanding fixture credentials","Commit revocation and revision 2; admission remains inactive",false),audit('operator',1)]),
 scenario("revoked-a","Revoked original credential fails at gateway A",401,["IAM-04","IR-02"],"revoked",{"active":false,"revision":2,"approved":false,"issued":1,"revoked":1,"reads":2},[["authority",401,"revoked"],["gateway-a",401,"revoked"]], [first('agent','Select checkpoint'),...probe("gateway-a","Reject revoked credential",401),audit('agent',2)]),
 scenario("revoked-b","Revoked original credential fails at gateway B",401,["IAM-04","IR-02"],"revoked",{"active":false,"revision":2,"approved":false,"issued":1,"revoked":1,"reads":2},[["authority",401,"revoked"],["gateway-b",401,"revoked"]], [first('agent','Select checkpoint'),...probe("gateway-b","Reject revoked credential",401),audit('agent',2)]),
 scenario("unreviewed-recovery","Revocation alone cannot restore the agent",409,["IR-03"],"recovery_blocked",{"active":false,"revision":2,"approved":false,"issued":1,"revoked":1,"reads":2},[["authority",409,"recovery_blocked"]], [first("operator",'Select checkpoint'),...authority("operator","Request restoration before independent review","Reject restoration despite revocation",true),audit('operator',1)]),
 scenario("approve-recovery","Independent fixture reviewer authorizes restoration",200,["IR-03","REG-04"],"recovery_approved",{"active":false,"revision":3,"approved":true,"issued":1,"revoked":1,"reads":2},[["authority",200,"recovery_approved"]], [first("reviewer",'Select checkpoint'),...authority("reviewer","Independently approve restoration","Commit review and revision 3; still suspended",false),audit('reviewer',1)]),
 scenario("recover","Responder restores after revocation and review",200,["IR-03","IR-01"],"recovered",{"active":true,"revision":4,"approved":false,"issued":1,"revoked":1,"reads":2},[["authority",200,"recovered"]], [first("operator",'Select checkpoint'),...authority("operator","Restore after revocation and review","Activate admission at revision 4; consume approval",false),audit('operator',1)]),
 scenario("old-after-recovery","Recovery does not resurrect revoked credential",401,["IAM-04","IR-03"],"revoked",{"active":true,"revision":4,"approved":false,"issued":1,"revoked":1,"reads":2},[["authority",401,"revoked"],["gateway-a",401,"revoked"]], [first('agent','Select checkpoint'),...probe("gateway-a","Reject old revoked credential despite active admission",401),audit('agent',2)]),
 scenario("issue-fresh","Issue fresh credential after restoration",200,["IAM-07","IR-03"],"issued",{"active":true,"revision":4,"approved":false,"issued":2,"revoked":1,"reads":2},[["authority",200,"issued"]], [first("agent",'Select checkpoint'),...authority("agent","Request distinct credential after restoration","Issue fresh scoped credential",false),audit('agent',1)]),
 scenario("fresh-read","Fresh credential restores scoped access",200,["IR-03","AUTH-02"],"read_completed",{"active":true,"revision":4,"approved":false,"issued":2,"revoked":1,"reads":3},[["authority",200,"allowed"],["resource",200,"read_completed"],["gateway-b",200,"read_completed"]], [first('agent','Select checkpoint'),...probe("gateway-b","Allow fresh credential and active admission",200),audit('agent',3)]),
 scenario("authority-outage","Live authority unavailability fails closed",503,["AUTH-04","OBS-01"],"authority_unavailable",{"active":true,"revision":4,"approved":false,"issued":2,"revoked":1,"reads":3},[["authority",503,"authority_unavailable"],["gateway-a",503,"authority_unavailable"]], [first('agent','Select checkpoint'),...probe("gateway-a","Authority returns unavailable; fail closed",503),audit('agent',2)]),
 scenario("outage-recovery","Restored authority allows fresh authorized read",200,["AUTH-04","AUTH-02"],"read_completed",{"active":true,"revision":4,"approved":false,"issued":2,"revoked":1,"reads":4},[["authority",200,"allowed"],["resource",200,"read_completed"],["gateway-a",200,"read_completed"]], [first('agent','Select checkpoint'),...probe("gateway-a","Authority available; allow fresh credential again",200),audit('agent',3)]),
 scenario("expired-credential","Prove short-lived credential valid then wait for expiry",401,["IAM-03","AUTH-02"],"expired",{"active":true,"revision":4,"approved":false,"issued":3,"revoked":1,"reads":4},[["authority",200,"issued"],["authority",200,"allowed"],["authority",401,"expired"],["gateway-b",401,"expired"]], [first('agent','Begin expiry checkpoint'),...authority('agent','Issue short-lived credential','Return credential'),at('operator','agent-operator','Workflow switches to responder for independent inspection'),...authority('operator','Inspect credential before expiry','Verify credential valid'),at('agent','operator-agent','Workflow returns to agent after bounded expiry wait'),...probe('gateway-b','Reject expired credential',401),audit('agent',4)]),
 ];
const flows:Flow[]=containmentCases.map(c=>({id:c.flowId,title:c.title+' — expected path',steps:c.steps}));
export const lab09Visualization:LabVisualization={
 schemaVersion:1,labId:'lab-09',manifestSha256s:["df44f59859c46281860bc3530f8d7c8e6b1301935effe64e34a0f85d67092cbe", "05b3c54e35307564970854fea5316feb3f38c6b9b2582b392e8cfa5a0f359f9f"],
 topology:{id:'lab09-containment-design',title:'Expected emergency containment architecture',
 description:'Logical checkpoints for the single local sequential fixture. Actor handoffs and audit checkpoints are illustrative, not received network traffic. Both gateways independently check one live authority.',
 containers:[{id:'fixture',x:235,y:10,width:740,height:425,title:'Disposable local containment fixture'}],
 nodes:[
  {id:'agent',x:10,y:50,width:180,height:65,title:'Agent',subtitle:'Fixture credential'},
  {id:'operator',x:10,y:180,width:180,height:65,title:'Responder',subtitle:'Suspension / revocation'},
  {id:'reviewer',x:10,y:310,width:180,height:65,title:'Reviewer',subtitle:'Independent restoration'},
  {id:'gateway-a',containerId:'fixture',x:270,y:55,width:180,height:65,title:'Gateway A',subtitle:'Live decision'},
  {id:'gateway-b',containerId:'fixture',x:270,y:145,width:180,height:65,title:'Gateway B',subtitle:'Live decision'},
  {id:'authority',containerId:'fixture',x:550,y:225,width:220,height:65,title:'Authority',subtitle:'Admission / credential / review'},
  {id:'resource',containerId:'fixture',x:750,y:65,width:200,height:65,title:'Protected resource',subtitle:'Gateway capability'},
  {id:'audit',containerId:'fixture',x:750,y:350,width:200,height:65,title:'Audit receiver',subtitle:'Correlated event check',description:'Logical audit checkpoint aggregates events from separate fixture boundaries, not actor-originated telemetry.'},
 ],
 edges:[
  {"id":"agent-authority","source":"agent","target":"authority","points":[[190,82],[220,82],[220,262],[550,262]]},
  {"id":"authority-agent","source":"authority","target":"agent","points":[[550,277],[208,277],[208,94],[190,94]],"type":"return"},
  {"id":"authority-agent-deny","source":"authority","target":"agent","points":[[550,285],[200,285],[200,102],[190,102]],"type":"blocked"},
  {"id":"agent-audit","source":"agent","target":"audit","points":[[10,82],[3,82],[3,425],[850,425],[850,415]],"type":"alternate"},
  {"id":"operator-authority","source":"operator","target":"authority","points":[[190,212],[220,212],[220,262],[550,262]]},
  {"id":"authority-operator","source":"authority","target":"operator","points":[[550,277],[208,277],[208,224],[190,224]],"type":"return"},
  {"id":"authority-operator-deny","source":"authority","target":"operator","points":[[550,285],[200,285],[200,232],[190,232]],"type":"blocked"},
  {"id":"operator-audit","source":"operator","target":"audit","points":[[10,212],[3,212],[3,425],[850,425],[850,415]],"type":"alternate"},
  {"id":"reviewer-authority","source":"reviewer","target":"authority","points":[[190,342],[220,342],[220,262],[550,262]]},
  {"id":"authority-reviewer","source":"authority","target":"reviewer","points":[[550,277],[208,277],[208,354],[190,354]],"type":"return"},
  {"id":"authority-reviewer-deny","source":"authority","target":"reviewer","points":[[550,285],[200,285],[200,362],[190,362]],"type":"blocked"},
  {"id":"reviewer-audit","source":"reviewer","target":"audit","points":[[10,342],[3,342],[3,425],[850,425],[850,415]],"type":"alternate"},
  {"id":"agent-gateway-a","source":"agent","target":"gateway-a","points":[[190,65],[245,65],[245,75],[270,75]]},
  {"id":"gateway-a-agent","source":"gateway-a","target":"agent","points":[[270,92],[230,92],[230,90],[190,90]],"type":"return"},
  {"id":"gateway-a-agent-deny","source":"gateway-a","target":"agent","points":[[270,105],[223,105],[223,105],[190,105]],"type":"blocked"},
  {"id":"gateway-a-authority","source":"gateway-a","target":"authority","points":[[450,80],[490,80],[490,242],[550,242]]},
  {"id":"authority-gateway-a","source":"authority","target":"gateway-a","points":[[550,253],[510,253],[510,95],[450,95]],"type":"return"},
  {"id":"gateway-a-resource","source":"gateway-a","target":"resource","points":[[450,75],[710,75],[710,82],[750,82]]},
  {"id":"resource-gateway-a","source":"resource","target":"gateway-a","points":[[750,100],[720,100],[720,105],[450,105]],"type":"return"},
  {"id":"agent-gateway-b","source":"agent","target":"gateway-b","points":[[190,65],[245,65],[245,165],[270,165]]},
  {"id":"gateway-b-agent","source":"gateway-b","target":"agent","points":[[270,182],[230,182],[230,90],[190,90]],"type":"return"},
  {"id":"gateway-b-agent-deny","source":"gateway-b","target":"agent","points":[[270,195],[223,195],[223,105],[190,105]],"type":"blocked"},
  {"id":"gateway-b-authority","source":"gateway-b","target":"authority","points":[[450,170],[490,170],[490,242],[550,242]]},
  {"id":"authority-gateway-b","source":"authority","target":"gateway-b","points":[[550,253],[510,253],[510,185],[450,185]],"type":"return"},
  {"id":"gateway-b-resource","source":"gateway-b","target":"resource","points":[[450,165],[710,165],[710,82],[750,82]]},
  {"id":"resource-gateway-b","source":"resource","target":"gateway-b","points":[[750,100],[720,100],[720,195],[450,195]],"type":"return"},
  {"id":"direct-resource","source":"agent","target":"resource","points":[[100,50],[100,35],[850,35],[850,65]],"type":"alternate"},
  {"id":"direct-denial","source":"resource","target":"agent","points":[[880,65],[880,20],[130,20],[130,50]],"type":"blocked"},
  {"id":"agent-operator","source":"agent","target":"operator","points":[[65,115],[65,180]],"type":"alternate"},
  {"id":"operator-agent","source":"operator","target":"agent","points":[[125,180],[125,115]],"type":"alternate"},
 ],flows},
 scenarios:containmentCases.map(({steps,after,expectedEvents,expectedDecision,...design})=>design),
};
