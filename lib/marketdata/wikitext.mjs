// Wikipedia wikitext tables, read just well enough for the GICS pages: each table's header names and its rows of
// cells, with links, templates and references reduced to the text a reader sees. Pure: no network, no files.

// The visible text of a wikitext fragment: [[Page|Text]] -> Text, {{NyseSymbol|MMM}} -> MMM; comments, refs and
// anchors gone (the S&P 500 page puts an editor's comment right after BRK.B).
export function clean(s) {
  return String(s)
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/<ref[^>]*\/>|<ref[^>]*>[\s\S]*?<\/ref>/gi, '')
    .replace(/\{\{\s*anchor\s*\|[^}]*\}\}/gi, '')
    .replace(/\{\{[^|}]*\|([^|}]*)[^}]*\}\}/g, '$1')
    .replace(/\{\{[^}]*\}\}/g, '')
    .replace(/\[\[(?:[^|\]]*\|)?([^\]]*)\]\]/g, '$1')
    .replace(/\[(?:https?:)?\/\/\S+\s+([^\]]*)\]/g, '$1')
    .replace(/'{2,}/g, '')
    .replace(/&amp;/g, '&').replace(/&nbsp;/g, ' ')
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

// Every {| ... |} table: { attrs, header: [names], rows: [[cells]] }. Header cells come from '!' lines ('!!' splits
// several on one line); data cells from '|' lines ('||' splits several on one line, a leading '||' is one marker);
// a line starting with neither continues the cell above.
export function tables(text) {
  const out = [];
  let i = 0;
  while ((i = text.indexOf('{|', i)) !== -1) {
    const end = text.indexOf('\n|}', i);
    if (end === -1) break;
    const lines = text.slice(i, end).split('\n');
    const t = { attrs: lines[0], header: [], rows: [] };
    let row = null;
    for (const line of lines.slice(1)) {
      if (line.startsWith('|-')) { row = null; continue; }
      if (line.startsWith('|+')) continue;
      if (line.startsWith('!')) {
        for (const c of line.slice(1).split('!!')) t.header.push(clean(content(c)));
        continue;
      }
      if (line.startsWith('|')) {
        if (!row) { row = []; t.rows.push(row); }
        const body = line.startsWith('||') ? line.slice(2) : line.slice(1);
        for (const c of body.split('||')) row.push(content(c));
        continue;
      }
      if (row && row.length) row[row.length - 1] += ` ${line}`;
    }
    t.rows = t.rows.map((r) => r.map(clean));
    out.push(t);
    i = end + 3;
  }
  return out;
}
