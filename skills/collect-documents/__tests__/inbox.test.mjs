import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import { mkdtempSync, mkdirSync, writeFileSync, existsSync, rmSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pendingReports, register, reportName, tidy, migrate, KINDS, TIERS } from '../scripts/inbox.mjs';
import { loadManifest } from '../scripts/manifest.mjs';

const CATEGORY = KINDS.sellside.category;

// Smallest PDF poppler reads: one page with the given text.
function tinyPdf(text) {
  const stream = `BT /F1 12 Tf 72 720 Td (${text}) Tj ET`;
  const objs = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
    `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`,
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
  ];
  let body = '%PDF-1.4\n';
  const offsets = objs.map((o, i) => { const at = body.length; body += `${i + 1} 0 obj\n${o}\nendobj\n`; return at; });
  const xref = body.length;
  body += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n${offsets.map((o) => `${String(o).padStart(10, '0')} 00000 n \n`).join('')}`;
  return `${body}trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
}

let dir;
const m = () => ({ items: {} });
beforeEach(() => {
  dir = mkdtempSync(join(tmpdir(), 'sellside-'));
  mkdirSync(join(dir, CATEGORY));
  writeFileSync(join(dir, CATEGORY, 'pdfdownload.pdf'), tinyPdf('ARGUS A6 Report'));
});
afterEach(() => rmSync(dir, { recursive: true, force: true }));

describe('sell-side inbox (the user drops PDFs in; they get filed year-first like everything else)', () => {
  it('lists unregistered PDFs with their first-page text so the firm can be identified', () => {
    const [p] = pendingReports(dir, m());
    expect(p).toMatchObject({ file: 'pdfdownload.pdf', pages: 1 });
    expect(p.firstPage).toContain('ARGUS');
  });

  it('names reports date-first so the folder sorts chronologically', () => {
    expect(reportName({ date: '2026-10-29', firm: 'JPM', type: 'earnings recap', title: 'Overall Good 3Q' }))
      .toBe('2026-10-29 JPM earnings recap - Overall Good 3Q.pdf');
    expect(reportName({ date: '2026-11-04', firm: 'Argus', type: 'quant rating' })).toBe('2026-11-04 Argus quant rating.pdf');
  });

  it('renames, registers and remembers the original name; a registered report is no longer pending', () => {
    const man = m();
    register(dir, man, [{ file: 'pdfdownload.pdf', date: '2026-11-04', firm: 'Argus', type: 'quant rating', title: 'A6' }]);
    expect(existsSync(join(dir, CATEGORY, TIERS[3], '2026-11-04 Argus quant rating - A6.pdf'))).toBe(true);
    const e = Object.values(man.items)[0];
    expect(e.note).toContain('pdfdownload.pdf');
    expect(pendingReports(dir, man)).toEqual([]);
  });

  it('rejects the whole plan on one bad entry, so the folder is never half renamed', () => {
    writeFileSync(join(dir, CATEGORY, 'b.pdf'), tinyPdf('x'));
    expect(() => register(dir, m(), [
      { file: 'pdfdownload.pdf', date: '2026-11-04', firm: 'Argus', type: 'quant rating' },
      { file: 'b.pdf', date: 'Nov 4', firm: 'X', type: 'quant rating' },
    ])).toThrow(/date/);
    expect(existsSync(join(dir, CATEGORY, 'pdfdownload.pdf'))).toBe(true);
  });

  it('only accepts the report types on the firm tier list', () => {
    expect(() => register(dir, m(), [{ file: 'pdfdownload.pdf', date: '2026-11-04', firm: 'Argus', type: 'misc' }])).toThrow(/type/);
  });
});

