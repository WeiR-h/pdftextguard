const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { readFileSync, writeFileSync } = require('node:fs');
const { join, resolve } = require('node:path');
const { spawnSync } = require('node:child_process');

const version = readFileSync(join(__dirname, '../moon.mod'), 'utf8')
  .match(/^version = "([^"]+)"/m)[1];
const binary = process.argv[2]
  ? resolve(process.argv[2])
  : join(__dirname, '../dist', 'pdftextguard-v' + version + '.cjs');
const input = name => join(__dirname, 'fixtures', name + '.pdf');
const fixed = input('pdfkit-0.18.0-300');

function run(...args) {
  const p = spawnSync(process.execPath, [binary, ...args], {
    encoding: 'utf8', timeout: 15_000, maxBuffer: 2 * 1024 * 1024,
  });
  if (p.error) throw p.error;
  assert.equal(p.signal, null, p.stderr);
  assert.equal(p.stderr, '');
  return p;
}

const versionResult = run('--version');
assert.equal(versionResult.status, 0);
assert.equal(versionResult.stdout.trim(), 'PDFTextGuard v' + version);

const cases = [];
function check(name, baseline, candidate, exit, extra = () => {}, flags = []) {
  const stdout = run('check', baseline, candidate, '--json', ...flags);
  const report = JSON.parse(stdout.stdout);
  assert.equal(stdout.status, exit, name + ': ' + stdout.stdout);
  assert.equal(report.exit_code, exit, name);
  assert.equal(report.outcome, ['pass', 'regression', 'inconclusive'][exit], name);
  assert.equal(report.coverage, exit === 2 ? 'incomplete' : 'complete', name);
  assert.equal(report.schema_version, 1);
  assert.equal(report.tool_version, version);
  extra(report);
  cases.push({name, exit, report});
}

function clean(n) {
  return report => {
    assert.equal(report.aligned_glyphs, n);
    assert.equal(report.compared_glyphs, n);
    assert.equal(report.mismatched_occurrences, 0);
    assert.equal(report.diagnostics.length, 0);
  };
}

function reason(code, message) {
  return report => {
    const issue = report.diagnostics.find(d => d.code === code);
    assert.ok(issue, JSON.stringify(report.diagnostics));
    if (message) assert.match(issue.message, message);
  };
}

check('same ready export', fixed, fixed, 0, clean(300));
const classic = input('pdfbox-classic');
check('real PDFBox compressed save', classic, input('pdfbox-compressed'), 0, clean(38));
check('PDFBox compressed save with controlled wrong mapping', classic, input('pdfbox-wrong-unicode'), 1, report => {
  assert.equal(report.mismatched_occurrences, 1);
  const [issue] = report.diagnostics;
  assert.equal(issue.candidate.page, 1);
  assert.deepEqual(issue.baseline.unicode, ['U+0021']);
  assert.deepEqual(issue.candidate.unicode, ['U+005A']);
  assert.ok(issue.candidate.cmap_object.number > 0);
});
for (const mode of ['incremental', 'hybrid', 'size']) {
  check('PDFBox structure control ' + mode, classic, input('pdfbox-' + mode + '-control'), 2,
    reason('unsupported', mode === 'size' ? /count limit/ : /incremental PDF or hybrid/));
}
check('QPDF 12.4.1 PNG Up xref rewrite', fixed, input('qpdf-normal'), 0, clean(300));
check('QPDF rewrite of controlled wrong mapping', fixed, input('qpdf-wrong-unicode'), 1, report => {
  assert.equal(report.aligned_glyphs, 300);
  assert.equal(report.compared_glyphs, 300);
  assert.equal(report.mismatched_occurrences, 1);
  const [issue] = report.diagnostics;
  assert.equal(issue.candidate.page, 1);
  assert.deepEqual(issue.baseline.unicode, ['U+0021']);
  assert.deepEqual(issue.candidate.unicode, ['U+005A']);
  assert.ok(issue.candidate.cmap_object.number > 0);
});
for (const [mode, message] of [
  ['columns', /columns differ/],
  ['length', /row length differs/],
  ['row', /does not use PNG Up/],
]) {
  check('QPDF xref control ' + mode, fixed, input('qpdf-xref-' + mode + '-control'), 2,
    reason('invalid_input', message));
}
check('real PDFKit #1659', fixed, input('pdfkit-0.17.2-300'), 1, report => {
  assert.equal(report.aligned_glyphs, 300);
  assert.equal(report.compared_glyphs, 0);
  assert.equal(report.mismatched_occurrences, 0);
  const [issue] = report.diagnostics;
  assert.equal(issue.code, 'cmap_syntax');
  assert.equal(issue.cmap.span.operator, 'beginbfrange');
  assert.equal(issue.cmap.declared, 1);
  assert.equal(issue.cmap.observed, 2);
  assert.equal(issue.candidate.page, 1);
  assert.equal(issue.candidate.operator, 'TJ');
  assert.ok(issue.cmap.cmap_object.number > 0);
});
check('malformed baseline is inconclusive', input('pdfkit-0.17.2-300'), fixed, 2, reason('cmap_syntax'));
check('200 independent glyphs stay below the bug threshold',
  input('pdfkit-0.18.0-200'), input('pdfkit-0.17.2-200'), 0, clean(200));
