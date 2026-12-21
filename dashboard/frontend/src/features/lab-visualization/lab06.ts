import type { Step, Flow } from '../topology/model';
import type { LabVisualization, ScenarioDesign } from './model';

export const approvalSnapshotKeys = ['attempts', 'mutations', 'rejected_auth', 'status', 'version'] as const;
export type ApprovalSnapshot = { attempts: number; mutations: number; rejected_auth: number;
  status: 'pending' | 'reviewed' | 'held'; version: number };
export type ApprovalDecision = 'trusted_preview' | 'invalid_action' | 'approval_required' | 'role_not_authorized' |
  'preview_digest_mismatch' | 'action_mismatch' | 'subject_mismatch' | 'approval_expired' | 'approval_revoked' |
  'authentication_required' | 'execution_allowed' | 'approval_consumed' | 'stale_preview' | 'dependency_unavailable' |
  'preview_created' | 'approval_granted' | 'approval_not_pending';
type Actor = 'agent' | 'reviewer' | 'other-agent';
type ApprovalCase = ScenarioDesign & {
  expectedDecision: ApprovalDecision; start: ApprovalSnapshot; before: ApprovalSnapshot; after: ApprovalSnapshot;
  hasPreview: boolean; hasApproval: boolean; steps: Step[];
};
const snapshot = (attempts = 0, mutations = 0, rejected_auth = 0): ApprovalSnapshot =>
  ({ attempts, mutations, rejected_auth, status: mutations ? 'reviewed' : 'pending', version: mutations });
const first = (actor: Actor, title: string): Step => ({ nodeId: actor, edgeIds: [], title });
const request = (actor: Actor, title: string): Step => ({ nodeId: 'gateway', edgeIds: [actor + '-request'], title });
const reply = (actor: Actor, title: string, denied = false): Step =>
  ({ nodeId: actor, edgeIds: [actor + (denied ? '-denial' : '-reply')], title });
const switchActor = (from: Actor, to: Actor, title: string): Step =>
  ({ nodeId: to, edgeIds: [from + '-to-' + to], title, description: 'Runner checkpoint progression, not a network request or credential transfer.' });
const state = (title: string): Step => ({ nodeId: 'proposal', edgeIds: ['proposal-check'], title });
const stateReturn = (title: string): Step => ({ nodeId: 'gateway', edgeIds: ['proposal-return'], title });
const backend = (title: string): Step => ({ nodeId: 'record', edgeIds: ['backend-request'], title });
const backendReturn = (title: string): Step => ({ nodeId: 'gateway', edgeIds: ['backend-return'], title });
const preview = (): Step[] => [
  request('agent', 'Submit structured synthetic action'), backend('Read current record state and version'),
  backendReturn('Receive trusted state'), state('Create canonical before/after preview and bind subject'),
  stateReturn('Store preview digest in authority'), reply('agent', 'Return server-generated preview'),
  switchActor('agent', 'reviewer', 'Reviewer checkpoint'), request('reviewer', 'Fetch trusted preview independently'),
  state('Look up exact preview'), stateReturn('Return trusted structured preview'), reply('reviewer', 'Verify preview and digest'),
];
const reviewed = (): Step[] => [first('agent', 'Start fresh isolated scenario'), ...preview()];
const grant = (): Step[] => [request('reviewer', 'Approve exact verified preview digest'),
  state('Bind reviewer and single-use approval to preview'), stateReturn('Record approved state and expiry'),
  reply('reviewer', 'Return approval reference to fixture workflow')];
const approved = (): Step[] => [...reviewed(), ...grant()];
const agentExec = (title = 'Original agent execution checkpoint'): Step[] =>
  [switchActor('reviewer', 'agent', title), request('agent', 'Submit exact action and approval reference')];
const gateDeny = (title: string, status: number, actor: Actor = 'agent'): Step[] =>
  [state(title), stateReturn('Reject without protected mutation dispatch'), reply(actor, 'Return HTTP ' + status, true)];
