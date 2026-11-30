// The wikitext reader under the GICS layer. If a cell is read from the wrong column or keeps markup, a ticker gets
// someone else's sub-industry (or a ticker like "BRK.B <!-- comment -->" that matches nothing). No network.
import test from 'node:test';
import assert from 'node:assert/strict';
import { tables, clean } from '../lib/marketdata/wikitext.mjs';

test('a table is read by header name: an extra or reordered column does not shift the data', () => {
  const t = tables(`{| class="wikitable"
|-
! Founded !! [[Ticker symbol|Symbol]] !! GICS Sub-Industry<ref>note</ref>
|-
| 1902 || {{NyseSymbol|MMM}} || [[Conglomerate|Industrial Conglomerates]]
|}`)[0];
  assert.deepEqual(t.header, ['Founded', 'Symbol', 'GICS Sub-Industry']);
  assert.deepEqual(t.rows, [['1902', 'MMM', 'Industrial Conglomerates']]);
});

test('attributes before a cell are dropped; a pipe inside a link or template is not an attribute marker', () => {
  const t = tables(`{| class="wikitable"
|-
! style="border-color:inherit;" | [[Symbol]]
! GICS Sub-Industry
|-
| style="border-color:inherit;" | {{NasdaqSymbol|AAL}}
| [[Airline|Passenger Airlines]]
|}`)[0];
  assert.deepEqual(t.header, ['Symbol', 'GICS Sub-Industry']);
  assert.deepEqual(t.rows, [['AAL', 'Passenger Airlines']]);
});

test('clean keeps only what a reader sees: comments, anchors, refs and link targets go', () => {
  assert.equal(clean('{{Anchor|A}}{{NyseSymbol|AAMI}}'), 'AAMI');
  assert.equal(clean('{{NyseSymbol|BRK.B}} <!-- DO NOT CHANGE THIS TICKER -->'), 'BRK.B');
  assert.equal(clean('[[Commodity chemicals| Commodity Chemicals]]'), 'Commodity Chemicals');
  assert.equal(clean('[https://www.sec.gov/x view]'), 'view');
  assert.equal(clean('Health Care<ref name="a">x</ref> Equipment'), 'Health Care Equipment');
});

const T = (body) => tables(`{| class="wikitable"\n|-\n! Symbol !! GICS Sub-Industry\n${body}\n|}`)[0];

test('a cell line that is a template close (|}}) does not end the table, so later rows are not lost', () => {
  const t = T(`|-\n| {{NyseSymbol|AAA\n|}}\n| Gold\n|-\n| BBB || Silver`);
  assert.deepEqual(t.rows.map((r) => r[0]), ['AAA', 'BBB']);
});

test('lines inside a multi-line ref or template stay in their cell, so they cannot shift the columns', () => {
  const t = T(`|-\n| AAA<ref>{{cite web\n|url=https://x.org\n|title=Y}}</ref>\n| Gold\n|-\n| BBB<ref>a\n|b</ref>\n| Silver`);
  assert.deepEqual(t.rows, [['AAA', 'Gold'], ['BBB', 'Silver']]);
});

test('a line starting with neither | nor ! continues the cell above (a long name wrapped by an editor)', () => {
  const t = T(`|-\n| AAA\n| Health Care\nEquipment`);
  assert.deepEqual(t.rows, [['AAA', 'Health Care Equipment']]);
});

test('a row header (! scope="row" |) after the header row is a data cell, not another column name', () => {
  const t = T(`|-\n! scope="row" | AAA\n| Gold\n|-\n! scope="row" | BBB || Silver`);
  assert.deepEqual(t.header, ['Symbol', 'GICS Sub-Industry']);
  assert.deepEqual(t.rows, [['AAA', 'Gold'], ['BBB', 'Silver']]);
});

test('clean resolves nested templates inside out and shows a sort template\'s display text', () => {
  assert.equal(clean('{{sort|{{NyseSymbol|X}}}}'), 'X');
  assert.equal(clean('{{sort|Berkshire|Berkshire Hathaway}}'), 'Berkshire Hathaway');
  assert.equal(clean('{{NyseSymbol|MMM}}'), 'MMM');
});

test('clean strips leftover HTML tags and decodes the common entities, so names match the hierarchy', () => {
  assert.equal(clean('Health Care<br />Equipment'), 'Health Care Equipment');
  assert.equal(clean('<small>Oil &amp; Gas</small> &ndash; Drilling &mdash; x &#39;y&#39; &quot;z&quot;'), 'Oil & Gas – Drilling — x \'y\' "z"');
});

test('an unclosed {{, <ref> or <!-- in one row does not swallow the rows after it (Wikipedia shows it as text)', () => {
  for (const junk of [' {{citation needed', ' <ref>note', ' <!-- editor']) {
    const t = T(`|-\n| AAA || Gold\n|-\n| BBB${junk}\n| Silver\n|-\n| CCC || Bronze\n|-\n| DDD || Tin`);
    assert.deepEqual(t.rows.slice(2).map((r) => r[0]), ['CCC', 'DDD'], junk);
  }
});

test('clean: a link whose URL is a module call keeps only its shown text (the S&P 600 list wrote PRK and TMP this way)', () => {
  assert.equal(clean('[{{#invoke:Stock tickers/NYSE|GetURL|PRK|exchange=AMEX}} PRK]'), 'PRK');
  assert.equal(clean('[{{#invoke:Stock tickers/NYSE|GetURL|TMP|exchange=AMEX}} TMP]'), 'TMP');
});