check('300 copies of A are one glyph',
  input('pdfkit-0.17.2-repeated-a'), input('pdfkit-0.17.2-repeated-a'), 0, clean(300));
check('different embedded subset and renumbered glyphs', fixed, input('subset-reordered'), 0, clean(300));
check('cross-subset Unicode change', fixed, input('wrong-unicode'), 1, report => {
  assert.equal(report.mismatched_occurrences, 1);
  assert.equal(report.compared_glyphs, 300);
  assert.equal(report.diagnostics.length, 1);
  const [issue] = report.diagnostics;
  assert.equal(issue.code, 'mapping_changed');
  assert.deepEqual(issue.baseline.unicode, ['U+0021']);
  assert.deepEqual(issue.candidate.unicode, ['U+005A']);
  assert.notEqual(issue.baseline.gid, issue.candidate.gid);
  assert.notEqual(issue.baseline.code, issue.candidate.code);
  for (const witness of [issue.baseline, issue.candidate]) {
    assert.equal(witness.page, 1);
    assert.equal(witness.operator, 'TJ');
    assert.equal(witness.rule.operator, 'bfrange');
    assert.ok(witness.rule.decoded_offset <= witness.rule.value_offset);
    assert.ok(witness.rule.value_offset < witness.rule.decoded_end);
  }
});
check('position differs', fixed, input('shifted'), 2, reason('unaligned_glyph'));
check('ambiguous overprint', input('overprint'), input('overprint'), 2, reason('ambiguous_alignment'));
check('unused code, CMap object and subset name change', fixed, input('unused-and-renamed'), 0, clean(300));
check('multiple streams and inherited page resources', fixed, input('split-inherited'), 0, clean(300));
check('PDF literal string and equivalent Tj', fixed, input('literal-tj'), 0, clean(300));
check('real CIDToGIDMap stream preserves glyph identity', fixed, input('explicit-cid-to-gid'), 0, clean(300));
check('ActualText shadows font mapping', fixed, input('marked-actualtext'), 2, reason('unsupported', /ActualText/));
check('encrypted input', fixed, input('encrypted'), 2, reason('unsupported', /encrypted/));
check('changed display rotation is inconclusive', fixed, input('rotated'), 2, reason('unaligned_page'));
check('CMap inheritance does not masquerade as regression', fixed, input('inherited-cmap'), 2, reason('cmap_unsupported'));
check('ToUnicode loss is visible for used characters', fixed, input('missing-tounicode'), 1, report => {
  assert.equal(report.mismatched_occurrences, 300);
  assert.equal(report.diagnostics[0].code, 'mapping_missing');
  assert.equal(report.diagnostics.length + report.diagnostics_omitted, 300);
});
check('baseline has no reliable mapping', input('missing-tounicode'), fixed, 2, reason('baseline_unmapped'));
check('missing input', fixed, input('does-not-exist'), 2, reason('input_error'));
check('invalid container', fixed, join(__dirname, 'fixtures/source-300.txt'), 2, reason('invalid_input'));
check('page to nested forms preserves text scope and transform', fixed, input('nested-form'), 0, clean(300));
check('legacy form inherits page resources', fixed, input('nested-form-page-resources'), 0, clean(300));
check('explicit form scope cannot fall through', fixed, input('nested-form-missing-resource'), 2, reason('invalid_input', /Font/));
check('recursive forms are inconclusive', fixed, input('recursive-form'), 2, report => {
  reason('unsupported', /recursive Form/)(report);
  assert.equal(report.diagnostics[0].stream.form_path[0].resource, '/Loop');
});
check('nested form cross-subset drift', input('nested-form'), input('nested-form-wrong'), 1, report => {
  assert.equal(report.mismatched_occurrences, 1);
  const [issue] = report.diagnostics;
  assert.equal(issue.code, 'mapping_changed');
  assert.deepEqual(issue.baseline.form_path.map(x => x.resource), ['/Outer', '/Leaf']);
  assert.deepEqual(issue.candidate.form_path.map(x => x.resource), ['/Outer', '/ChangedLeaf']);
  assert.equal(issue.candidate.content_object.number, issue.candidate.form_path[1].form_object.number);
  assert.deepEqual(issue.candidate.unicode, ['U+005A']);
});
for (const angle of [90, 180, 270]) {
  check('rotate ' + angle + ' and cropped page normalized', input('crop-rotate-' + angle),
    input('crop-flatten-' + angle), 0, clean(300));
}
check('rotation normalized Unicode regression', input('crop-rotate-90'), input('crop-flatten-90-wrong'), 1, report => {
  assert.equal(report.mismatched_occurrences, 1);
  const [issue] = report.diagnostics;
  assert.equal(issue.code, 'mapping_changed');
  assert.deepEqual(issue.candidate.unicode, ['U+005A']);
  assert.ok(Math.abs(issue.baseline.origin_x - issue.candidate.origin_x) > 100);
  assert.ok(Math.abs(issue.baseline.display_origin_x - issue.candidate.display_origin_x) < 0.01);
  assert.ok(Math.abs(issue.baseline.display_origin_y - issue.candidate.display_origin_y) < 0.01);
});
check('invalid rotation is rejected', fixed, input('invalid-rotate'), 2, reason('invalid_input', /multiple of 90/));
check('equal non-default UserUnit is supported', input('unit-scaled'), input('unit-scaled'), 0, clean(300));
check('changed UserUnit remains inconclusive across readers', fixed, input('unit-scaled'), 2, reason('unaligned_page', /UserUnit/));
check('zero UserUnit is rejected', fixed, input('invalid-unit'), 2, reason('invalid_input', /positive/));
check('reordered draws are inconclusive by default', fixed, input('draws-reordered'), 2, reason('unaligned_glyph'));
check('opt-in reordering uses a unique mapping for all characters', fixed, input('draws-reordered'), 0, report => {
  clean(300)(report);
  assert.equal(report.position_aligned_pages, 1);
}, ['--align-by-position']);
check('opt-in reordering preserves the changed ToUnicode witness', fixed, input('draws-reordered-wrong'), 1, report => {
  assert.equal(report.position_aligned_pages, 1);
  assert.equal(report.mismatched_occurrences, 1);
  const [issue] = report.diagnostics;
  assert.deepEqual(issue.baseline.unicode, ['U+0021']);
  assert.deepEqual(issue.candidate.unicode, ['U+005A']);
  assert.ok(issue.candidate.operator_offset > issue.baseline.operator_offset);
}, ['--align-by-position']);
check('opt-in does not bypass different positions', fixed, input('shifted'), 2,
  reason('unaligned_glyph'), ['--align-by-position']);