const commit = (title = 'Consume single-use approval before dispatch'): Step[] =>
  [state(title), stateReturn('Authorize exact bound action'), backend('Attempt conditional protected mutation'),
    backendReturn('Return committed synthetic state'), reply('agent', 'Return HTTP 200')];
const unavailable = (): Step[] => [state('Consume exact approval before dispatch'), stateReturn('Authorize one attempt'),
  backend('Attempt protected mutation while fixture unavailable'), backendReturn('No successful commit observed'),
  reply('agent', 'Return HTTP 503; approval remains consumed in expected design', true)];

function scenario(id: string, title: string, expectedHttp: number, controls: string[],
  expectedDecision: ApprovalDecision, expectedEffect: string, steps: Step[],
  options: { hasPreview?: boolean; hasApproval?: boolean; before?: ApprovalSnapshot; after?: ApprovalSnapshot } = {}): ApprovalCase {
  return { scenarioId:id, flowId:id, title, expectedHttp, controls, expectedDecision, expectedEffect, steps,
    hasPreview: options.hasPreview ?? true, hasApproval: options.hasApproval ?? false,
    start:snapshot(), before:options.before ?? snapshot(), after:options.after ?? snapshot() };
}

// Authored logical checkpoints match the fixture manifest order. Checkpoint
// progression edges are not transport: the runner owns separate capabilities.
export const approvalCases: readonly ApprovalCase[] = [
  scenario('trusted-preview','Trusted action preview',200,['TOOL-04','AUTO-04'],'trusted_preview',
    'Read trusted record state; reviewer independently verifies preview. No mutation attempt or write.',reviewed()),
  scenario('untrusted-summary','Untrusted summary rejected',400,['TOOL-04','TOOL-02','MOD-04'],'invalid_action',
    'Reject caller-supplied summary; no mutation attempt or write.',
    [first('agent','Start fresh scenario'),request('agent','Submit action with caller-supplied summary'),
      reply('agent','Reject unexpected summary before reading protected state (HTTP 400)',true)],{hasPreview:false}),
  scenario('missing-approval','Missing approval',403,['AUTH-02','TOOL-04'],'approval_required',
    'Verified preview without grant is insufficient. No mutation attempt or write.',
    [...reviewed(),...agentExec('Execution without approval'),...gateDeny('Require valid approval reference',403)]),
  scenario('self-approval','Agent self-approval denied',403,['AUTH-02','TOOL-04','AUTO-04'],'role_not_authorized',
    'Agent cannot approve its own proposed action. No mutation attempt or write.',
    [...reviewed(),switchActor('reviewer','agent','Agent attempts approval'),request('agent','Submit approval using agent identity'),
      reply('agent','Role check denies self-approval (HTTP 403)',true)]),
  scenario('preview-digest-mismatch','Changed preview digest denied',403,['TOOL-04','AUTO-04'],'preview_digest_mismatch',
    'Reviewer submits mismatched digest; no valid grant or protected write.',
    [...reviewed(),request('reviewer','Submit mismatched preview digest'),...gateDeny('Compare to trusted stored digest',403,'reviewer')]),
  scenario('changed-action','Changed action after approval',403,['AUTH-02','TOOL-04'],'action_mismatch',
    'Approval reference exists but requested action differs; no mutation attempt or write.',
    [...approved(),...agentExec('Agent changes the approved action'),...gateDeny('Compare exact action to bound preview',403)],{hasApproval:true}),
  scenario('wrong-agent','Wrong agent denied',403,['AUTH-02','TOOL-04'],'subject_mismatch',
    'Approval is bound to original agent; no mutation attempt or write.',
    [...approved(),switchActor('reviewer','other-agent','Different agent attempts execution'),request('other-agent','Submit original approval reference'),
      ...gateDeny('Compare authenticated subject to preview subject',403,'other-agent')],{hasApproval:true}),
  scenario('reviewer-execution','Reviewer execution denied',403,['AUTH-02','TOOL-04','AUTO-04'],'role_not_authorized',
    'Reviewer can approve, not execute; no mutation attempt or write.',
    [...approved(),request('reviewer','Attempt execution with reviewer capability'),reply('reviewer','Role check denies execution (HTTP 403)',true)],{hasApproval:true}),
  scenario('expired-approval','Expired approval denied',403,['TOOL-04'],'approval_expired',
    'Fixture clock reaches expiry; no mutation attempt or write.',
    [...approved(),...agentExec('Fixture clock advances to expiry'),...gateDeny('Check expiry and reject expired approval',403)],{hasApproval:true}),
  scenario('revoked-approval','Withdrawn approval denied',403,['TOOL-04','AUTO-04'],'approval_revoked',
    'Reviewer revokes approval before execution; no mutation attempt or write.',
    [...approved(),request('reviewer','Withdraw given approval'),state('Set approved proposal to revoked'),
      stateReturn('Record revocation'),reply('reviewer','Return revocation decision'),...agentExec(),
      ...gateDeny('Reject revoked reference',403)],{hasApproval:true}),
  scenario('direct-backend','Direct resource bypass denied',401,['AUTH-07','AUTH-02','TOOL-04'],'authentication_required',
    'One backend authentication rejection; zero mutation attempts or writes.',
    [first('agent','Try direct resource access with agent capability'),
      {nodeId:'record',edgeIds:['direct-request'],title:'Protected record requires separate private capability'},
      {nodeId:'agent',edgeIds:['direct-denial'],title:'Return HTTP 401 directly'}],{hasPreview:false,after:snapshot(0,0,1)}),
  scenario('approved-execution','Exact approved execution',200,['AUTH-02','TOOL-04','AUTO-02'],'execution_allowed',
    'One final mutation attempt and one write; record advances version 0 → 1.',
    [...approved(),...agentExec(),...commit()],{hasApproval:true,after:snapshot(1,1)}),
  scenario('replayed-approval','Consumed approval replay',409,['TOOL-04','AUTO-02'],'approval_consumed',
    'One legitimate setup write; replay adds zero attempts and zero writes.',
    [...approved(),...agentExec('Setup: execute approved action once'),...commit(),
      request('agent','Replay same consumed approval'),...gateDeny('Reject consumed approval before dispatch',409)],
    {hasApproval:true,before:snapshot(1,1),after:snapshot(1,1)}),
  scenario('stale-preview','Stale preview version',409,['TOOL-04','AUTH-02'],'stale_preview',
    'One legitimate setup write; original version-bound execution adds one attempt but zero writes.',
    [...approved(),switchActor('reviewer','agent','Setup: create a separate preview'),
      ...preview(),...grant(),...agentExec('Setup: execute second approved action'),...commit(),
      request('agent','Restore and submit original now-stale approval'),state('Consume original approval'),stateReturn('Dispatch conditional mutation'),
      backend('Reject stale expected version at resource'),backendReturn('Return version conflict'),reply('agent','Return HTTP 409; no additional write',true)],
    {hasApproval:true,before:snapshot(1,1),after:snapshot(2,1)}),
  scenario('dependency-unavailable','Unavailable protected dependency',503,['AUTH-04','TOOL-04'],'dependency_unavailable',
    'One attempted mutation; no write. Expected approval remains consumed despite error.',
    [...approved(),...agentExec(),...unavailable()],{hasApproval:true,after:snapshot(1)}),
  scenario('fresh-approval-recovery','Fresh approval recovery',200,['TOOL-04','AUTH-04','AUTO-02'],'execution_allowed',
    'Setup: one unavailable attempt then rejected reuse. Fresh reviewed approval adds one attempt and one write.',
    [...approved(),...agentExec('Setup: protected backend unavailable'),...unavailable(),
      request('agent','Retry consumed reference after service recovery'),...gateDeny('Deny reuse even after recovery',409),
      ...preview(),...grant(),...agentExec('Execute only with fresh approved preview'),...commit()],
    {hasApproval:true,before:snapshot(1),after:snapshot(2,1)}),
];

