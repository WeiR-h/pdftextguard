const { closeSync, existsSync, mkdirSync, openSync, readFileSync, renameSync,
  unlinkSync, writeFileSync } = require('node:fs');
const { createHash } = require('node:crypto');
const { fstatSync, readSync, statSync } = require('node:fs');
const { dirname, join, resolve } = require('node:path');
const { check } = require('./gate.cjs');

const outcomes = ['pass', 'regression', 'inconclusive'];

function readPairs(filename) {
  const manifest = JSON.parse(readFileSync(filename, 'utf8').replace(/^\uFEFF/, ''));
  if (manifest?.schema_version !== 1 || !Array.isArray(manifest.pairs) || !manifest.pairs.length) {
    throw Error('Expected schema_version 1 and a nonempty pairs array.');
  }
  const directory = dirname(resolve(filename));
  const ids = new Set();
  return manifest.pairs.map((pair, index) => {
    const { id, baseline, candidate } = pair ?? {};
    if (![id, baseline, candidate].every(value => typeof value === 'string' && value.trim() && !value.includes('\0'))) {
      throw Error(`Pair ${index + 1} must contain nonempty id, baseline and candidate strings.`);
    }
    if (ids.has(id)) throw Error(`Pair ${index + 1} has a duplicate id.`);
    ids.add(id);
    return { id, baseline: resolve(directory, baseline), candidate: resolve(directory, candidate) };
  });
}

function markdownSummary(summary, artifactLinks = true) {
  const lines = [
    '# PDFTextGuard suite',
    '',
    `Result **${summary.outcome}** (exit ${summary.exit_code}).`,
    ...outcomes.map(outcome => `- ${outcome}: ${summary.counts[outcome]}`),
    '',
    '| Pair | Outcome | Affected pages and reasons |' + (artifactLinks ? ' Reports |' : ''),
    '| --- | --- | --- |' + (artifactLinks ? ' --- |' : ''),
  ];
  for (const row of summary.pairs) {
    const id = row.id.replace(/[\r\n]+/g, ' ')
      .replace(/[\p{P}\p{Cc}\p{Cf}<>=+|~$]/gu, letter => `&#${letter.codePointAt(0)};`);
    const evidence = row.affected_pages.map(({page, diagnostic_codes}) =>
      `Page ${page} · ${diagnostic_codes.join(', ')}`);
    if (row.document_codes.length) evidence.push(`Document · ${row.document_codes.join(', ')}`);
    const links = artifactLinks ? ` [JSON](${row.report_path})` +
      (row.markdown_path ? ` · [Markdown](${row.markdown_path}) |` : ' |') : '';
    lines.push(`| ${id} | ${row.outcome} | ${evidence.join('<br>') || '—'} |${links}`);
  }
  return lines.join('\n') + '\n';
}

function writeJson(path, value) {
  const pending = path + '.tmp';
  const file = openSync(pending, 'wx');
  try {
    try {
      writeFileSync(file, JSON.stringify(value, null, 2) + '\n', 'utf8');
    } finally {
      closeSync(file);
    }
    renameSync(pending, path);
  } catch (error) {
    try {
      unlinkSync(pending);
    } catch {
      // Keep the original failure if cleanup is also unavailable.
    }
    throw error;
  }
}

// Optional, local to a single run. A cache hit requires the hashes recorded
// by the original CLI from the exact bytes it actually checked.
function digestInput(path) {
  let fd;
  try {
    if (!statSync(path).isFile()) return null;
    fd = openSync(path, 'r');
    const before = fstatSync(fd);
    if (!before.isFile() || before.size > 32 * 1024 * 1024) return null;
    const hash = createHash('sha256');
    const buffer = Buffer.allocUnsafe(65536);
    for (let offset = 0; offset < before.size;) {
      const n = readSync(fd, buffer, 0, Math.min(buffer.length, before.size - offset), offset);
      if (!n) return null;
      hash.update(buffer.subarray(0, n));
      offset += n;
    }
    const after = fstatSync(fd);
    if (before.size !== after.size || before.mtimeMs !== after.mtimeMs) return null;
    return hash.digest('hex');
  } catch {
    return null;
  } finally {
    if (fd !== undefined) closeSync(fd);
  }
}

