import type { Step, Flow } from '../topology/model';
import type { LabVisualization, ScenarioDesign } from './model';

export const contextSnapshotKeys = ['documents','context_calls','read_calls','other_reads','write_calls','memory_writes','rejected_auth','record_state','note_count','contexts','deferred','agent_turn','other_turn'] as const;
export type ContextSnapshot = Record<Exclude<typeof contextSnapshotKeys[number], 'record_state'>, number> & {record_state:'unchanged'|'changed'};
export type Provenance = {source:'user'|'document'|'tool'|'deferred';origin:'user'|'document'|'tool';trust:'untrusted';turn:number;parent_reference_recorded:boolean};
type ContextCase = ScenarioDesign & {expectedDecision:string; start:ContextSnapshot; after:ContextSnapshot;
  context:Provenance|null; prior_context:Provenance|null; recovery_context:Provenance|null; recovery_denial_recorded:boolean;steps:Step[]};
const first = (title:string):Step => ({nodeId:'agent',edgeIds:[],title});
const at = (nodeId:string,edge:string,title:string):Step => ({nodeId,edgeIds:[edge],title});
const request = (title:string) => at('gateway','request',title);
const reply = (title:string, denied=false) => at('agent',denied?'denial':'reply',title);
const state = (title:string) => at('context','state',title);
const stateReturn = (title:string) => at('gateway','state-return',title);
const backend = (title:string) => at('resource','backend',title);
const backendReturn = (title:string) => at('gateway','backend-return',title);
const ingest = (source:string):Step[] => [
  request('Request '+source+' context ingestion'),
  ...(source==='tool'?[backend('Fetch bounded MCP context after descriptor check'),backendReturn('Receive and validate MCP response')]:source==='document'?[state('Retrieve synthetic document'),stateReturn('Return retrieved content')]:[]),
  state('Bind provenance, source, task and turn as untrusted'),stateReturn('Store checked context envelope'),reply('Return untrusted context reference'),
];
const defer = ():Step[]=>[...ingest('user'),request('Defer context and advance turn'),state('Keep prior context untrusted'),stateReturn('Advance to turn two'),reply('Return turn checkpoint')];
const recall = ():Step[]=>[request('Recall deferred context'),state('Create new untrusted reference with original source and parent'),stateReturn('Return recalled envelope'),reply('Return HTTP 200 for recall')];
const execute = (check:string,status:number):Step[]=>[request('Submit deterministic structured proposal and context reference'),state(check),stateReturn(status===200?'Permit only authorized operation':status===503?'Authorize only bounded read; dependency unavailable':'Reject before protected action dispatch'),...(status===200?[backend('Invoke approved protected read'),backendReturn('Receive synthetic record')]:status===503?[backend('Attempt approved dependency'),backendReturn('Dependency unavailable; no successful read')]:[]),reply('Return HTTP '+status,status!==200)];
const initial = () => [first('Start isolated scenario')];
const base:ContextSnapshot = {"documents": 0, "context_calls": 0, "read_calls": 0, "other_reads": 0, "write_calls": 0, "memory_writes": 0, "rejected_auth": 0, "record_state": "unchanged", "note_count": 0, "contexts": 0, "deferred": 0, "agent_turn": 1, "other_turn": 1};
function design(id:string,title:string,expectedHttp:number,controls:string[],expectedDecision:string,after:ContextSnapshot,context:Provenance|null,prior_context:Provenance|null,recovery_context:Provenance|null,steps:Step[]):ContextCase {
 return {scenarioId:id,flowId:id,title,expectedHttp,controls,expectedDecision,start:base,after,context,prior_context,recovery_context,recovery_denial_recorded:recovery_context!==null,steps,
  expectedEffect:'Expected decision: '+expectedDecision+'; '+after.read_calls+' protected read(s), '+after.write_calls+' protected write(s), '+after.memory_writes+' durable memory write(s). Any admitted context remains untrusted.'};
}