describe('source tiers (a J.P. Morgan note outweighs a Seeking Alpha piece, which outweighs a news story)', () => {
  it('files a bank note in tier 1 by its ranked firm, and records the tier for the street research', () => {
    const man = m();
    register(dir, man, [{ file: 'pdfdownload.pdf', date: '2026-10-29', firm: 'JPM', type: 'earnings recap', title: 'Good 3Q' }]);
    expect(existsSync(join(dir, CATEGORY, TIERS[1], '2026-10-29 JPM earnings recap - Good 3Q.pdf'))).toBe(true);
    expect(Object.values(man.items)[0].tier).toBe(1);
  });

  it('refuses a source the firm ranking does not list unless the plan gives its tier', () => {
    expect(() => register(dir, m(), [{ file: 'pdfdownload.pdf', date: '2026-11-01', firm: 'Seeking Alpha', type: 'article' }])).toThrow(/tier/);
    const man = m();
    register(dir, man, [{ file: 'pdfdownload.pdf', date: '2026-11-01', firm: 'Seeking Alpha', type: 'article', tier: 4, title: 'X' }]);
    expect(existsSync(join(dir, CATEGORY, TIERS[4], '2026-11-01 Seeking Alpha article - X.pdf'))).toBe(true);
  });

  it('moves reports filed before tiers (PDF and Markdown) into their tier folder', () => {
    const man = m();
    mkdirSync(join(dir, CATEGORY, '_md'));
    writeFileSync(join(dir, CATEGORY, '_md', 'pdfdownload.md'), '# x');
    man.items['sell:x'] = { category: CATEGORY, firm: 'Morningstar', label: 'pdfdownload', status: 'found',
      files: [`${CATEGORY}/pdfdownload.pdf`, `${CATEGORY}/_md/pdfdownload.md`] };
    tidy(dir, man);
    expect(existsSync(join(dir, CATEGORY, TIERS[3], 'pdfdownload.pdf'))).toBe(true);
    expect(existsSync(join(dir, CATEGORY, TIERS[3], '_md', 'pdfdownload.md'))).toBe(true);
    expect(man.items['sell:x'].files[1]).toBe(`${CATEGORY}/${TIERS[3]}/_md/pdfdownload.md`);
  });
});

// A 1x1 PNG: enough for the folder scan (OCR reads nothing from it, and the test does not need it to).
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=', 'base64');

describe('any format in, filed by the author (the tier is who wrote the view, never the channel it came through)', () => {
  it('lists a screenshot and a spreadsheet beside the PDFs, each with its format', () => {
    writeFileSync(join(dir, CATEGORY, 'screen.png'), PNG);
    writeFileSync(join(dir, CATEGORY, 'est.csv'), 'Metric,FY-2026,FY-2027\nRevenue,100,110\nEPS,1.5,1.7\n');
    const p = pendingReports(dir, m());
    expect(p.map((x) => [x.file, x.format])).toEqual([['est.csv', 'sheet'], ['pdfdownload.pdf', 'pdf'], ['screen.png', 'image']]);
    expect(p[0].firstPage).toContain('Revenue');
  });

  it('keeps the original extension when it renames, and files by the author tier', () => {
    writeFileSync(join(dir, CATEGORY, 'est.csv'), 'Metric,FY-2026\nEPS,1.5\n');
    writeFileSync(join(dir, CATEGORY, 'screen.png'), PNG);
    const man = m();
    register(dir, man, [
      { file: 'est.csv', date: '2026-12-02', firm: 'Koyfin', type: 'consensus data', title: 'EPS estimates' },
      { file: 'screen.png', date: '2026-12-02', firm: 'Koyfin', type: 'consensus data', title: 'Targets screen' },
    ]);
    expect(existsSync(join(dir, CATEGORY, TIERS[6], '2026-12-02 Koyfin consensus data - EPS estimates.csv'))).toBe(true);
    expect(existsSync(join(dir, CATEGORY, TIERS[6], '2026-12-02 Koyfin consensus data - Targets screen.png'))).toBe(true);
    const labels = Object.values(man.items).map((e) => e.label).sort();
    expect(labels).toEqual(['2026-12-02 Koyfin consensus data - EPS estimates', '2026-12-02 Koyfin consensus data - Targets screen']);
    expect(Object.values(man.items).every((e) => e.tier === 6)).toBe(true);
  });

  it('files an expert-network transcript in tier 2 and a broker note read on an aggregator in tier 1, with the channel recorded', () => {
    writeFileSync(join(dir, CATEGORY, 'b.pdf'), tinyPdf('x'));
    const man = m();
    register(dir, man, [
      { file: 'pdfdownload.pdf', date: '2026-11-20', firm: 'Tegus', type: 'expert call', title: 'Former sales VP on pricing' },
      { file: 'b.pdf', date: '2026-11-21', firm: 'JPM', type: 'flash note', title: 'Model update', via: 'AlphaSense' },
    ]);
    expect(existsSync(join(dir, CATEGORY, TIERS[2], '2026-11-20 Tegus expert call - Former sales VP on pricing.pdf'))).toBe(true);
    const jpm = Object.values(man.items).find((e) => e.firm === 'JPM');
    expect(jpm.tier).toBe(1);
    expect(jpm.via).toBe('AlphaSense');
    expect(jpm.files[0]).toBe(`${CATEGORY}/${TIERS[1]}/2026-11-21 JPM flash note - Model update.pdf`);
    expect(Object.values(man.items).find((e) => e.firm === 'Tegus').via).toBeUndefined();
  });
});

