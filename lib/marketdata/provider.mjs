// The provider slot. A paid data provider (FactSet, Visible Alpha, I/B/E/S, CapIQ, ...) plugs in here as an adapter:
//   PROVIDERS[name] = (deps) => ({ name, dailyPrices?, bars?, quote?, optionExpiries?, optionChain?, splits?, treasury10y?, nasdaqAnalyst?, classification?, members?, hierarchy? })
// Each method takes the same arguments as the front desk's and returns either a COMPLETE answer, { data } in Yahoo's
// shape (see yahoo.mjs), or { cannot: 'unsupported' | 'not_covered' | 'unavailable', detail }. A missing method is
// 'unsupported'; a throw is 'unavailable'. The front desk then falls back to the free source and stamps it.
// treasury10y(series, from) is asked with series 'US10Y' (the 10-year US Treasury yield); answer in Yahoo's chart shape.
// GICS (optional): classification(ticker), members(level, code), hierarchy() answer in gics.mjs's shapes (spec:
// docs/superpowers/specs/2026-11-29-gics-data-layer-design.md §4). The user's overrides are laid on top by the desk.
// Selected by the market_data_provider setting; 'free' = no provider.

export const PROVIDERS = {};   // empty until a real adapter is written
export const CANNOT = ['unsupported', 'not_covered', 'unavailable'];

export function loadProvider(name, registry = PROVIDERS, deps = {}) {
  if (!name || name === 'free') return null;
  const make = registry[name];
  if (!make) {
    throw new Error(`market_data_provider "${name}" is not a known provider (known: ${['free', ...Object.keys(registry)].join(', ')})`);
  }
  return make(deps);
}
