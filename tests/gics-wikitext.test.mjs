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
