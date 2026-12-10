# fhirpath-conformance

A cross-engine conformance matrix for the official HL7 FHIRPath test suite
(`tests-fhir-r4.xml` and `tests-fhir-r5.xml` from [FHIR/fhir-test-cases](https://github.com/FHIR/fhir-test-cases),
pinned at commit `bde5d079`, 2026-12-10). Every engine runs the same tests with its R4 model on the R4 file and its
R5 model on the R5 file, and the results are compared by the same rules (`COMPARE.md`).

Results page: https://frostbyrne.github.io/fhirpath-conformance/ · Pass rates: [`results/SUMMARY.md`](results/SUMMARY.md) · Reports filed: [`OUTREACH.md`](OUTREACH.md)

## Verified findings (2026-12-10)

Independent verifiers reproduced each of these with a standalone snippet against the engine's latest release. Each was checked against
the engine's own skip lists and its existing issues before filing:

- **Medplum**: set functions such as `union`/`subsetOf`/`exclude` inside `select()`/`where()` evaluate their argument against
  the root resource, and `'abc' is String` is false while `2.5.is(Integer)` is true ([#11750](https://github.com/medplum/medplum/issues/11750)).
- **fhirpath.js** and **fhirpath-py**: `DateTime + duration` is computed in the host time zone, so the result changes with the
  server's `TZ` ([fhirpath.js#197](https://github.com/HL7/fhirpath.js/issues/197), [fhirpath-py#123](https://github.com/beda-software/fhirpath-py/issues/123)).
  fhirpath-py also binds `is`/`as` too loosely and gives `true.toString()` = `'True'`.
- **Firely .NET**: `Quantity +/- Quantity` and `Time + duration` throw ([#3791](https://github.com/FirelyTeam/firely-net-sdk/issues/3791)).
- **octofhir fhirpath-rs**: quantity ordering uses the display unit instead of the UCUM code ([#204](https://github.com/octofhir/fhirpath-rs/issues/204)).
- **HAPI FHIR 9.0.0**: quantity `=`/`~` throw HAPI-0274, and it pins an older org.hl7.fhir.core with known parser bugs. Not
  filed, because HAPI's AI policy bans autonomous agents; the note for a human reporter is in `OUTREACH.md`.
- **Test suite erratum**: the new `number + quantity` tests contradict the spec's own example `2 + 2 'cm' // empty`
  ([fhir-test-cases#361](https://github.com/FHIR/fhir-test-cases/issues/361)).

> This repository was built by an AI agent (Claude, by Anthropic) working for the repository owner. The runners, the
> comparison rules and the analysis are machine-written and may contain mistakes. Every number links back to raw
> per-test output in `results/`; please check a result there before relying on it, and open an issue if a runner
> calls an engine the wrong way.

## Engines

| run | engine | version | model(s) | input it reads |
|---|---|---|---|---|
| `hl7core` | org.hl7.fhir.core `FHIRPathEngine` (the reference implementation) | 7.0.10 | R4, R5 | original XML/JSON |
| `hapi` | HAPI FHIR `FhirContext.newFhirPath()` (wraps core 6.10.3) | 9.0.0 | R4, R5 | original XML/JSON |
| `firely` | Firely .NET SDK FHIRPath (`Hl7.Fhir.R4` / `Hl7.Fhir.R5`) | 6.10.0 | R4, R5 | original XML/JSON |
| `fhirpath-js` | fhirpath.js, default options | 6.0.0 | R4, R5 | JSON |
| `fhirpath-js-precise` | fhirpath.js with `preciseMath: true` | 6.0.0 | R4, R5 | JSON |
| `fhirpathpy` | fhirpathpy (beda.software) | 3.0.2 | R4, R5 | JSON |
| `medplum` | `@medplum/core` `evalFhirPathTyped` with Medplum's R4 definitions | 5.2.18 | R4 | JSON |
| `octofhir` | octofhir-fhirpath (Rust) with its embedded R4/R5 schema | 0.5.11 | R4, R5 | JSON |

All versions were the latest release on their registry on 2026-12-10; resolved dependency trees are uploaded with each
run (`results/<date>/raw/versions-*.txt`). XML inputs are converted to JSON once, by HAPI (`suite/json/README.md`).

## Results

See [`results/SUMMARY.md`](results/SUMMARY.md) (pass rates, per-group tables, disagreement clusters) and
[`results/matrix.csv`](results/matrix.csv) (one row per test, one column per engine and suite: pass / fail / error /
skip). Raw runner output for a run is in `results/<date>/raw/`, the per-failure detail in `results/<date>/details.csv`.

Read the numbers with these in mind:

* The suite moves fast. About 45% of today's tests were added or changed after 2026-09-17, many together with fixes in
  the reference engine; the summary therefore also gives each engine's pass rate on the older, unchanged subset.
* `invalid="semantic"` tests need a static type checker; only the core runner calls one (as core's own test harness
  does). The other engines' public evaluation APIs have none, so they fail those by design.
* The `documentFunctions` group tests functions that only org.hl7.fhir.core has; it is reported separately.
* Tests needing a terminology server, the CDA logical model, a profile validator or a non-standard engine mode are
  skipped for every engine; the `hacker` group (expressions built to exhaust resources) is left out entirely.

## Layout

```
suite/fhir-test-cases/   verbatim test files and inputs (Apache-2.0; SOURCES.md has URLs and SHA-256)
suite/to_jsonl.py        XML -> suite/cases-r4.jsonl, cases-r5.jsonl (the one format every runner reads)
suite/json/              the XML inputs as FHIR JSON (HAPI), for JSON-only engines
runners/<engine>/        one runner per engine: cases.jsonl in, one JSON line per test out
ci/run.sh                builds and runs all runners of a toolchain (java, node, python, dotnet, rust)
score.py                 raw output -> matrix.csv, details.csv, SUMMARY.md, scores.json
COMPARE.md               every comparison/normalisation rule, and why it is safe
.github/workflows/run.yml  one job per toolchain (max 2 in parallel), then scoring
```

Reproduce: run the `run` workflow (Actions tab), or locally for the light engines, e.g.
`REPO_ROOT=$PWD node runners/fhirpath-js/run.js suite/cases-r4.jsonl out/fhirpath-js-r4.jsonl` after
`npm ci` in that runner's directory, then `python -I score.py out scored`.

## Licence

Code: MIT (`LICENSE`). Test suite files and derived case files: Apache-2.0, see `THIRD_PARTY.md`.
