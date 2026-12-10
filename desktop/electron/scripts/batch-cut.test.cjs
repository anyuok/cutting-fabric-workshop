'use strict';

const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const {
  walkPsdFiles,
  assertPathInside,
  OUTPUT_DIR_NAME,
  outputDirNameForSource,
  isOutputDirName,
  identitiesMatch,
  normalizeIdentity,
} = require('../lib/batch-cut');

async function main() {
  assert.ok(identitiesMatch(
    { tenantId: 10, userId: 'u1', tenantName: 'A', account: 'x' },
    { tenantId: '10', userId: 'u1', tenantName: 'B', account: 'y' },
  ));
  assert.ok(!identitiesMatch(
    { tenantId: 10, userId: 'u1' },
    { tenantId: 10, userId: 'u2' },
  ));
  assert.ok(identitiesMatch(
    normalizeIdentity({ tenantName: 'Acme', account: 'Bob' }),
    { tenantName: 'acme', account: 'bob' },
  ));
  assert.ok(!identitiesMatch(
    { tenantName: 'Acme', account: 'bob' },
    { tenantName: 'Acme', account: 'alice' },
  ));

  assert.strictEqual(outputDirNameForSource('未制作'), '未制作工具制作');
  assert.strictEqual(outputDirNameForSource(path.join('E:', '款式', '未制作')), '未制作工具制作');
  assert.ok(isOutputDirName('工具制作'));
  assert.ok(isOutputDirName('未制作工具制作'));
  assert.ok(!isOutputDirName('未制作'));

  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'batch-scan-'));
  const src = path.join(root, '原始PSD');
  const siblingOut = path.join(root, outputDirNameForSource(src));
  fs.mkdirSync(path.join(src, '上衣'), { recursive: true });
  fs.mkdirSync(path.join(src, OUTPUT_DIR_NAME), { recursive: true });
  fs.mkdirSync(siblingOut, { recursive: true });
  fs.writeFileSync(path.join(src, '上衣', 'S.psd'), 'x');
  fs.writeFileSync(path.join(src, '上衣', 'note.txt'), 'x');
  fs.writeFileSync(path.join(src, OUTPUT_DIR_NAME, 'skip.psd'), 'x');
  fs.writeFileSync(path.join(siblingOut, 'out.psd'), 'x');
  fs.writeFileSync(path.join(src, 'Bad.PSD'), 'x');

  const scanned = await walkPsdFiles(src);
  assert.strictEqual(scanned.files.length, 2);
  assert.ok(scanned.files.some((f) => f.relative === '上衣/S.psd' || f.relative === '上衣\\S.psd'.replace(/\\/g, '/')));
  assert.ok(scanned.files.some((f) => /Bad\.PSD$/i.test(f.relative)));
  assert.ok(!scanned.files.some((f) => f.relative.includes(OUTPUT_DIR_NAME)));

  assert.strictEqual(assertPathInside(src, path.join(src, '上衣', 'S.psd')), path.resolve(src, '上衣', 'S.psd'));
  let threw = false;
  try {
    assertPathInside(src, path.join(root, 'other.psd'));
  } catch {
    threw = true;
  }
  assert.ok(threw, 'expected path escape to throw');

  const batchCut = require('../lib/batch-cut');
  const ok = batchCut.safeRelativeInside(src, path.join('上衣', 'S.psd'));
  assert.strictEqual(ok.relative.replace(/\\/g, '/'), '上衣/S.psd');
  // Bounce paths that resolve back inside the source root must collapse to a clean relative
  // so Python never sees "../源目录/file.psd" (which would publish under the source tree).
  const bounced = batchCut.safeRelativeInside(src, path.join('..', path.basename(src), '上衣', 'S.psd'));
  assert.strictEqual(bounced.relative.replace(/\\/g, '/'), '上衣/S.psd');
  let bad = false;
  try {
    batchCut.safeRelativeInside(src, path.join('..', 'outside.psd'));
  } catch {
    bad = true;
  }
  assert.ok(bad, 'expected path outside source root to throw');
  console.log('batch-cut.test.cjs OK');
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
