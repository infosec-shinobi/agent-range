import { test } from 'node:test';
import assert from 'node:assert/strict';
import { allowedScenario, executionLabs, isExecutionLab } from '../src/features/autopilot/labExecution.ts';

test('pilot selection and event scenario sets are isolated', () => {
  assert.deepEqual(Object.keys(executionLabs), ['lab-01', 'lab-05']);
  assert.equal(executionLabs['lab-01'].scenarios.length, 5);
  assert.equal(executionLabs['lab-05'].scenarios.length, 11);
  assert.equal(allowedScenario('lab-05', 'approved-read'), true);
  assert.equal(allowedScenario('lab-01', 'approved-read'), false);
  assert.equal(allowedScenario('lab-05', 'active-read'), false);
  assert.equal(allowedScenario('lab-06', 'approved-read'), false);
  assert.equal(allowedScenario('lab-05', null), false);
  assert.equal(isExecutionLab('toString'), false);
});
