// The Nasdaq supplier (Zacks estimates and ratings), moved from model-consensus/scripts/fetch.mjs unchanged.
// Nasdaq spells share classes with a dot (BRK.B), so the ticker is passed as given.
const UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36';

export function nasdaqSupplier(fetchImpl = (...a) => globalThis.fetch(...a)) {
  return {
    async nasdaqAnalyst(t, what) {
      const r = await fetchImpl(`https://api.nasdaq.com/api/analyst/${t}/${what}`,
        { headers: { 'User-Agent': UA, Accept: 'application/json' } });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const j = await r.json();
      if (!j.data) throw new Error(JSON.stringify(j.status || j).slice(0, 200));
      return j.data;
    },
  };
}
