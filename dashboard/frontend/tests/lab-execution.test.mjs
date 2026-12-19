import { test } from 'node:test';
import assert from 'node:assert/strict';
import { allowedScenario, executionLabs, isExecutionLab, isNativeExecutionLab } from '../src/features/autopilot/labExecution.ts';

test('pilot selection and event scenario sets are isolated', () => {
  assert.deepEqual(Object.keys(executionLabs), ['lab-01', 'lab-05', 'lab-06']);
  assert.equal(executionLabs['lab-01'].scenarios.length, 5);
  assert.equal(executionLabs['lab-05'].scenarios.length, 11);
  assert.equal(executionLabs['lab-06'].scenarios.length, 16);
  assert.equal(allowedScenario('lab-05', 'approved-read'), true);
  assert.equal(allowedScenario('lab-01', 'approved-read'), false);
  assert.equal(allowedScenario('lab-05', 'active-read'), false);
  assert.equal(allowedScenario('lab-06', 'approved-read'), false);
  assert.equal(allowedScenario('lab-06', 'approved-execution'), true);
  assert.equal(allowedScenario('lab-05', 'approved-execution'), false);
  assert.equal(allowedScenario('lab-07', 'approved-execution'), false);
  assert.equal(allowedScenario('lab-05', null), false);
  assert.equal(isExecutionLab('toString'), false);
});


test('Lab 06 presents a scripted reviewer, not a live approval UI', () => {
  const lab = executionLabs['lab-06'];
  assert.equal(lab.runLabel, 'Run Lab 06');
  assert.match(lab.description, /No human approval is collected/);
  assert.match(lab.confirmation, /scripted reviewer/);
  assert.equal(isNativeExecutionLab('lab-06'), true);
  assert.equal(isNativeExecutionLab('lab-01'), false);
  assert.equal(isNativeExecutionLab('lab-07'), false);
});
