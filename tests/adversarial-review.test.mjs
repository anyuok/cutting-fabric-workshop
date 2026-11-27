import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import test from 'node:test';

const script = join(process.cwd(), 'scripts', 'adversarial-review.mjs');

function run(critic, proposer) {
  const folder = mkdtempSync(join(tmpdir(), 'tailoring-review-'));
  const file = join(folder, 'critic.json');
  writeFileSync(file, JSON.stringify(critic), 'utf8');
  const args = [script, '--critic', file];
  if (proposer) {
    const proposerFile = join(folder, 'proposer.json');
    writeFileSync(proposerFile, JSON.stringify(proposer), 'utf8');
    args.push('--proposer', proposerFile);
  }
  const result = spawnSync(process.execPath, args, { encoding: 'utf8' });
  rmSync(folder, { recursive: true, force: true });
  return result.status;
}

const finding = (overrides = {}) => ({
  id: 'F-01', ruleId: 'rule', severity: 'P1', file: 'a.js', line: 1,
  claim: 'claim', evidence: 'evidence', status: 'open', ...overrides,
});

test('rejects a non-critic document', () => {
  assert.equal(run({ reviewId: 'x', role: 'proposer', identity: 'critic-1', findings: [] }), 2);
});

test('rejects a critic document without findings', () => {
  assert.equal(run({ reviewId: 'x', role: 'critic', identity: 'critic-1' }), 2);
});

test('blocks an unverified fixed P1 finding', () => {
  assert.equal(run({ reviewId: 'x', role: 'critic', identity: 'critic-1', findings: [finding({ status: 'fixed' })] }), 1);
});

test('blocks accepted risk without human approval and mitigation', () => {
  assert.equal(run({ reviewId: 'x', role: 'critic', identity: 'critic-1', findings: [finding({ status: 'accepted_risk' })] }), 2);
});

test('permits accepted risk with complete human approval', () => {
  assert.equal(run({
    reviewId: 'x', role: 'critic', identity: 'critic-1',
    findings: [finding({
      status: 'accepted_risk', approvedBy: 'product-owner', approvalEvidence: 'ADR-1#approval',
      mitigation: 'manual review', rollbackPlan: 'revert model',
    })],
  }), 0);
});

test('rejects a proposer that claims the critic identity', () => {
  assert.equal(run(
    { reviewId: 'x', role: 'critic', identity: 'reviewer-1', findings: [] },
    { reviewId: 'x', role: 'proposer', identity: 'reviewer-1', findings: [] },
  ), 2);
});
