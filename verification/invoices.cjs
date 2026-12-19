// Export real PDFKit invoices to a caller-owned temporary directory.
// Usage after npm ci --ignore-scripts --prefix verification/pdfkit:
// node verification/invoices.cjs OUTPUT
'use strict';
const {writeFileSync, mkdirSync} = require('node:fs');
const {resolve, join} = require('node:path');
const {createRequire} = require('node:module');
const root = resolve(__dirname, '../');
const kit = createRequire(process.argv[3] || join(root, 'verification/pdfkit/package.json'));
const PDFDocument = kit('pdfkit-good');
if (kit('pdfkit-good/package.json').version !== '0.18.0') throw new Error('Expected PDFKit 0.18.0');
const out = process.argv[2];
if (!out) throw new Error('Specify a new output directory');
mkdirSync(out);
const date = new Date('2026-01-01T00:00:00Z');
const font = join(root, 'verification/assets/LiberationSans-Regular.ttf');
const line = {lineBreak:false, features:{kern:false,liga:false,clig:false}};

async function invoice(name, actual, compress = true) {
  const doc = new PDFDocument({compress, info:{CreationDate:date, ModDate:date}});
  const chunks = [];
  doc.on('data', chunk => chunks.push(chunk));
  const end = new Promise((ok, fail) => { doc.on('end', ok); doc.on('error', fail); });
  doc.font(font).fontSize(16);
  doc.text('INV-202', 72, 72, line);
  const x = doc.x;
  if (actual !== null) doc.markContent('Span', {actual});
  doc.text('6', x, 72, line);
  if (actual !== null) doc.endMarkedContent();
  doc.end();
  await end;
  writeFileSync(join(out, name + '.pdf'), Buffer.concat(chunks), {flag:'wx'});
}

async function main() {
  await invoice('baseline', '6');
  await invoice('same', '6', false);
  await invoice('changed', '8');
  await invoice('unmarked', null);
}
main().catch(err => {console.error(err); process.exitCode = 1;});
