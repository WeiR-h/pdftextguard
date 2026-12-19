// Standalone end-to-end review. Only the invoice experiment needs PDFKit.
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { mkdtempSync, readFileSync, realpathSync, rmSync } = require('node:fs');
const { join, dirname } = require('node:path');
const { tmpdir } = require('node:os');
const { execFileSync } = require('node:child_process');
const { check } = require('./gate.cjs');

const proof = require('./acceptance-results.json');
const root = join(__dirname, '..');
const hash = path => createHash('sha256').update(readFileSync(path)).digest('hex');
assert.equal(hash(join(root, 'dist', 'pdftextguard-v' + proof.toolVersion + '.cjs')), proof.artifactSha256);
assert.equal(hash(join(__dirname, 'assets/license-lock.json')), proof.licenseAudit.lockSha256);
for (const [path, digest] of Object.entries(proof.batchSourceSha256)) {
  assert.equal(hash(join(root, path)), digest, path);
}
console.log('PDFTextGuard v' + proof.toolVersion + ' · 已核对 CLI、验证脚本和许可清单摘要');
console.log('\n1. PDFKit 版本回归及对照');
require('./demo.cjs');
console.log('\n2. 报价单的 ToUnicode 变化');
require('./quote_demo.cjs');
console.log('\n3. 发票的 ActualText 变化');
const temp = realpathSync(tmpdir());
const work = mkdtempSync(join(temp, 'pdftextguard-review-'));
assert.equal(dirname(work), temp);
try {
  const folder = join(work, 'invoices');
  execFileSync(process.execPath, [join(__dirname, 'invoices.cjs'), folder, ...process.argv.slice(2)], {timeout: 60000});
  const invoice = name => join(folder, name + '.pdf');
  const rows = proof.invoiceEvidence.exports;
  assert.deepEqual(Object.keys(rows).sort(), ['baseline', 'changed', 'same', 'unmarked']);
  for (const [name, row] of Object.entries(rows)) {
    assert.equal(hash(invoice(name)), row.pdfSha256, 'Reproduction differs: ' + name);
  }
  for (const [name, expected] of [['same', 0], ['changed', 1], ['unmarked', 2]]) {
    const result = check(invoice('baseline'), invoice(name));
    assert.equal(result.exit_code, expected);
    console.log(expected + ' ' + result.outcome + ' · ' + name);
    if (expected === 1) {
      const [issue] = result.diagnostics;
      assert.equal(issue.code, 'actual_text_changed');
      assert.deepEqual(issue, proof.invoiceEvidence.guard.diagnostic);
      const before = issue.baseline.actual_text;
      const after = issue.candidate.actual_text;
      assert.deepEqual(issue.baseline.unicode, issue.candidate.unicode);
      console.log('  第 ' + issue.page + ' 页，内容流对象 ' + issue.candidate.content_object.number +
        '，字节 [' + after.decoded_offset + ', ' + after.decoded_end + ')');
      console.log('  字体映射仍为 ' + issue.candidate.unicode + '，替代文字 ' +
        before.unicode + ' → ' + after.unicode);
    }
  }
  console.log('发行时独立提取记录 · PDFium ' + rows.changed.pdfium + '，pypdf ' + rows.changed.pypdf);
  console.log('可用 python verification/invoice_demo.py 在本地重新提取核对。');
} finally {
  rmSync(work, { recursive: true, force: true });
}
