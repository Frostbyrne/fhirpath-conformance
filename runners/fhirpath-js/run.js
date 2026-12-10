// fhirpath.js runner: node run.js cases.jsonl out.jsonl
// One process runs two configurations of the same engine on every case:
//   fhirpath-js          evaluate(resource, expr, {resource, rootResource}, model)              (defaults)
//   fhirpath-js-precise  the same with options.preciseMath = true (decimal-safe arithmetic, opt-in)
// model: fhirpath/fhir-context/r4 or r5, by the case's suite. Input: the case's JSON input (suite/json/...).
// %resource is not set by fhirpath.js unless passed (README "Using the %resource environment variable"), so the runner
// passes the input resource as %resource and %rootResource, as the reference harness does.
// A case with a context: evaluate(resource, context) first (resolveInternalTypes: false, so the node keeps its path
// and type), then evaluate(node, expr, {resource, rootResource}).
// Result items: [type from fhirpath.types(), value from fhirpath.resolveInternalTypes()] (see COMPARE.md).
const fs = require('fs');
const path = require('path');
const fhirpath = require('fhirpath');
const models = { r4: require('fhirpath/fhir-context/r4'), r5: require('fhirpath/fhir-context/r5') };
const VERSION = require('fhirpath/package.json').version;
const ROOT = process.env.REPO_ROOT || path.join(__dirname, '..', '..');
const configs = [
  { name: 'fhirpath-js', opts: {} },
  { name: 'fhirpath-js-precise', opts: { preciseMath: true } },
];

function render(raw) {
  const types = fhirpath.types(raw);
  return raw.map((item, i) => {
    let type = types[i] || null;
    const res = fhirpath.resolveInternalTypes([item]);
    if (res.length === 0) return { type, value: null };  // a primitive with extensions only (no value)
    let v = res[0];
    if (typeof v === 'boolean' || typeof v === 'number' || typeof v === 'bigint') v = String(v);
    else if (typeof v === 'string') { /* dates, times, quantities (FP_Quantity -> "3 'mg'") and strings */ }
    else if (v && typeof v === 'object' && /Quantity|Age|Duration|Distance|Count/.test(type || '')) {
      const u = v.code !== undefined ? v.code : v.unit;
      v = String(v.value) + (u === undefined ? '' : ` '${u}'`);
    } else v = null;  // complex type
    return { type, value: v };
  });
}

const load = (() => { const cache = {}; return (c) => {
  if (!c.inputjson) return null;
  if (!(c.inputjson in cache)) cache[c.inputjson] = fs.readFileSync(path.join(ROOT, c.inputjson), 'utf8');
  return JSON.parse(cache[c.inputjson]);  // a fresh copy per evaluation: fhirpath.js annotates the resource
}; })();

const lines = fs.readFileSync(process.argv[2], 'utf8').split('\n').filter(Boolean);
const outs = configs.map(cf => fs.openSync(process.argv[3].replace(/fhirpath-js-/, cf.name + '-'), 'w'));
for (const line of lines) {
  const c = JSON.parse(line);
  if (c.skip) continue;
  const model = models[c.suite];
  configs.forEach((cf, k) => {
    const r = { id: c.id, engine: `${cf.name}@${VERSION}`, ok: true, result: [], error: null, phase: null };
    const t0 = Date.now();
    let phase = 'load';
    try {
      const res = load(c);
      phase = 'parse';
      fhirpath.parse(c.expression);
      phase = 'eval';
      const env = res ? { resource: res, rootResource: res } : {};
      const opts = Object.assign({ resolveInternalTypes: false }, cf.opts);
      let focus = res === null ? {} : res;
      if (c.context) {
        const f = fhirpath.evaluate(res, c.context, env, model, opts);
        if (f.length !== 1) throw new Error(`context selected ${f.length} items`);
        focus = f[0];
      }
      r.result = render(fhirpath.evaluate(focus, c.expression, env, model, opts));
    } catch (e) {
      r.ok = false; r.phase = phase; r.error = String(e && e.message || e).slice(0, 500);
    }
    r.ms = Date.now() - t0;
    fs.writeSync(outs[k], JSON.stringify(r) + '\n');
  });
}
