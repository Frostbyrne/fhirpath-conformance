// Medplum (@medplum/core) FHIRPath runner: node run.js cases.jsonl out.jsonl   (R4 suite only: Medplum is an R4 server)
// Set up as Medplum's own server and tests set it up: the R4 StructureDefinitions from @medplum/definitions
// (profiles-types.json, profiles-resources.json) are indexed first, so the engine knows element types (choice types,
// primitive types). Evaluation: evalFhirPathTyped(expr, [toTypedValue(resource)], variables) with %resource,
// %rootResource set to the input resource and %context to the focus (Medplum sets these itself only inside its validator).
// A case with a context: the context is evaluated first and the expression is evaluated on its single result.
// Result items: {type, value} from Medplum's TypedValue (see COMPARE.md).
const fs = require('fs');
const path = require('path');
const m = require('@medplum/core');
const { readJson } = require('@medplum/definitions');
const ROOT = process.env.REPO_ROOT || path.join(__dirname, '..', '..');
const VERSION = JSON.parse(fs.readFileSync(path.join(path.dirname(require.resolve('@medplum/core')), '..', '..', 'package.json'), 'utf8')).version;
for (const f of ['fhir/r4/profiles-types.json', 'fhir/r4/profiles-resources.json']) m.indexStructureDefinitionBundle(readJson(f));

function render(out) {
  return out.map((tv) => {
    const type = tv.type ?? null;
    let v = tv.value;
    if (v === undefined || v === null) v = null;
    else if (typeof v === 'boolean' || typeof v === 'number' || typeof v === 'bigint') v = String(v);
    else if (typeof v === 'string') { /* strings, dates, times */ }
    else if (typeof v === 'object' && /Quantity|Age|Duration|Distance|Count/.test(type || '')) {
      const u = v.code !== undefined ? v.code : v.unit;
      v = String(v.value) + (u === undefined ? '' : ` '${u}'`);
    } else v = null;  // complex type
    return { type, value: v };
  });
}

const cache = {};
const lines = fs.readFileSync(process.argv[2], 'utf8').split('\n').filter(Boolean);
const out = fs.openSync(process.argv[3], 'w');
for (const line of lines) {
  const c = JSON.parse(line);
  if (c.skip) continue;
  const r = { id: c.id, engine: `medplum-core@${VERSION}`, ok: true, result: [], error: null, phase: null };
  const t0 = Date.now();
  let phase = 'load';
  try {
    let res = null;
    if (c.inputjson) {
      if (!(c.inputjson in cache)) cache[c.inputjson] = fs.readFileSync(path.join(ROOT, c.inputjson), 'utf8');
      res = JSON.parse(cache[c.inputjson]);
    }
    phase = 'parse';
    m.parseFhirPath(c.expression);
    phase = 'eval';
    const tv = res ? m.toTypedValue(res) : null;
    const vars = tv ? { '%resource': tv, '%rootResource': tv, '%context': tv } : {};
    let focus = tv ? [tv] : [];
    if (c.context) {
      focus = m.evalFhirPathTyped(c.context, focus, vars);
      if (focus.length !== 1) throw new Error(`context selected ${focus.length} items`);
      vars['%context'] = focus[0];
    }
    r.result = render(m.evalFhirPathTyped(c.expression, focus, vars));
  } catch (e) {
    r.ok = false; r.phase = phase; r.error = String(e && e.message || e).slice(0, 500);
  }
  r.ms = Date.now() - t0;
  fs.writeSync(out, JSON.stringify(r) + '\n');
}
