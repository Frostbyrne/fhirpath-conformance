# How results are compared

Everything here is implemented in `score.py`; this file explains each rule and why it cannot hide a real difference.
The baseline is the rule of the reference harness that ships with the suite's maintainer, org.hl7.fhir.core's
`FHIRPathTests.java`: the result must have as many items as there are `<output>` elements, and each item must have the
output's type (when given) and the output's text (when given), in order unless the test says `ordered="false"`.

## What each runner reports

Every runner writes one JSON line per test: `{id, engine, ok, result: [{type, value}], error, phase, ms}`.

* `ok=false` means the engine raised an error; `phase` says where (`parse`, `check` = a static check before
  evaluation, `eval`, `load` = the input could not be read, `timeout`).
* `type` is the engine's own name for the item's type, taken from the engine's own type API (core/HAPI: `fhirType()`;
  Firely: `ITypedElement.InstanceType`; fhirpath.js: `fhirpath.types()`; fhirpathpy: `TypeInfo.from_value()`; Medplum:
  `TypedValue.type`; octofhir: the value's `TypeInfo`). Runners do not invent types.
* `value` is the engine's own text for the item: the primitive's string form (`primitiveValue()`, `P.Any.Convert(..)
  .ToString()`, `resolveInternalTypes()`, ...). For a Quantity the runner writes `<value> '<unit>'`, taking the value's
  text as the engine gives it and the UCUM code if there is one, else the unit (the suite writes quantities this way).
  For other complex types `value` is null (no test has a value for one).
* Decimals keep the engine's text: a runner never reformats a number. Where an engine reads JSON, the runner uses the
  engine's documented lossless path when there is one (octofhir: `Collection::from_json_str`; fhirpathpy:
  `json.loads(parse_float=Decimal)`, since fhirpathpy computes in `Decimal`); fhirpath.js and Medplum take a parsed
  JavaScript object, so their inputs go through `JSON.parse` like any caller's would.

## Normalisations (all of them)

1. **Date/time literal prefix.** The suite writes date, dateTime and time outputs as FHIRPath literals (`@2014-01-01`,
   `@T10:30:00`); engines return the value without the literal syntax. The expected text loses its leading `@` (or
   `@T` for a time), and an engine's time text loses a leading `T` if it has one. Nothing else about dates and times is
   touched: precision, milliseconds, and the timezone offset must match exactly (`2014-01-01T08:05:00.000+08:00` is not
   `2014-01-01T00:05:00.000Z`).
2. **Type names.** `System.String`, `FHIR.string` and `string` are the same name for this comparison: the namespace
   is dropped and names are compared case-insensitively. So `System.Boolean` matches `boolean`, but `string` does not
   match `code` or `id` (that is counted, see "type-only" below).
3. **Untyped expected outputs** (some R4 tests have `<output>` without `type`): no type check, and the value is read
   with the engine's type for rule 1 and for the precision rule below.
4. **Booleans** `True`/`False`/`TRUE`/`FALSE` are lower-cased when the type is boolean (no engine needed this in
   practice; it is there for safety).
5. **Predicate tests** (`predicate="true"`): the result is turned into one Boolean as the reference harness does
   (`FHIRPathEngine.convertToBoolean`: one Boolean -> its value; otherwise empty -> false, non-empty -> true).
6. **Unordered tests** (`ordered="false"`): each expected item is matched to a distinct result item.

## What is not normalised, but reported separately

The headline number is *strict*. The summary also gives a *lenient* rate that additionally accepts results whose only
differences are:

