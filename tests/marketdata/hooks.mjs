// Module resolve hook: the bare 'yahoo-finance2' import in a fetch script becomes the recorder (MD_MODE=record, wrapping
// the real package resolved from the script, or from MD_YF_FROM) or the replayer (MD_MODE=replay; no install needed).
// Works under both module.registerHooks (next is synchronous; Node 22.15+) and module.register (next returns a promise).
import { pathToFileURL } from 'node:url';

export function resolve(specifier, context, next) {
  if (specifier !== 'yahoo-finance2') return next(specifier, context);
  if (process.env.MD_MODE === 'replay') return { url: new URL('./yf-replay.mjs', import.meta.url).href, shortCircuit: true };
  const ctx = process.env.MD_YF_FROM ? { ...context, parentURL: pathToFileURL(`${process.env.MD_YF_FROM}/x.mjs`).href } : context;
  const wrap = (real) => ({ url: `${new URL('./yf-record.mjs', import.meta.url).href}?real=${encodeURIComponent(real.url)}`, shortCircuit: true });
  const real = next(specifier, ctx);
  return typeof real?.then === 'function' ? real.then(wrap) : wrap(real);
}
