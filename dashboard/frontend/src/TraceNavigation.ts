import { createContext } from 'react';
// Used by scoped walkthroughs without coupling them to the page router.
export const TraceNavigation=createContext<((runId:string,scenarioId?:string)=>void)|null>(null);
