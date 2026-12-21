import { readScenarioFacts, type Recorded } from './factsApi.ts';
import { approvalCases, approvalSnapshotKeys, type ApprovalDecision, type ApprovalSnapshot } from './lab06.ts';
export type ApprovalMode = 'scripted_reviewer' | 'guided_terminal_reviewer';
export type ApprovalFacts = {
  expected_decision: ApprovalDecision; actual_decision: ApprovalDecision | null;
  response_verified: boolean; effects_verified: boolean; reviewer_verified: boolean;
  preview_reference_recorded: boolean; approval_reference_recorded: boolean; reviewer_reference_recorded: boolean;
  expected_start: ApprovalSnapshot; expected_before: ApprovalSnapshot; expected_after: ApprovalSnapshot;
  start: ApprovalSnapshot; before: ApprovalSnapshot; after: ApprovalSnapshot;
};
type Obj = Record<string, unknown>;
const object = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v);
const snapshot = (v: unknown): v is ApprovalSnapshot => object(v) &&
  Object.keys(v).length === approvalSnapshotKeys.length && ['pending','reviewed','held'].includes(v.status as string) &&
  approvalSnapshotKeys.filter(key=>key!=='status').every(key=>typeof v[key]==='number' && Number.isSafeInteger(v[key]) && (v[key] as number)>=0);
const equal = (a: ApprovalSnapshot,b: ApprovalSnapshot) => approvalSnapshotKeys.every(key=>a[key]===b[key]);
const decisions = new Set<ApprovalDecision>([...approvalCases.map(c=>c.expectedDecision), 'preview_created','approval_granted','approval_not_pending']);
const flags = ['response_verified','effects_verified','reviewer_verified','preview_reference_recorded','approval_reference_recorded','reviewer_reference_recorded'] as const;

export async function getApprovalFacts(reference: Recorded, runFinishedAt: string, mode: ApprovalMode,
                                       signal: AbortSignal): Promise<ApprovalFacts | null> {
  const {identity,assertion} = reference;
  const design = approvalCases.find(c=>c.scenarioId===assertion.scenario);
  if (identity.lab_id!=='lab-06' || !design || !['scripted_reviewer','guided_terminal_reviewer'].includes(mode))
    throw new Error('Unsupported approval facts identity or mode.');
  const value = await readScenarioFacts(reference,runFinishedAt,
    {validation_scope:'native_report_pair',recorded_mode:mode,guided:mode==='guided_terminal_reviewer'},signal);
  if (assertion.actual===null && value.observation===null) return null;
  const f = value.observation;
  if (assertion.actual===null || !object(f) || f.expected_decision!==design.expectedDecision ||
      !(f.actual_decision===null || decisions.has(f.actual_decision as ApprovalDecision)) ||
      flags.some(k=>typeof f[k]!=='boolean') ||
      !snapshot(f.expected_start)||!snapshot(f.expected_before)||!snapshot(f.expected_after)||
      !snapshot(f.start)||!snapshot(f.before)||!snapshot(f.after))
    throw new Error('The approval decision/effect facts could not be verified.');
  if (!equal(f.expected_start,design.start)||!equal(f.expected_before,design.before)||!equal(f.expected_after,design.after)||
      f.effects_verified!==(equal(f.start,f.expected_start)&&equal(f.before,f.expected_before)&&equal(f.after,f.expected_after))||
      (assertion.outcome==='pass'&&(!f.response_verified||!f.effects_verified||f.actual_decision!==f.expected_decision||
        assertion.actual!==assertion.expected||f.reviewer_verified!==design.hasPreview||
        f.preview_reference_recorded!==design.hasPreview||f.approval_reference_recorded!==design.hasApproval||
        f.reviewer_reference_recorded!==design.hasApproval)))
    throw new Error('Inconsistent approval decision/effect facts.');
  return f as ApprovalFacts;
}
