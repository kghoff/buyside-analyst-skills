// Wikipedia wikitext tables, read just well enough for the GICS pages: each table's header names and its rows of
// cells, with links, templates and references reduced to the text a reader sees. Pure: no network, no files.

// The visible text of a wikitext fragment: [[Page|Text]] -> Text, {{NyseSymbol|MMM}} -> MMM, {{sort|key|Shown}} ->
// Shown; nested templates resolve inside out; comments, refs, anchors and HTML tags gone (the S&P 500 page puts an
// editor's comment right after BRK.B).
const ENTITIES = { ndash: '\u2013', mdash: '\u2014', quot: '"', nbsp: ' ' };
function template(inner) {
  const [name, ...params] = inner.split('|');
  if (/^\s*anchor\s*$/i.test(name)) return '';
  if (/^\s*sort\s*$/i.test(name)) return params.at(-1) ?? '';
  // a module call that builds a link's URL ('[{{#invoke:Stock tickers/NYSE|GetURL|PRK|exchange=AMEX}} PRK]', the S&P
  // 600 list, 2026-11): stand in a URL, so the external-link rule below keeps only the shown text (PRK)
  if (/^\s*#invoke:/i.test(name)) return 'https://invoke';
  return params[0] ?? '';
}
export function clean(s) {
  let t = String(s)
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/<ref[^>]*\/>|<ref[^>]*>[\s\S]*?<\/ref>/gi, '')
    .replace(/<br\s*\/?>/gi, ' ')
    .replace(/<\/?[a-z][^>]*>/gi, '')
    .replace(/\[\[(?:[^|\]]*\|)?([^\]]*)\]\]/g, '$1');
  for (let prev = null; prev !== t;) {
    prev = t;
    t = t.replace(/\{\{([^{}]*)\}\}/g, (_, inner) => template(inner));
  }
  return t
    .replace(/\[(?:https?:)?\/\/\S+\s+([^\]]*)\]/g, '$1')
    .replace(/'{2,}/g, '')
    .replace(/&(ndash|mdash|quot|nbsp);/g, (_, e) => ENTITIES[e])
    .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(Number(n)))
    .replace(/&amp;/g, '&')
    .replace(/\s+/g, ' ')
    .trim();
}

// A cell may start with attributes ('style="..." | text'): keep what follows the last pipe outside [[ ]] and {{ }}.
function content(cell) {
  let depth = 0;
  let cut = -1;
  for (let i = 0; i < cell.length; i++) {
    const two = cell.slice(i, i + 2);
    if (two === '[[' || two === '{{') { depth++; i++; continue; }
    if (two === ']]' || two === '}}') { depth--; i++; continue; }
    if (cell[i] === '|' && depth === 0) cut = i;
  }
  return cut >= 0 ? cell.slice(cut + 1) : cell;
}

// How many {{ templates, <ref> references and <!-- comments --> a line leaves open (negative: closes).
const count = (s, re) => (s.match(re) ?? []).length;
const opens = (line) => count(line, /\{\{/g) - count(line, /\}\}/g)
  + count(line, /<ref(?:\s[^>]*)?(?<!\/)>/gi) - count(line, /<\/ref\s*>/gi)
  + count(line, /<!--/g) - count(line, /-->/g);

// Every {| ... |} table: { attrs, header: [names], rows: [[cells]] }. The table ends on a line starting '|}' (not a
// '|}}' template close). Header cells come from '!' lines before the first data row ('!!' splits several on one
// line); a '!' line after the header row (a row header, '! scope="row" | X') is a data cell. Data cells come from '|'
// lines ('||' splits several on one line, a leading '||' is one marker). A line starting with neither, or any line
// inside a template, reference or comment left open by the line above, continues the cell above. A row separator
// ('|-') closes whatever is still open: an unclosed '{{' is text on Wikipedia and must not swallow later rows.
export function tables(text) {
  const out = [];
  const END = /\n\|\}(?!\})/g;
  let i = 0;
  while ((i = text.indexOf('{|', i)) !== -1) {
    END.lastIndex = i;
    const m = END.exec(text);
    if (!m) break;
    const lines = text.slice(i, m.index).split('\n');
    const t = { attrs: lines[0], header: [], rows: [] };
    let row = null;
    let cells = null;        // the list holding the cell a continuation line joins
    let open = 0;            // templates / refs / comments still open from earlier lines
    let inHeader = true;     // until the row separator after the header row
    const add = (list, parts) => { list.push(...parts.map(content)); cells = list; };
    for (const line of lines.slice(1)) {
      if (line.startsWith('|-')) open = 0;
      const wasOpen = open > 0;
      open = Math.max(0, open + opens(line));
      if (wasOpen || !/^[|!]/.test(line)) {
        if (cells?.length) cells[cells.length - 1] += `\n${line}`;
        continue;
      }
      if (line.startsWith('|-')) { if (t.header.length) inHeader = false; row = null; continue; }
      if (line.startsWith('|+')) continue;
      if (line.startsWith('!') && inHeader && !row) { add(t.header, line.slice(1).split('!!')); continue; }
      if (!row) { row = []; t.rows.push(row); }
      if (line.startsWith('!')) add(row, line.slice(1).split(/!!|\|\|/));
      else add(row, (line.startsWith('||') ? line.slice(2) : line.slice(1)).split('||'));
    }
    t.header = t.header.map(clean);
    t.rows = t.rows.map((r) => r.map(clean));
    out.push(t);
    i = m.index + 3;
  }
  return out;
}