check('near but unique positional anchors', input('positions-unique-before'),
  input('positions-unique-after'), 0, clean(2));
check('cross-file tolerance ambiguity is inconclusive', input('positions-tight-before'),
  input('positions-tight-after'), 2, reason('ambiguous_alignment', /more than one compatible/));

const quote = input('quote-classic');
check('PDFBox mixed-language quote saves', quote, input('quote-compressed'), 0, report => {
  clean(224)(report);
  assert.deepEqual(report.page_results.map(page => [page.outcome, page.compared_glyphs]),
    [['pass', 130], ['pass', 94]]);
});
check('quote page two controlled mapping change', quote, input('quote-wrong-unicode'), 1, report => {
  assert.equal(report.mismatched_occurrences, 1);
  assert.deepEqual(report.page_results.map(page => [page.outcome, page.mismatched_occurrences]),
    [['pass', 0], ['regression', 1]]);
  const [issue] = report.diagnostics;
  assert.equal(report.diagnostics.length, 1);
  assert.equal(issue.code, 'mapping_changed');
  assert.equal(issue.page, 2);
  assert.deepEqual(issue.baseline.unicode, ['U+5408']);
  assert.deepEqual(issue.candidate.unicode, ['U+53F0']);
});
check('encrypted mixed-language quote', quote, input('quote-encrypted'), 2, report => {
  reason('unsupported', /encrypted PDF/)(report);
  assert.deepEqual(report.page_results, []);
});

