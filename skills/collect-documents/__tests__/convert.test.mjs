import { describe, it, expect } from 'vitest';
import { fileURLToPath } from 'node:url';
import { mkdtempSync, writeFileSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { execFileSync } from 'node:child_process';
import { cleanEdgarHtml, convertToMarkdown } from '../scripts/convert.mjs';

describe('EDGAR HTML → Markdown', () => {
  const html = `<html><body>
    <ix:header>hidden machine metadata</ix:header>
    <p style="color:red">Revenue was <ix:nonFraction name="us-gaap:Revenues">1,234</ix:nonFraction> million</p>
    <table><tr><td>Segment</td><td>Q1</td></tr><tr><td>Auto</td><td>100</td></tr></table>
  </body></html>`;
  const md = convertToMarkdown(cleanEdgarHtml(html));

  it('keeps visible iXBRL numbers and drops hidden metadata', () => {
    expect(md).toContain('Revenue was 1,234 million');
    expect(md).not.toContain('hidden machine metadata');
  });
  it('keeps financial tables as Markdown tables (segment data must survive)', () => {
    expect(md).toContain('| Segment | Q1 |');
    expect(md).toContain('| --- | --- |');
    expect(md).toContain('| Auto | 100 |');
  });
  it('survives an empty <table> (old EDGAR 10-Qs have them; one crash loses the whole filing)', () => {
    const out = convertToMarkdown(cleanEdgarHtml(
      '<p>Net sales rose</p><table></table><table><tr><td>Sales</td><td>1,000</td></tr></table>'));
    expect(out).toContain('Net sales rose');
    expect(out).toContain('| Sales | 1,000 |');
  });
  // A statement whose first row is all <th> cells, each cell's text inside a <p> (RH's cash flow statement from
  // 2019), used to go through the gfm plugin's table rule, which puts every cell on several lines: no reader can
  // find the statement. Every table takes the one-line-per-row rule, whatever its first row is made of.
  it('keeps each row of a table with a <th> first row and <p> cells on one line', () => {
    const out = convertToMarkdown(cleanEdgarHtml(
      '<table><tr><th><div><p><span>x</span></p></div></th><th><p><b>YEAR ENDED</b></p></th></tr>'
      + '<tr><td><p><b>CASH FLOWS FROM OPERATING ACTIVITIES</b></p></td><td><p></p></td></tr>'
      + '<tr><td><p>Net income</p></td><td><p>127,561</p></td></tr></table>'));
    expect(out).toContain('| x | YEAR ENDED |');
    expect(out).toContain('| CASH FLOWS FROM OPERATING ACTIVITIES |  |');
    expect(out).toContain('| Net income | 127,561 |');
    expect(out.split('\n').filter((l) => l.trim()).every((l) => l.startsWith('| ') && l.endsWith(' |'))).toBe(true);
  });
});

// The IR agent converts saved HTML pages with this CLI so it never types out
// document text itself.
describe('convert CLI', () => {
  it('writes a source comment plus the converted Markdown', () => {
    const dir = mkdtempSync(join(tmpdir(), 'gather-test-'));
    try {
      writeFileSync(join(dir, 'page.html'), '<html><body><h1>Investor Day</h1><p>Hello <b>all</b></p></body></html>');
      execFileSync('node', [fileURLToPath(new URL('../scripts/convert.mjs', import.meta.url)), join(dir, 'page.html'), join(dir, 'page.md')]);
      expect(readFileSync(join(dir, 'page.md'), 'utf8')).toBe('<!-- source: local file -->\n\n# Investor Day\n\nHello **all**\n');
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });

  // Markdown copies go in a category's `_md/` subfolder, which may not exist yet.
  it('creates the output folder when it is missing', () => {
    const dir = mkdtempSync(join(tmpdir(), 'gather-test-'));
    try {
      writeFileSync(join(dir, 'page.html'), '<html><body><p>Hi</p></body></html>');
      const out = join(dir, 'Investor Events', '_md', 'page.md');
      execFileSync('node', [fileURLToPath(new URL('../scripts/convert.mjs', import.meta.url)), join(dir, 'page.html'), out]);
      expect(readFileSync(out, 'utf8')).toContain('Hi');
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
});

// SEC letters are often PDFs (pdftotext output) or old plain-text filings; their Markdown copy is the text itself, so
// readers can grep it like any other _md file, with page breaks marked and EDGAR's SGML wrapper lines dropped.
describe('plain text → Markdown (SEC letters)', () => {
  it('marks page breaks, drops SGML wrapper lines and trims blank runs', async () => {
    const { plainTextToMarkdown } = await import('../scripts/convert.mjs');
    const text = '<DOCUMENT>\n<TEXT>\nDear Mr. Smith:   \n\n\n\n\nComment 1. Revenue recognition\f<PAGE>\nResponse: we will revise.\n</TEXT>\n';
    expect(plainTextToMarkdown(text)).toBe('Dear Mr. Smith:\n\nComment 1. Revenue recognition\n\n---\n\nResponse: we will revise.');
  });
});