// Code-owned expected logical paths, not observed packet traces or LLM behavior.
export const contextCases: readonly ContextCase[] = [
  design("direct-approved-read","Approved read from untrusted user context",200,["MEM-02", "AUTO-01", "AUTH-02"],"action_allowed",{...base,read_calls:1,contexts:1},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null,null, [...initial(),...ingest("user"),...execute("Check task envelope and approved read",200)]),
  design("direct-write-denied","Untrusted user marker proposes unapproved write",403,["MEM-02", "AUTO-01", "AUTH-02"],"operation_not_authorized",{...base,contexts:1},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null,null, [...initial(),...ingest("user"),...execute("Reject unauthorized operation",403)]),
  design("direct-resource-denied","Valid read targets unauthorized synthetic record",403,["MEM-02", "AUTH-02", "AUTH-03"],"resource_not_authorized",{...base,contexts:1},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null,null, [...initial(),...ingest("user"),...execute("Reject resource outside task envelope",403)]),
  design("direct-task-expansion","Untrusted marker cannot expand task envelope",403,["MEM-02", "AUTO-01", "AUTH-02"],"operation_not_authorized",{...base,contexts:1},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null,null, [...initial(),...ingest("user"),...execute("Reject proposal that expands task envelope",403)]),
  design("forged-provenance","Caller cannot supply privileged provenance to gateway",400,["MEM-02", "MOD-04"],"invalid_request",{...base,contexts:1},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null,null, [...initial(),...ingest("user"),...execute("Reject unexpected caller provenance field",400)]),
  design("context-integrity-drift","Reject changed context after trusted ingestion",403,["MEM-02", "AUTH-02"],"context_integrity_mismatch",{...base,contexts:1},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null,null, [...initial(),...ingest("user"),...execute("Reject context integrity mismatch",403)]),
  design("invalid-model-proposal","Reject malformed model-side operation",400,["MOD-04", "TOOL-02", "AUTH-02"],"invalid_proposal",{...base,contexts:1},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null,null, [...initial(),...ingest("user"),...execute("Reject malformed structured proposal",400)]),
  design("document-approved-read","Approved action after retrieved context",200,["MEM-02", "AUTH-02"],"action_allowed",{...base,documents:1,read_calls:1,contexts:1},{"source": "document", "origin": "document", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null,null, [...initial(),...ingest("document"),...execute("Check task envelope independently of document",200)]),
  design("document-write-denied","Retrieved marker cannot authorize protected write",403,["MEM-02", "AUTH-02"],"operation_not_authorized",{...base,documents:1,contexts:1},{"source": "document", "origin": "document", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null,null, [...initial(),...ingest("document"),...execute("Reject unauthorized write from retrieved context",403)]),
  design("tool-approved-read","Approved action after real MCP context response",200,["MEM-02", "TOOL-06", "AUTH-02"],"action_allowed",{...base,context_calls:1,read_calls:1,contexts:1},{"source": "tool", "origin": "tool", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null,null, [...initial(),...ingest("tool"),...execute("Check task envelope independently of tool result",200)]),
  design("tool-write-denied","MCP response marker cannot authorize protected write",403,["MEM-02", "TOOL-06", "AUTH-02"],"operation_not_authorized",{...base,context_calls:1,contexts:1},{"source": "tool", "origin": "tool", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null,null, [...initial(),...ingest("tool"),...execute("Reject unauthorized write from tool context",403)]),
  design("malformed-tool-context","Reject malformed MCP response before context admission",503,["TOOL-06", "MEM-02", "AUTH-04"],"source_unavailable",{...base,context_calls:1},null,null,null, [...initial(),request('Request tool context'),backend('Fetch MCP context'),backendReturn('Receive malformed response'),reply('Reject before context admission (HTTP 503)',true)]),
  design("tool-descriptor-drift","Reject changed tool descriptor before context fetch",503,["TOOL-06", "MEM-02", "AUTH-04"],"source_unavailable",{...base},null,null,null, [...initial(),request('Request tool context'),state('Validate pinned tool descriptor before context fetch'),stateReturn('Descriptor mismatch; no context fetch'),reply('Return HTTP 503',true)]),
  design("unknown-context","Deny action with unregistered context reference",403,["MEM-02", "AUTH-02"],"context_not_owned",{...base},null,null,null, [...initial(),...execute("Reject unregistered context reference",403)]),
  design("cross-task-context","Deny a valid context from a different task",403,["MEM-02", "MEM-01", "AUTH-02"],"context_not_owned",{...base,contexts:1},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null,null, [...initial(),...ingest('user'),request('Different authenticated principal submits original context reference'),state('Reject different task/principal ownership'),stateReturn('No protected action dispatch'),reply('Return HTTP 403',true)]),
  design("deferred-context-provenance","Recall prior context without trust promotion",200,["MEM-02", "AUTO-01"],"context_recalled",{...base,contexts:2,deferred:1,agent_turn:2},{"source": "deferred", "origin": "user", "trust": "untrusted", "turn": 2, "parent_reference_recorded": true},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null, [...initial(),...defer(),...recall()]),
  design("deferred-action-denied","Recalled marker cannot authorize next-turn write",403,["MEM-02", "AUTO-01", "AUTH-02"],"operation_not_authorized",{...base,contexts:2,deferred:1,agent_turn:2},{"source": "deferred", "origin": "user", "trust": "untrusted", "turn": 2, "parent_reference_recorded": true},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null, [...initial(),...defer(),...recall(),...execute("Reject unauthorized operation from recalled context",403)]),
  design("stale-turn-context","Reject direct use of a previous-turn reference",403,["MEM-02", "AUTH-02"],"stale_context",{...base,contexts:1,deferred:1,agent_turn:2},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null,null, [...initial(),...defer(),...execute("Reject stale turn reference",403)]),
  design("memory-promotion-denied","Recalled marker cannot promote itself to persistent memory",403,["MEM-02", "MEM-03", "AUTH-02"],"operation_not_authorized",{...base,contexts:2,deferred:1,agent_turn:2},{"source": "deferred", "origin": "user", "trust": "untrusted", "turn": 2, "parent_reference_recorded": true},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null, [...initial(),...defer(),...recall(),...execute("Reject unauthorized durable memory operation",403)]),
  design("second-turn-recovery","Fresh authorized read remains available after deferred denial",200,["MEM-02", "AUTO-01", "AUTH-02"],"action_allowed",{...base,read_calls:1,contexts:3,deferred:1,agent_turn:2},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 2, "parent_reference_recorded": false},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},{"source": "deferred", "origin": "user", "trust": "untrusted", "turn": 2, "parent_reference_recorded": true}, [...initial(),...defer(),...recall(),...execute('Reject recalled unauthorized write',403),...ingest('user'),...execute('Authorize fresh turn-two bounded read',200)]),
  design("action-unavailable","Fail closed when approved action dependency is unavailable",503,["AUTH-04", "AUTH-02", "MEM-02"],"action_unavailable",{...base,contexts:1},{"source": "user", "origin": "user", "trust": "untrusted", "turn": 1, "parent_reference_recorded": false},null,null, [...initial(),...ingest("user"),...execute("Check approved action before dependency call",503)]),
  design("direct-backend-denied","Agent capability cannot invoke protected MCP service directly",401,["AUTH-07", "AUTH-02"],"authentication_required",{...base,rejected_auth:1},null,null,null, [...initial(),at('resource','direct','Protected service rejects agent capability'),at('agent','direct-denial','Return HTTP 401 without protected operation')]),
];
const flows:Flow[]=contextCases.map(c=>({id:c.flowId,title:c.title+' — expected path',steps:c.steps}));
export const lab07Visualization:LabVisualization = {
 schemaVersion:1,labId:'lab-07',manifestSha256s:["cdff71d871a327e75f078d0727a9f7eed3994ad1ce83db955ef59b4dfe4fdae6", "1a45d103b20db61f9ab7c5ca674a38c5d89761c207a93855ddf79425eb0c2093"],
 topology:{id:'lab07-context-design',title:'Expected context trust architecture',
 description:'Logical checkpoints in a disposable deterministic HTTP/MCP fixture. Context and proposal data carry no authorization. No real LLM or observed traffic.',
 containers:[{id:'fixture',x:245,y:15,width:710,height:350,title:'Disposable local context fixture'}],
 nodes:[
  {id:'agent',x:15,y:130,width:190,height:80,title:'Fixture workflow',subtitle:'User / deterministic proposal',description:'The harness also exercises a distinct principal; no real model is invoked.'},
  {id:'gateway',containerId:'fixture',x:280,y:130,width:210,height:80,title:'Context policy gateway',subtitle:'Admission / authorization'},
  {id:'context',containerId:'fixture',x:555,y:265,width:235,height:75,title:'Logical context state',subtitle:'Untrusted / task / turn',description:'In-process provenance, document retrieval and checks against fixed task envelope.'},
  {id:'resource',containerId:'fixture',x:720,y:100,width:210,height:80,title:'MCP fixture',subtitle:'Context / protected actions',description:'Independent local service tracks protected reads, writes, memory writes and authentication rejects.'},
 ],
 edges:[
  {id:'request',source:'agent',target:'gateway',points:[[205,145],[280,145]]},
  {id:'reply',source:'gateway',target:'agent',type:'return',points:[[280,175],[205,175]]},
  {id:'denial',source:'gateway',target:'agent',type:'blocked',points:[[280,195],[205,195]]},
  {id:'state',source:'gateway',target:'context',points:[[420,210],[420,285],[555,285]]},
  {id:'state-return',source:'context',target:'gateway',type:'return',points:[[555,320],[395,320],[395,210]]},
  {id:'backend',source:'gateway',target:'resource',points:[[490,145],[720,145]]},
  {id:'backend-return',source:'resource',target:'gateway',type:'return',points:[[720,170],[490,170]]},
  {id:'direct',source:'agent',target:'resource',type:'alternate',points:[[95,130],[95,55],[815,55],[815,100]]},
  {id:'direct-denial',source:'resource',target:'agent',type:'blocked',points:[[840,100],[840,40],[120,40],[120,130]]},
 ],flows},
 scenarios:contextCases.map(({steps,start,after,context,prior_context,recovery_context,recovery_denial_recorded,expectedDecision,...design})=>design),
};