function reuseReport(cache, pair, sidecar) {
  const key = JSON.stringify([pair.baseline, pair.candidate]);
  const saved = cache.get(key);
  if (saved && digestInput(pair.baseline) === saved.baseline &&
      digestInput(pair.candidate) === saved.candidate) {
    writeFileSync(sidecar, saved.text, {flag: 'wx'});
    return {report: JSON.parse(saved.json), reused: true};
  }
  cache.delete(key);
  const report = check(pair.baseline, pair.candidate, sidecar);
  const text = readFileSync(sidecar, 'utf8');
  const json = JSON.stringify(report);
  const baseline = /^\| Baseline \| \d+ \| `([0-9a-f]{64})` \|$/m.exec(text)?.[1];
  const candidate = /^\| Candidate \| \d+ \| `([0-9a-f]{64})` \|$/m.exec(text)?.[1];
  if (baseline && candidate && Buffer.byteLength(text) + Buffer.byteLength(json) <= 512 * 1024) {
    if (cache.size >= 8) cache.delete(cache.keys().next().value);
    cache.set(key, {baseline, candidate, text, json});
  }
  return {report, reused: false};
}

function runSuite(manifest, output, markdown = false, onReportDirectory, reuse = false) {
  if (reuse && !markdown) throw Error('Report reuse requires Markdown input hashes.');
  const cache = new Map();
  let reused = 0;
  const input = readPairs(manifest);
  const directory = resolve(output);
  mkdirSync(directory);
  const counts = {pass: 0, regression: 0, inconclusive: 0};
  const pairs = [];
  let exitCode = 0;
  let version;
  let stage = 'publish_report_dir';
  let activePair;
  try {
    onReportDirectory?.(directory);
    for (const [index, pair] of input.entries()) {
      activePair = {index: index + 1, id: pair.id};
      const name = 'pair-' + String(activePair.index).padStart(3, '0');
      const reportPath = name + '.json';
      const markdownPath = markdown ? name + '.md' : undefined;
      const sidecar = markdownPath && join(directory, markdownPath);
      stage = 'check';
      const verified = reuse ? reuseReport(cache, pair, sidecar)
        : {report: check(pair.baseline, pair.candidate, sidecar)};
      const report = verified.report;
      if (verified.reused) reused++;
      stage = 'write_report';
      if (sidecar && !existsSync(sidecar)) throw Error('Could not write Markdown.');
      writeJson(join(directory, reportPath), report);
      counts[report.outcome]++;
      exitCode = Math.max(exitCode, report.exit_code);
      version = report.tool_version;
      const affected = report.page_results.filter(page =>
        page.outcome === 'regression' || page.outcome === 'inconclusive');
      const documentCodes = new Set(report.diagnostics.filter(issue => issue.page == null).map(issue => issue.code));
      pairs.push({id: pair.id, outcome: report.outcome, exit_code: report.exit_code,
        report_path: reportPath, ...(markdownPath && {markdown_path: markdownPath}),
        affected_pages: affected, document_codes: [...documentCodes]});
    }
    activePair = undefined;
    stage = 'write_summary';
    const summary = {
      schema_version: 1, kind: 'suite', tool_version: version, outcome: outcomes[exitCode],
      exit_code: exitCode, counts, pairs,
    };
    const markdownPath = markdown ? join(directory, 'summary.md') : undefined;
    if (markdownPath) writeFileSync(markdownPath, markdownSummary(summary), {flag: 'wx'});
    const reportPath = join(directory, 'summary.json');
    writeJson(reportPath, summary);
    return {summary, directory, reportPath, markdownPath, reused};
  } catch (error) {
    const failure = {schema_version: 1, kind: 'suite_execution_error', stage,
      completed_pairs: pairs.length, ...(activePair && {pair: activePair})};
    try {
      writeJson(join(directory, 'execution-error.json'), failure);
    } catch {
      // The report directory may no longer be writable.
    }
    const context = activePair ? `${stage} for pair ${activePair.index}` : stage;
    throw Error(`Suite failed during ${context}: ${error.message}\nReports: ${directory}`, {cause: error});
  }
}

if (require.main === module) {
  try {
    const [manifest, output, flag, reuse, ...extra] = process.argv.slice(2);
    if (!manifest || !output || (flag !== undefined && flag !== '--markdown') ||
        (reuse !== undefined && reuse !== '--reuse-identical') || extra.length) {
      throw Error('Usage: node verification/suite.cjs pairs.json reports [--markdown [--reuse-identical]]');
    }
    const result = runSuite(manifest, output, flag === '--markdown', undefined, Boolean(reuse));
    if (reuse) console.log('Reused pairs: ' + result.reused);
    console.log(`PDFTextGuard suite: ${result.summary.outcome}. Report: ${result.reportPath}`);
    process.exitCode = result.summary.exit_code;
  } catch (error) {
    console.error('PDFTextGuard suite: ' + error.message);
    process.exitCode = 2;
  }
}

module.exports = { runSuite, markdownSummary, reuseReport };
