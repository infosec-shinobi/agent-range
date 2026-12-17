export type Point=[number,number];
export type RelationshipType = 'mapping' | 'catalog';
export type ConfigurationEdgeType = 'dependency' | 'attachment' | 'binding';
export type EdgeType='forward'|'return'|'blocked'|'alternate'|ConfigurationEdgeType|RelationshipType;
type Rect={id:string;x:number;y:number;width:number;height:number;title:string;subtitle?:string};
export type Node=Rect & {description?:string;group?:string;containerId?:string;metadata?:Record<string,string>;tone?:'positive'|'negative'|'warning'|'muted'};
export type Container=Rect & {parentId?:string};
export type Edge={id:string;source:string;target:string;points:Point[];type?:EdgeType};
export type Step={nodeId:string;edgeIds:string[];title:string;description?:string};
export type Flow={id:string;title:string;description?:string;steps:Step[]};
export type TopologyDefinition={id:string;title:string;description?:string;nodes:Node[];containers:Container[];edges:Edge[];flows:Flow[]};
export function validate(t:TopologyDefinition):string[]{
 const errors:string[]=[];
 for(const items of [t.nodes,t.containers,t.edges,t.flows]){const seen=new Set<string>();for(const item of items){if(!item.id||seen.has(item.id))errors.push('Duplicate or empty ID: '+item.id);seen.add(item.id)}}
 const nodes=new Set(t.nodes.map(n=>n.id)), containers=new Map(t.containers.map(c=>[c.id,c])),edges=new Map(t.edges.map(e=>[e.id,e]));
 for(const n of [...t.nodes,...t.containers])if(![n.x,n.y,n.width,n.height,n.x+n.width,n.y+n.height].every(Number.isFinite)||n.width<=0||n.height<=0)errors.push('Invalid rectangle: '+n.id);
 for(const n of t.nodes)if(n.containerId&&!containers.has(n.containerId))errors.push('Unknown container: '+n.id);
 for(const c of t.containers){const seen=new Set([c.id]);let p=c.parentId;while(p){if(seen.has(p)||!containers.has(p)){errors.push('Invalid parent chain: '+c.id);break}seen.add(p);p=containers.get(p)?.parentId}}
 for(const e of t.edges)if(!nodes.has(e.source)||!nodes.has(e.target)||e.points.length<2||e.points.some(p=>p.length!==2||!p.every(Number.isFinite)))errors.push('Invalid edge: '+e.id);
 for(const f of t.flows){if(!f.steps.length)errors.push('Empty flow: '+f.id);f.steps.forEach((s,i)=>{let current=f.steps[i-1]?.nodeId;if(!nodes.has(s.nodeId)||(!i&&s.edgeIds.length)||(i>0&&!s.edgeIds.length))errors.push('Invalid step: '+f.id+'/'+i);for(const id of s.edgeIds){const e=edges.get(id);if(!e||e.source!==current){errors.push('Discontinuous edge: '+f.id+'/'+id);break}current=e.target}if(i&&current!==s.nodeId)errors.push('Wrong destination: '+f.id+'/'+i)})}
 return errors;
}
export function path(e:Edge){return e.points.map((p,i)=>(i?'L':'M')+p.join(' ')).join(' ')}
export function bounds(t:TopologyDefinition){const p:Point[]=[[0,0]];for(const n of [...t.nodes,...t.containers])p.push([n.x,n.y],[n.x+n.width,n.y+n.height]);for(const e of t.edges)p.push(...e.points);const x=Math.min(...p.map(v=>v[0]))-30,y=Math.min(...p.map(v=>v[1]))-30;return [x,y,Math.max(...p.map(v=>v[0]))-x+30,Math.max(...p.map(v=>v[1]))-y+30].join(' ')}
export function orderedContainers(t:TopologyDefinition){const result:Container[]=[];const seen=new Set<string>();function visit(c:Container){if(seen.has(c.id))return;const p=t.containers.find(n=>n.id===c.parentId);if(p)visit(p);seen.add(c.id);result.push(c)}t.containers.forEach(visit);return result}
export function membership(t:TopologyDefinition,f:Flow){const edges=new Set(f.steps.flatMap(s=>s.edgeIds)),nodes=new Set(f.steps.map(s=>s.nodeId));for(const e of t.edges)if(edges.has(e.id)){nodes.add(e.source);nodes.add(e.target)}return {edges,nodes}}
export function move(index:number,delta:number,length:number){return Math.max(0,Math.min(length-1,index+delta))}

export const topologyStatuses = {
  observed: 'Observed',
  denied: 'Denied',
  unavailable: 'Unavailable',
  'not-reached': 'Not reached',
  simulated: 'Simulated',
  unknown: 'Unknown',
} as const;

export type TopologyStatus = keyof typeof topologyStatuses;

export type TopologyOverlay = {
  summary: string;
  nodes: Partial<Record<string, { status: TopologyStatus; label: string }>>;
  edges: Partial<Record<string, TopologyStatus>>;
};

export type TopologyHighlight = {
  nodeIds: readonly string[];
  edgeIds: readonly string[];
};

export function isRelationship(type: EdgeType | undefined): type is RelationshipType {
  return type === 'mapping' || type === 'catalog';
}

export function isDirected(type: EdgeType | undefined): boolean {
  return !isRelationship(type) && type !== 'attachment' && type !== 'binding';
}

export function relationshipPath(edges: Edge[], nodeId: string): Edge[] {
  const selected = new Set<Edge>();
  for (const [from, to] of [['source', 'target'], ['target', 'source']] as const) {
    const pending = [nodeId];
    const visited = new Set(pending);
    for (const id of pending) {
      for (const edge of edges) {
        if (!isRelationship(edge.type) || edge[from] !== id) continue;
        selected.add(edge);
        if (!visited.has(edge[to])) {
          visited.add(edge[to]);
          pending.push(edge[to]);
        }
      }
    }
  }
  return [...selected];
}
