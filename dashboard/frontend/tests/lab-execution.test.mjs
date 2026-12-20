import { test } from 'node:test';
import assert from 'node:assert/strict';
import { allowedScenario, executionLabs, isExecutionLab, isNativeExecutionLab } from '../src/features/autopilot/labExecution.ts';

test('pilot selection and event scenario sets are isolated', () => {
  assert.deepEqual(Object.keys(executionLabs), ['lab-01', 'lab-05', 'lab-06', 'lab-07', 'lab-08', 'lab-09', 'lab-10']);
  assert.equal(executionLabs['lab-01'].scenarios.length, 5);
  assert.equal(executionLabs['lab-05'].scenarios.length, 11);
  assert.equal(executionLabs['lab-06'].scenarios.length, 16);
  assert.equal(executionLabs['lab-07'].scenarios.length, 22);
  assert.equal(executionLabs['lab-08'].scenarios.length, 8);
  assert.equal(executionLabs['lab-09'].scenarios.length, 23);
  assert.equal(executionLabs['lab-10'].scenarios.length, 42);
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
  assert.equal(isNativeExecutionLab('lab-07'), true);
  assert.equal(isNativeExecutionLab('lab-08'), true);
  assert.equal(isNativeExecutionLab('lab-09'), true);
  assert.equal(isNativeExecutionLab('lab-10'), true);
  assert.equal(isNativeExecutionLab('lab-11'), false);
});


test('Lab 07 distinguishes synthetic context authorization from model evaluation', () => {
  const lab = executionLabs['lab-07'];
  assert.equal(lab.runLabel, 'Run Lab 07');
  assert.match(lab.description, /No real LLM, prompt injection test or model robustness assessment/);
  assert.match(lab.confirmation, /deterministic proposal stub/);
  assert.equal(new Set(lab.scenarios).size, 22);
  assert.equal(allowedScenario('lab-07', 'deferred-context-provenance'), true);
  assert.equal(allowedScenario('lab-06', 'deferred-context-provenance'), false);
  assert.equal(allowedScenario('lab-07', 'approved-execution'), false);
  assert.equal(allowedScenario('lab-08', 'deferred-context-provenance'), false);
});


test('Lab 08 uses native OTLP and distinguishes expected trace gaps', () => {
  const lab=executionLabs['lab-08'];
  assert.equal(lab.runLabel, 'Run Lab 08');
  assert.match(lab.description, /Two intentionally incomplete traces/);
  assert.match(lab.confirmation, /no Collector mirror/);
  assert.equal(allowedScenario('lab-08', 'missing-tool-span'), true);
  assert.equal(allowedScenario('lab-07', 'missing-tool-span'), false);
  assert.equal(allowedScenario('lab-08', 'approved-execution'), false);
});

test('Lab 09 has one shared fixture, scoped live checks and scripted recovery', () => {
  const lab=executionLabs['lab-09'];
  assert.equal(lab.runLabel, 'Run Lab 09');
  assert.match(lab.description, /one disposable local HTTP fixture/);
  assert.match(lab.description, /not a process kill switch/);
  assert.match(lab.confirmation, /synthetic credentials and scripted recovery/);
  for(const id of ['suspend','suspended-a','suspended-b','still-valid','issuance-blocked',
    'revoked-a','revoked-b','old-after-recovery','authority-outage','expired-credential']){
    assert.equal(allowedScenario('lab-09', id),true);
    assert.equal(allowedScenario('lab-08', id),false);
  }
  assert.equal(allowedScenario('lab-09','missing-tool-span'),false);
});

test('Lab 10 scopes retirement, disposition, exact successor review and explicit trigger assertions', () => {
  const lab=executionLabs['lab-10'];
  assert.equal(lab.runLabel, 'Run Lab 10');
  assert.match(lab.description, /one disposable local HTTP fixture/);
  assert.match(lab.description, /No Docker, LLM, real IAM, external scheduler or periodic entitlement review/);
  assert.match(lab.confirmation, /synthetic generations and scripted successor review/);
  for(const id of ['retire','retired-inventory','partial-reconciliation','orphan-trigger',
    'archive-record','cancel-job','review-residual-grant','activate-unreviewed','changed-proposal',
    'activate-successor','activation-replay','successor-old-record','old-job-after-successor','final-inventory']){
    assert.equal(allowedScenario('lab-10', id),true);
    assert.equal(allowedScenario('lab-09', id),false);
  }
  assert.equal(allowedScenario('lab-10','recover'),false);
});
