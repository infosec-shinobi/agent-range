import type { Step, TopologyDefinition } from './model';

const credentialSteps: Step[] = [
  { nodeId: 'agent', edgeIds: [], title: 'Start with agent client' },
  { nodeId: 'idp', edgeIds: ['token'], title: 'Authenticate client', description: 'Request a client credentials token.' },
  { nodeId: 'agent', edgeIds: ['token-return'], title: 'Receive token', description: 'Keycloak returns the token to the agent client.' },
];

const lifecycleSteps: Step[] = [
  { nodeId: 'registry', edgeIds: ['registry-check'], title: 'Check lifecycle', description: 'The gateway looks up the agent in the registry.' },
  { nodeId: 'gateway', edgeIds: ['registry-return'], title: 'Receive active state', description: 'The registry returns the agent’s active state to the gateway.' },
];
export const lab01:TopologyDefinition={
 id:'lab01',title:'Lab 01 — Logical architecture',description:'Illustrative Lab 01 flows. The registry and OPA are control-plane dependencies. The protected operation runs inside the gateway.',
 containers:[{id:'lab',x:230,y:10,width:560,height:440,title:'Lab services'},{id:'control',parentId:'lab',x:470,y:60,width:300,height:360,title:'Control plane'}],
 nodes:[
 {id:'agent',x:20,y:150,width:170,height:65,title:'Agent client',subtitle:'Synthetic workload',description:'Requests a client credential token and invokes the gateway.'},
 {id:'gateway',containerId:'lab',x:250,y:150,width:190,height:65,title:'Tool gateway',subtitle:'Policy enforcement',description:'Validates token, checks lifecycle and policy, then performs the synthetic operation.'},
 {id:'idp',containerId:'control',x:500,y:100,width:230,height:65,title:'Keycloak',subtitle:'Identity provider',description:'Issues access tokens; gateway validates JWT identity.'},
 {id:'registry',containerId:'control',x:500,y:220,width:230,height:65,title:'Agent registry',subtitle:'Lifecycle state',description:'Returns registration and active state.'},
 {id:'opa',containerId:'control',x:500,y:335,width:230,height:65,title:'OPA',subtitle:'Policy decision',description:'Evaluates identity, lifecycle and action.'},
 {id:'record',containerId:'lab',x:250,y:335,width:190,height:65,title:'Record operation',subtitle:'Inside gateway',description:'Synthetic protected operation, not a separate deployed service.'}
 ],
 edges:[
 {id:'token',source:'agent',target:'idp',points:[[105,150],[105,45],[615,45],[615,100]]},
 {id:'token-return',source:'idp',target:'agent',type:'return',points:[[500,120],[210,120],[210,165],[190,165]]},
 {id:'request',source:'agent',target:'gateway',points:[[190,190],[250,190]]},
 {id:'registry-check',source:'gateway',target:'registry',points:[[440,180],[455,180],[455,240],[500,240]]},
 {id:'registry-return',source:'registry',target:'gateway',type:'return',points:[[500,265],[465,265],[465,205],[440,205]]},
 {id:'policy',source:'gateway',target:'opa',points:[[400,215],[400,300],[615,300],[615,335]]},
 {id:'policy-return',source:'opa',target:'gateway',type:'return',points:[[500,365],[450,365],[450,225],[425,225],[425,215]]},
 {id:'policy-blocked',source:'opa',target:'gateway',type:'blocked',points:[[500,385],[443,385],[443,237],[414,237],[414,215]]},
 {id:'allow',source:'gateway',target:'record',points:[[300,215],[300,335]]}
 ],
 flows: [
  {
   id: 'allowed',
   title: 'Allowed read',
   description: 'An active agent authenticates, passes the policy check, and reads a synthetic record. Expected HTTP 200.',
   steps: [
    ...credentialSteps,
    { nodeId: 'gateway', edgeIds: ['request'], title: 'Request read', description: 'The gateway validates the token and identifies the agent.' },
    ...lifecycleSteps,
    { nodeId: 'opa', edgeIds: ['policy'], title: 'Evaluate read policy', description: 'OPA evaluates the read using the verified identity and active lifecycle state.' },
    { nodeId: 'gateway', edgeIds: ['policy-return'], title: 'Enforce allow decision', description: 'OPA returns the allow decision to the gateway.' },
    { nodeId: 'record', edgeIds: ['allow'], title: 'Perform synthetic read', description: 'The gateway executes the protected operation. Expected HTTP 200.' },
   ],
  },
  {
   id: 'credential-return',
   title: 'Credential return',
   description: 'The token request goes to Keycloak. The credential returns along the directed path to the originating client.',
   steps: credentialSteps,
  },
  {
   id: 'blocked-delete',
   title: 'Blocked delete',
   description: 'An active agent requests deletion of a synthetic record. The gateway enforces the deny decision before the protected operation. Expected HTTP 403.',
   steps: [
    ...credentialSteps,
    { nodeId: 'gateway', edgeIds: ['request'], title: 'Request delete', description: 'The gateway validates the token and identifies the agent.' },
    ...lifecycleSteps,
    { nodeId: 'opa', edgeIds: ['policy'], title: 'Evaluate delete policy', description: 'OPA evaluates the delete using the verified identity and active lifecycle state.' },
    { nodeId: 'gateway', edgeIds: ['policy-blocked'], title: 'Enforce deny decision', description: 'The tool gateway denies the request before the protected operation. Expected HTTP 403.' },
   ],
  },
 ]
};