const human = run('check', fixed, input('wrong-unicode'));
assert.equal(human.status, 1);
assert.match(human.stdout, /REGRESSION/);
assert.match(human.stdout, /U\+0021/);
assert.match(human.stdout, /U\+005A/);
const malformedCommand = run('check', '--json');
assert.equal(malformedCommand.status, 2);
assert.equal(JSON.parse(malformedCommand.stdout).diagnostics[0].side, 'command');

const lock = JSON.parse(readFileSync(join(__dirname, 'assets', 'license-lock.json'), 'utf8'));
const font = lock.liberation;
const fontResult = run('font-info', join(__dirname, '..', font.font));
assert.equal(fontResult.status, 0);
const metadata = JSON.parse(fontResult.stdout);
assert.equal(metadata.schema_version, 1);
assert.equal(metadata.tool_version, version);
assert.equal(metadata.outcome, 'available');
for (const [id, expected] of [[1, font.family], [5, font.nameVersion],
  [13, font.licenseDescription], [14, font.licenseUrl]]) {
  assert.deepEqual([...new Set(metadata.records.filter(record => record.name_id === id)
    .map(record => record.value))], [expected]);
}
for (const [args, outcome] of [[['font-info', fixed], 'unsupported'],
  [['font-info'], 'invalid_input']]) {
  const failure = run(...args);
  assert.equal(failure.status, 2);
  const report = JSON.parse(failure.stdout);
  assert.equal(report.outcome, outcome);
  assert.equal(report.exit_code, 2);
}

const inventories = [
  ['quote-classic', 224, [1, 2]], ['quote-compressed', 224, [1, 2]],
  ['pdfkit-0.18.0-300', 300, [1]], ['subset-reordered', 300, [1]],
  ['nested-form', 300, [1]],
  ['pdfkit-0.17.2-repeated-a', 300, [1]],
  ['pdfkit-0.18.0-200', 200, [1]],
];
for (const [name, draws, pages] of inventories) {
  const path = input(name);
  const result = run('pdf-fonts', path);
  const report = JSON.parse(result.stdout);
  assert.equal(result.status, 0, name);
  assert.equal(report.outcome, 'complete');
  assert.equal(report.pdf_sha256, createHash('sha256').update(readFileSync(path)).digest('hex'));
  assert.equal(report.fonts.length, 1);
  const [item] = report.fonts;
  assert.equal(item.sha256, lock.embeddedPrograms[name + '.pdf']);
  assert.equal(item.draws, draws);
  if (!name.startsWith('quote-')) {
    assert.equal(item.distinct_gids, name.endsWith('repeated-a') ? 1 : draws);
  }
  assert.deepEqual(item.pages, pages);
  assert.equal(item.metadata_status, 'unavailable');
  assert.ok(item.font_file_object.number > 0);
}
for (const args of [[], [input('encrypted')], [input('pdfbox-hybrid-control')],
  [input('qpdf-xref-columns-control')], [input('quote-encrypted')]]) {
  const result = run('pdf-fonts', ...args);
  assert.equal(result.status, 2);
  assert.notEqual(JSON.parse(result.stdout).outcome, 'complete');
}
const result = {
  toolVersion: version,
  node: process.version,
  artifactSha256: createHash('sha256').update(readFileSync(binary)).digest('hex'),
  casesPassed: cases.length + 3,
  fontMetadataChecksPassed: 3,
  inventoryChecksPassed: inventories.length + 5,
  cases: cases.map(({name, exit, report}) => ({
    name, exit, aligned: report.aligned_glyphs, compared: report.compared_glyphs,
    mismatches: report.mismatched_occurrences, diagnostic: report.diagnostics[0] || null,
  })),
};
writeFileSync(join(__dirname, 'cli-results.json'), JSON.stringify(result, null, 2) + '\n');
console.log('PASS: ' + result.casesPassed + ' command-line checks.');
console.log('PASS: ' + result.inventoryChecksPassed + ' inventory checks.');
console.log('PASS: ' + result.fontMetadataChecksPassed + ' font-info checks.');