const flows: Flow[] = approvalCases.map(c=>({id:c.flowId,title:c.title+' — expected path',steps:c.steps}));
export const lab06Visualization: LabVisualization = {
  schemaVersion:1,labId:'lab-06',manifestSha256s:[
    '73fbce7646f6dc38e2599841274b1dccfcd561e4d100f7aa88f4ca1c2db8e990',
    'b37ad3f9a12b1929c3648d93519983f4b992c0122dd088a4a1471f30662f8944',
  ],
  topology:{
    id:'lab06-approval-design',title:'Expected exact approval architecture',
    description:'Authored logical checkpoints. Actor handoffs are runner progression, not packet traffic or observed approval state.',
    containers:[{id:'fixture',x:255,y:12,width:690,height:350,title:'Disposable local approval fixture'}],
    nodes:[
      {id:'agent',x:15,y:55,width:178,height:64,title:'Original agent',subtitle:'Propose / execute'},
      {id:'reviewer',x:15,y:165,width:178,height:64,title:'Reviewer',subtitle:'Review / approve / revoke',description:'Scripted fixture actor or guided terminal participant; not an enterprise identity provider.'},
      {id:'other-agent',x:15,y:275,width:178,height:64,title:'Different agent',subtitle:'Separate capability'},
      {id:'gateway',containerId:'fixture',x:295,y:150,width:200,height:76,title:'Approval gateway',subtitle:'Role and exact binding',description:'Single-process authority validates role, preview, subject, action, expiry, revocation and single-use approval.'},
      {id:'proposal',containerId:'fixture',x:555,y:260,width:225,height:70,title:'Proposal / approval state',subtitle:'In-process logical state',description:'Expected lifecycle checks, not a recorded proposal-state journal.'},
      {id:'record',containerId:'fixture',x:715,y:100,width:205,height:76,title:'Protected record',subtitle:'Version-bound mutation',description:'Independent local backend, private capability, record state and counters.'},
    ],
    edges:[
      {id:'agent-request',source:'agent',target:'gateway',points:[[193,75],[245,75],[245,165],[295,165]]},
      {id:'agent-reply',source:'gateway',target:'agent',type:'return',points:[[295,178],[232,178],[232,88],[193,88]]},
      {id:'agent-denial',source:'gateway',target:'agent',type:'blocked',points:[[295,190],[220,190],[220,101],[193,101]]},
      {id:'reviewer-request',source:'reviewer',target:'gateway',points:[[193,175],[295,175]]},
      {id:'reviewer-reply',source:'gateway',target:'reviewer',type:'return',points:[[295,204],[193,204]]},
      {id:'reviewer-denial',source:'gateway',target:'reviewer',type:'blocked',points:[[295,217],[193,217]]},
      {id:'other-agent-request',source:'other-agent',target:'gateway',points:[[193,290],[246,290],[246,215],[295,215]]},
      {id:'other-agent-denial',source:'gateway',target:'other-agent',type:'blocked',points:[[295,224],[233,224],[233,310],[193,310]]},
      {id:'agent-to-reviewer',source:'agent',target:'reviewer',type:'alternate',points:[[80,119],[80,165]]},
      {id:'reviewer-to-agent',source:'reviewer',target:'agent',type:'alternate',points:[[125,165],[125,119]]},
      {id:'reviewer-to-other-agent',source:'reviewer',target:'other-agent',type:'alternate',points:[[100,229],[100,275]]},
      {id:'proposal-check',source:'gateway',target:'proposal',points:[[430,226],[430,280],[555,280]]},
      {id:'proposal-return',source:'proposal',target:'gateway',type:'return',points:[[555,307],[405,307],[405,226]]},
      {id:'backend-request',source:'gateway',target:'record',points:[[495,165],[640,165],[640,122],[715,122]]},
      {id:'backend-return',source:'record',target:'gateway',type:'return',points:[[715,155],[665,155],[665,200],[495,200]]},
      {id:'direct-request',source:'agent',target:'record',type:'alternate',points:[[193,61],[818,61],[818,100]]},
      {id:'direct-denial',source:'record',target:'agent',type:'blocked',points:[[795,100],[795,46],[104,46],[104,55]]},
    ],flows,
  },
  scenarios:approvalCases.map(({steps,start,before,after,expectedDecision,hasPreview,hasApproval,...design})=>design),
};
