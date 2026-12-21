import { lab05Visualization } from './lab05.ts';
import { lab06Visualization } from './lab06.ts';
import { lab07Visualization } from './lab07.ts';
import type { LabVisualization } from './model';

const definitions: readonly LabVisualization[] = [lab05Visualization, lab06Visualization, lab07Visualization];
export function visualizationFor(labId: string | undefined): LabVisualization | undefined {
  return definitions.find(definition => definition.labId === labId);
}
