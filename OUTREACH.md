# Outreach

Policy: report only divergences that an independent verifier reproduced with a standalone snippet against the latest release, preferring
tests in the stable subset. Before filing, deduplicate against each engine's own skip/ignore lists and its open and closed issues and PRs,
check the venue's AI-contribution policy, file at most one issue per project, and disclose AI authorship. Spec ambiguities and contested
tests are documented on the results page, not filed as bugs.

## Filed (2026-12-10)

| Project | Issue | Covers |
|---|---|---|
| Medplum | https://github.com/medplum/medplum/issues/11750 | Set functions inside select()/where() evaluate their argument against the root resource; is()/ofType() misclassify String and Decimal. Date arithmetic (#11424) and quantity units (#11740) are already filed and were not repeated. |
| fhirpath.js | https://github.com/HL7/fhirpath.js/issues/197 | DateTime + duration computed in the host time zone; Decimal results typed Integer; System.Quantity .unit keeps its quotes |
| fhirpath-py | https://github.com/beda-software/fhirpath-py/issues/123 | **FIXED in 3.0.3 (items 1-4, verified 2026-12-10).** DateTime + calendar duration depends on server TZ; is/as precedence; true.toString() = 'True'; ''.startsWith('') false |
| Firely .NET SDK | https://github.com/FirelyTeam/firely-net-sdk/issues/3791 | Quantity +/- and Time +/- duration throw; DateTime.toDate() keeps the offset |
| octofhir fhirpath-rs | https://github.com/octofhir/fhirpath-rs/issues/204 | **FIXED in 0.5.12 (per maintainer, 2026-12-10).** Quantity ordering uses the display unit; operators and toDate() accept multi-item collections |
| FHIR/fhir-test-cases (suite erratum) | https://github.com/FHIR/fhir-test-cases/issues/361 | `number + quantity` tests contradict the spec's `2 + 2 'cm' // empty`; calendar/UCUM tie-unit test |

Earlier related reports from the UCUM audit (same account): medplum#11740, fhirpath-py#122, org.hl7.fhir.core#2949.

## Not filed: HAPI FHIR (needs a human)

hapifhir/hapi-fhir `AI_POLICY.md` forbids autonomous agents and AI-written issues and comments. The factual note below is for the
repository owner to rewrite in their own words, if they choose to file it.

FACTUAL NOTE FOR A HUMAN TO REWRITE IN THEIR OWN WORDS. HAPI's AI_POLICY.md forbids AI-written issues and comments and forbids autonomous agents. Do not paste this text. If you include any of it, put it in a `>` quote block, disclose it as AI-generated, and add your own commentary.

Setup checked (2026-12-10). HAPI 9.0.0 is the latest release on Maven Central; its BOM pins org.hl7.fhir.core 6.10.3, and master pins 6.10.4. I used the public API only: `FhirContext.forR4Cached().newFhirPath().evaluate(resource, expr, IBase.class)` and the same with forR5Cached. Resources were inline, with no context variables, so harness artifacts are ruled out. I re-ran with core forced to 6.10.4, 7.0.0, 7.0.1, 7.0.2, 7.0.5, 7.0.8, 7.0.9 and 7.0.10.

1) HAPI-side bug, not fixed by any core version:
Equality and equivalence on Quantity values throw, even when the units are identical.
- `1 'mg' = 1 'mg'` throws UnsupportedOperationException HAPI-0274 (R4) or HAPI-0216 (R5).
- The same happens for `1 day = 1 day`, `1 'mg' ~ 1 'mg'`, and `Observation.value = 185 'kg'` on an Observation whose valueQuantity is 185 kg (UCUM).
- `Observation.value > 100 'kg'` also throws on core 6.10.x. `5 'mg' > 1 'mg'` returns true.
- Stack: HapiWorkerContext.getUcumService() (r4 line 374, r5 line 307) is called from FHIRPathEngine.qtyEqual, qtyEquivalent, opGreater and opLessThan.
- Cause: core's qtyEqual (r4, 6.10.3) does `if (worker.getUcumService() != null) { ...canonical compare... }` and otherwise falls back to comparing values that have the same code. HAPI's worker context throws instead of returning null, so the fallback is never reached.
- Possible fixes: return null, or supply `new UcumEssenceService(...)`; org.fhir:ucum is already required on the classpath by FhirPathR4.
- Spec, FHIRPath N1 6.1.1 Quantity Equality: "Implementations are not required to fully support operations on units, but they must at least respect units, recognizing when units differ."
- I found no existing HAPI issue or PR. Searched: ucum, UcumService, HAPI-0274, and fhirpath titles, open and closed. Open PR #8981 does not touch getUcumService.