* **precision-only**: a decimal (or a quantity's value) that is numerically equal but written with different trailing
  zeros or exponent (`1.5875` vs `1.58750000`). The suite tests precision on purpose (e.g. `lowBoundary()`), so strict
  counts these as failures.
* **type-only**: the value is right but the type name differs (e.g. `string` where the suite says `id`). In the R4
  model `Resource.id` is a `System.String` in the StructureDefinitions, so engines that follow the R4 definitions
  literally report `string`; the suite (written against R5) says `id`.

## Errors and invalid tests

* A test with `invalid="syntax" | "semantic" | "execution"` passes if the engine raises *any* error. The phase is not
  required to match (most engines have no separate static check, so a semantic error can only appear at evaluation).
  A timeout is counted as an error, not a pass.
* A test without `invalid` where the engine raises an error is `error` (not `fail`) in the matrix.
* `semantic` tests are about static type checking (`FHIRPathEngine.check`). Only the core runners call a static check
  (as `FHIRPathTests.java` does); HAPI's `IFhirPath`, fhirpath.js, fhirpathpy, Medplum and Firely have no static check in
  their public evaluation API, so they fail most of these by design. SUMMARY.md lists them as one cluster.

## Suite-level skips (no engine is run, `skip` in the case file)

| reason | tests |
|---|---|
| `mode="tx"`: needs a terminology server (`%terminologies`) | r5: 3 |
| `mode="cda"`: needs the CDA logical model packages | r5: 3 |
| `mode="lenient/polymorphics"`: a core-engine option, not FHIRPath | r5: 2 |
| `conformsTo()`: needs a profile validation service (the reference harness stubs it) | r4: 3, r5: 3 |
| the `hacker` group: written to exhaust memory or never finish | not converted at all |

The `documentFunctions` group (`mode="custom"`, 136-142 tests) tests functions of org.hl7.fhir.core only. It is run on
every engine but kept out of the headline rates and reported in its own column.

## Environment

* `TZ=UTC` for every runner. Engines that convert date/times to the local timezone (e.g. when adding a duration) give
  UTC results; the suite expects the input's offset to be kept, so those fail in any timezone except the input's.
* Per-test time limit 20 s (Java: a worker thread per test; .NET: a task; Python: a worker process with a 2 GB
  address-space limit that is killed on timeout; Rust: a tokio timeout; Node: none needed in practice, the slowest test
  took 22 ms).

## Runner set-up, and how each was checked

Each runner sets its engine up the way the engine's own test harness or documentation does; the header comment of each
runner says exactly how. Checks done before recording failures:

* **hl7core**: mirrors `FHIRPathTests.java` (core's own runner for this suite): context from the `hl7.fhir.r4.core`
  4.0.1 / `hl7.fhir.r5.core` 5.0.0 package with UCUM, the static check before evaluation (honouring
  `skipStaticCheck`), the element model for `mode="element"`, and (R4) `setDoNotEnforceAsSingletonRule(false)` as that
  harness sets it. It passes 99.9% of both suites, which checks the comparison rules too. Two runner differences from
  the harness: no terminology functions are registered (so `entryIn()`/`resourcesIn()` with a value set find nothing),
  and `SimpleWorkerContextBuilder.fromPackage()` is not used (in 7.0.10 it fails with "Duplicate Resource
  http://hl7.org/fhir/spdx-license"; the runner loads the package into an empty context instead).
* **hapi**: HAPI's public `IFhirPath` API only, as an application would use it. Needs `org.fhir:ucum` and
  `hapi-fhir-validation(-resources-r4/r5)` on the classpath to start. HAPI's worker context has no UCUM service
  (`HapiWorkerContext.getUcumService()` throws `HAPI-0274`), so every UCUM operation fails; that is how HAPI ships.
  For the 38 tests with a `context`, `%resource` is not available (IFhirPath cannot pass it): 3 tests are affected.
* **firely**: mirrors the SDK's own spec-suite test at tag v6.10.0. Check: every test in the SDK's own copy of the R4
  suite that the SDK expects to pass (i.e. not in its `IGNORE_TESTCASES` list) passes here; all Firely failures are
  either in its own known-failure list or in tests added to the suite since its copy was taken.
* **fhirpath-js**: `%resource`/`%rootResource` passed in `envVars` (fhirpath.js does not set `%resource` itself);
  `context` tests evaluate the context with `resolveInternalTypes: false` and evaluate on the resulting node. Run twice:
  defaults, and `preciseMath: true`. `%sct`/`%loinc`/`%vs-*` are not passed (the FHIR spec defines them), so the 3
  `testVariables` tests fail on them.
* **fhirpathpy**: resources read with `Decimal` numbers; `%resource`/`%rootResource` passed; each test in a worker
  process with a 2 GB address-space limit. On `1e999999999`, `Parameters.parameter[2].value ~ 1` runs out of that
  memory (without the limit it kept growing on a development machine until it was stopped), and
  `testLargeExponentDateAdd` does not finish in 20 s; both are recorded as errors.
* **medplum**: Medplum's R4 StructureDefinitions indexed first (without them Medplum does not know element types);
  `%resource`, `%rootResource`, `%context` passed as typed values. Medplum is an R4 system; it is not run on R5.
* **octofhir**: as the crate's own official-suite runner (`fhirpath-dev-tools` test-runner at v0.5.11), minus the
  terminology provider; input through the documented lossless `Collection::from_json_str` (which rejects the
  `1e999999999` file: those tests are `load` errors); `%resource`/`%rootResource` set for `context` tests.
