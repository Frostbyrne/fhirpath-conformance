TITLE: FHIRPath: set functions inside select()/where() evaluate their argument against the root resource; is()/ofType() misclassify String and Decimal values

Found while running the official FHIRPath test suite (fhir-test-cases `tests-fhir-r4.xml`) across several engines. Version: `@medplum/core@5.2.18`, the latest on npm. The code paths below are the same on `main` (`packages/core/src/fhirpath/functions.ts`, `utils.ts`). The results are the same with and without the R4 StructureDefinitions indexed and do not depend on the process timezone. None of the items below overlaps #11424 (date arithmetic, precision comparisons, non-finite results) or #11740 (quantity units).

### 1. `union` / `combine` / `intersect` / `exclude` / `subsetOf` / `supersetOf` inside `select()`/`where()`/`all()` evaluate `other` against the root resource

```js
// npm i @medplum/core@5.2.18
const { evalFhirPath } = require('@medplum/core');
const patient = { resourceType: 'Patient', name: [
  { use: 'official', given: ['Peter', 'James'] }, { use: 'usual', given: ['Jim'] } ] };
const bp = { resourceType: 'Observation', status: 'final',
  code: { coding: [{ system: 'http://loinc.org', code: '85354-9' }] },
  component: [
    { code: { coding: [{ system: 'http://loinc.org', code: '8480-6' }] }, valueQuantity: { value: 120, code: 'mm[Hg]' } },
    { code: { coding: [{ system: 'http://loinc.org', code: '8462-4' }] }, valueQuantity: { value: 80, code: 'mm[Hg]' } } ] };
for (const [e, r] of [
  ['Patient.name.select(use | given)', patient],
  ['Patient.name.select(use.union(given))', patient],
  ['Patient.name.select(use.union($this.given))', patient],
  ['Patient.name.select(use.union(resourceType))', patient],
  ['Observation.component.select(code.coding.code.combine(valueQuantity.code))', bp],
  ['Observation.component.all(code.coding.code.subsetOf(code.coding.code))', bp],
  ['Observation.component.where(code.coding.code.exclude(code.coding.code).empty()).count()', bp],
]) console.log(e, '=>', JSON.stringify(evalFhirPath(e, r)));
```

| expression | actual | expected |
|---|---|---|
| `Patient.name.select(use \| given)` | `["official","Peter","James","usual","Jim"]` | same (correct) |
| `Patient.name.select(use.union(given))` | `["official","usual"]` | `["official","Peter","James","usual","Jim"]` |
| `Patient.name.select(use.union($this.given))` | `["official","usual"]` | `["official","Peter","James","usual","Jim"]` |
| `Patient.name.select(use.union(resourceType))` | `["official","Patient","usual","Patient"]` | `["official","usual"]` (a HumanName has no `resourceType`) |
| `Observation.component.select(code.coding.code.combine(valueQuantity.code))` | `["8480-6","8462-4"]` | `["8480-6","mm[Hg]","8462-4","mm[Hg]"]` |
| `Observation.component.all(code.coding.code.subsetOf(code.coding.code))` | `[false]` | `[true]` |
| `Observation.component.where(code.coding.code.exclude(code.coding.code).empty()).count()` | `[0]` | `[2]` |

`getRootInput()` walks up to the outermost `$this`, so the argument is evaluated against the resource rather than the current iteration item. In the last two rows the panel's own code (`85354-9`) is compared with each component's code. That is correct at the top level, which is why the existing tests pass. Inside an iteration, the innermost `$this` (the current item) should be the focus. The official tests `testUnion10` (`name.select(use.union($this.given)).count()` = 8) and `testUnion11` (`name.select(use.union(given)).count()` = 8) cover this. Both have been in the suite unchanged since before 2026-09.

Spec: FHIRPath 3.0.0 (and the 3.1.0 ballot), `union()`: "e.g. `name.select(use.union(given))` is the same as `name.select(use | given)`, noting that the union function does not introduce an iteration context, in this example the select introduces the iteration context on the name property." FHIRPath 2.0.0 (N1) §5.4.1: "`a.union(b)` is synonymous with `a | b`". §5 Functions: "`$this` … represent[s] the item from the input collection currently under evaluation".

### 2. `is` / `ofType` / `as` / `type()` misclassify String and Decimal values

```js
for (const e of [
  "'abc' is String", "'abc'.is(System.String)", "('abc' | 1).ofType(String)", "'abc'.as(String)",
  "'2020-01-01'.is(Date)", "'T10:00'.is(Time)",
  "2.5.is(Integer)", "2.5.type().name", "(2.5 | 3).ofType(Integer)",
]) console.log(e, '=>', JSON.stringify(evalFhirPath(e, {})));
```

| expression | actual | expected |
|---|---|---|
| `'abc' is String` / `'abc'.is(System.String)` | `[false]` | `[true]` |
| `('abc' \| 1).ofType(String)` | `[]` | `["abc"]` |
| `'abc'.as(String)` | `[]` | `["abc"]` |
| `'2020-01-01'.is(Date)` | `[true]` | `[false]` (it is a String) |
| `'T10:00'.is(Time)` | `[true]` | `[false]` |
| `2.5.is(Integer)` | `[true]` | `[false]` |
| `2.5.type().name` | `["Integer"]` | `["Decimal"]` |
| `(2.5 \| 3).ofType(Integer)` | `[2.5, 3]` | `[3]` |

The same happens on resource data: an `Observation.valueQuantity.value` of `72.5` gives `.is(Integer)` = `true`, even with the R4 model indexed. In `fhirPathIs()`, `case 'Decimal': case 'Integer': return typeof value === 'number'` doesn't distinguish the two types. There is no `String` case, so the default `typedValue.type === 'String'` never matches literals typed `string`. `Date`/`Time` check the shape of the string rather than its type. `testIntegerLiteralIsNotDecimal` (`1.is(Decimal)`) is already `test.skip` in `fhirpath.test.ts`; the decimal-as-Integer and String cases are not. Official tests: `testIntegerLiteralIsNotDecimal`, `testTypeNames41`–`44`, `testResultTypes23`/`24`/`59`–`62`.

Spec, FHIRPath 2.0.0 §6.3.1 `is`: "this operator returns true if the type of the left operand is the type specified in the second operand, or a subclass thereof. If the input value is not of the type, this operator returns false." §4.1.3: "The Integer type represents whole numbers"; §4.1.4: "The Decimal type represents real values". Same text in 3.0.0 and the 3.1.0 ballot.

Per-test results for Medplum and the other engines: https://github.com/Frostbyrne/fhirpath-conformance (`results/SUMMARY.md`, `results/2026-12-10/details.csv`, run `medplum-r4`).

Found with an independent cross-engine run of the official FHIRPath tests (https://github.com/Frostbyrne/fhirpath-conformance); prepared by an AI system (Claude, Anthropic) and verified by running the snippets above.