describe('migrate (a folder filed under the old four tiers moves to the six, once)', () => {
  function oldLayout() {
    const man = { items: {} };
    const put = (id, folder, name, firm, tier) => {
      mkdirSync(join(dir, CATEGORY, folder, '_md'), { recursive: true });
      writeFileSync(join(dir, CATEGORY, folder, `${name}.pdf`), '%PDF');
      writeFileSync(join(dir, CATEGORY, folder, '_md', `${name}.md`), '# x');
      man.items[id] = { category: CATEGORY, firm, label: name, status: 'found', tier,
        files: [`${CATEGORY}/${folder}/${name}.pdf`, `${CATEGORY}/${folder}/_md/${name}.md`] };
    };
    put('sell:jpm', '1 Broker Research', '2026-10-21 JPM earnings recap - Q3', 'JPM', 1);
    put('sell:arg', '2 Independent Research', '2026-11-11 Argus quant rating', 'Argus', 2);
    put('sell:koy', '2 Independent Research', '2026-11-12 Koyfin company report - Consensus page', 'Koyfin', 2);
    put('sell:sa', '3 Independent Analysis', '2026-11-13 Seeking Alpha article - Bear case', 'Seeking Alpha', 3);
    put('sell:news', '4 News and Trade Press', '2026-11-14 Reuters news - Recall', 'Reuters', 4);
    return man;
  }

  it('shifts old tiers 2, 3 and 4 to 3, 4 and 5, re-files a street-data vendor to tier 6, and leaves tier 1 alone', () => {
    const man = oldLayout();
    const moves = migrate(dir, man);
    expect(moves.map((x) => x.id).sort()).toEqual(['sell:arg', 'sell:koy', 'sell:news', 'sell:sa']);
    expect(man.items['sell:arg'].tier).toBe(3);
    expect(existsSync(join(dir, CATEGORY, TIERS[3], '_md', '2026-11-11 Argus quant rating.md'))).toBe(true);
    expect(man.items['sell:sa'].tier).toBe(4);
    expect(man.items['sell:sa'].files[0]).toBe(`${CATEGORY}/${TIERS[4]}/2026-11-13 Seeking Alpha article - Bear case.pdf`);
    expect(man.items['sell:news'].tier).toBe(5);
    expect(existsSync(join(dir, CATEGORY, TIERS[5], '2026-11-14 Reuters news - Recall.pdf'))).toBe(true);
    expect(man.items['sell:koy'].tier).toBe(6);
    expect(existsSync(join(dir, CATEGORY, TIERS[6], '_md', '2026-11-12 Koyfin company report - Consensus page.md'))).toBe(true);
    expect(man.items['sell:jpm'].tier).toBe(1);
    expect(existsSync(join(dir, CATEGORY, '2 Independent Research'))).toBe(false);
    expect(existsSync(join(dir, CATEGORY, '4 News and Trade Press'))).toBe(false);
    // the manifest on disk was saved and rendered
    expect(loadManifest(dir).items['sell:news'].tier).toBe(5);
    expect(readFileSync(join(dir, '_manifest.md'), 'utf8')).toContain('Reuters');
  });

  it('does nothing the second time, so it is safe to run on every ticker', () => {
    const man = oldLayout();
    migrate(dir, man);
    const again = migrate(dir, loadManifest(dir));
    expect(again).toEqual([]);
    expect(loadManifest(dir).items['sell:arg'].tier).toBe(3);
  });
});