2) Core FHIRPath bugs that HAPI inherits. These are fixed upstream but need a core bump to at least 7.0.10; PR #8981 currently targets 7.0.9.
- `100 = 1.0` returns true (also `10 = 1.0` and `200 = 2.0`). Fixed in core 7.0.2, so 7.0.9 would fix it.
- `(1 + 2) is Integer` returns false and `(1 + 2) is integer` returns true. Fixed only in 7.0.10.
- `-1 + 2 = 1` returns false, and `-1 + 2 = 1 and true` throws. Fixed only in 7.0.10.
- `name[0].given = 'Peter' | 'James'` returns the given strings rather than true. Fixed only in 7.0.10.
- `{}.join(',')` returns one empty string instead of empty. Fixed by 7.0.10.
- The 7.0.10 release notes also add `setLegacyFunctionArgumentFocus(true)` specifically "for users that depend on it (HAPI)" for the R4 engine.
- With HAPI 9.0.0 plus core 7.0.10, the R5 newFhirPath() fails at construction with HAPI-2861 (HapiWorkerContext.getDefinitionsVersion). PR #8981 changes that method to return 0.

Spec references for item 2: N1 6.8 precedence ("#03 unary + and -", "#05 +, -", "#07 |", "#09 ="); N1 6.1.1 ("Decimal : values must be equal, trailing zeroes after the decimal are ignored"); 3.0.0-ballot join(): "If the input is empty, the result is empty."

Matrix: https://github.com/Frostbyrne/fhirpath-conformance (run 2026-12-10, hapi-r4/hapi-r5 9.0.0 with core 6.10.3). Stable-subset HAPI failures other than the semantic-check rows (HAPI's IFhirPath has no static check) are almost all item 1.
| 2026-12-10 | octofhir/fhirpath-rs#204 FIXED: all five cases in octofhir-fhirpath 0.5.12 (UCUM-code ordering, multi-item operands rejected, and others), with regression tests; closed | fixed upstream |
| 2026-12-10 | HL7/fhirpath.js#197: acknowledged by NLM maintainer (yuriy-sedinkin), will look into it | acknowledged |

## Status log

| Date | Thread | Status |
|---|---|---|
| 2026-12-10 | octofhir/fhirpath-rs#204 | Closed; maintainer reports all five cases fixed in 0.5.12; thank-you posted |
| 2026-12-10 | HL7/fhirpath.js#197 | Maintainer acknowledged (will look into it) |
| 2026-12-10 | FirelyTeam/firely-net-sdk#3791 | A contributor (sham-2510) reproduced all three on develop and plans a fix |
| 2026-12-10 | beda-software/fhirpath-py#123 | Closed; items 1-4 fixed in 3.0.3. Verified on 3.0.3 under TZ=UTC and America/New_York; thank-you posted |
| 2026-12-14 | HL7/fhirpath.js#197 | Spec clarification raised: plynchnlm notes the .NET and Java engines don't support `(3 'mg').unit` either; filed HL7 Jira FHIR-60201 and a Zulip thread (#fhirpath, "(3 'mg').unit"). Short thank-you posted |
| 2026-12-14 | medplum/medplum#11750 | sharmis-tp is taking the fix; no reply needed |
