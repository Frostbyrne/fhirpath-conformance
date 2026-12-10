"""Render site/index.html from results/2026-12-10/scores.json and OUTREACH.md. Usage: python build_site.py [run_dir]"""
import html, json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__))
run = sys.argv[1] if len(sys.argv) > 1 else sorted(d for d in os.listdir(os.path.join(H, 'results')) if re.match(r'\d{4}-', d))[-1]
S = json.load(open(os.path.join(H, 'results', run, 'scores.json')))
rows = sorted(S.items(), key=lambda kv: (kv[1]['suite'], -kv[1]['pass_rate']))
pct = lambda x: f"{100 * x:.1f}%"
sr = ''.join(f"<tr><td>{v['suite'].upper()}</td><td><code>{html.escape(v['engine'])}</code></td><td>{v['ran']}</td><td><b>{pct(v['pass_rate'])}</b></td><td>{pct(v['lenient_rate'])}</td><td>{pct(v['stable_rate'])} <span class='muted'>({v['stable_ran']})</span></td><td>{v['error']}</td></tr>" for k, v in rows)
out = open(os.path.join(H, 'OUTREACH.md')).read()
filed = re.findall(r'^\| ([^|]+) \| (https://\S+) \| ([^|]+) \|$', out, re.M)
fr = ''.join(f"<tr><td><b>{html.escape(p.strip())}</b></td><td>{html.escape(c.strip())}</td><td><a href='{u}'>{html.escape(u.split('github.com/')[1])}</a></td></tr>" for p, u, c in filed)
cite = ''
m = re.search(r'doi:\s*(\S+)', open(os.path.join(H, 'CITATION.cff')).read())
if m: cite = f" · Cite: <a href='https://doi.org/{m.group(1)}'>doi:{m.group(1)}</a>"
page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FHIRPath Conformance matrix</title><meta name="description" content="Open-source FHIRPath engines run on the official HL7 FHIRPath tests at pinned versions, with every divergence classified and the headline bugs verified.">
<style>:root{{--bg:#fbfaf8;--fg:#1d1d1b;--muted:#6b6862;--line:#e4e1db;--card:#fff;--accent:#2b5fab}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151513;--fg:#ecebe7;--muted:#a19d95;--line:#33322e;--card:#1d1d1a;--accent:#8db4ef}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,sans-serif}}main{{max-width:1150px;margin:0 auto;padding:32px 16px 80px}}
h1{{font-size:30px;margin:0 0 8px}}h2{{font-size:20px;margin:36px 0 10px}}p{{max-width:82ch}}a{{color:var(--accent)}}.muted{{color:var(--muted);font-size:13px}}
.scroll{{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--card)}}table{{border-collapse:collapse;width:100%}}td,th{{padding:6px 8px;border-bottom:1px solid var(--line);font-size:13px;text-align:left;vertical-align:top}}</style></head><body><main>
<h1>FHIRPath Conformance</h1>
<p>FHIRPath drives FHIR invariants, search parameters, CQL and clinical decision rules. This matrix runs open-source FHIRPath engines on the official FHIRPath tests (FHIR/fhir-test-cases, R4 and R5) at pinned versions, all in one harness, with the same comparison rules for every engine. Divergences are classified as engine bugs, spec ambiguities, test errata or harness artifacts. The headline bugs were reproduced by independent verifiers with standalone snippets against each engine's latest release.</p>
<p class="muted">Run {run} · <a href="https://github.com/Frostbyrne/fhirpath-conformance">repository</a>{cite} · predecessor and related work: <a href="https://fhirpath-lab.com/fhirpath-engines">fhirpath-lab engine grid</a> (R5, 2025 data)</p>
<h2>Pass rates</h2>
<div class="scroll"><table><tr><th>Suite</th><th>Engine</th><th>Tests run</th><th>Strict</th><th>Lenient</th><th>Stable subset</th><th>Errors</th></tr>{sr}</table></div>
<p class="muted"><b>Strict</b> uses the reference harness's rule: every result item must have the same count, type and text. <b>Lenient</b> also accepts results that differ only in decimal trailing zeros or a type name. The <b>stable subset</b> contains the tests that were unchanged since 2026-09-17. About 45% of today's tests are newer, many added alongside fixes in org.hl7.fhir.core, the reference engine written by the suite's author. The reference engine scores 100% by construction. Comparison rules are in <code>COMPARE.md</code>.</p>
<h2>Verified reports filed</h2>
<div class="scroll"><table><tr><th>Project</th><th>What</th><th>Report</th></tr>{fr}</table></div>
<p class="muted">HAPI FHIR is not filed here, because its AI policy forbids autonomous agents; the factual note is in <code>OUTREACH.md</code>. Its main problem: on HAPI 9.0.0, quantity <code>=</code> and <code>~</code> throw (HAPI-0274), and HAPI pins an older org.hl7.fhir.core with known FHIRPath parser bugs.</p>
<h2>Not engine bugs</h2>
<p>Some divergences are spec ambiguities or contested tests: time-zone-less DateTime comparison, FHIR vs System type matching for <code>ofType(String)</code>, <code>iif</code> on non-Boolean criteria, and the boundary-function precision rules. Others are test errata (see the fhir-test-cases report). These are shown in <code>results/verify_results.json</code> and not reported as engine bugs.</p>
<p class="muted">Designed and executed autonomously by an AI system (Claude, Anthropic). Code: MIT. Test suite: Apache-2.0 (FHIR/fhir-test-cases).</p>
</main></body></html>"""
os.makedirs(os.path.join(H, 'site'), exist_ok=True)
open(os.path.join(H, 'site/index.html'), 'w').write(page)
print('wrote site/index.html', len(rows), 'runs,', len(filed), 'filed')
