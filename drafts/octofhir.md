TITLE: Quantity ordering compares the display unit instead of the UCUM code; operators and toDate() accept multi-item collections

**fhirpath-rs version:** octofhir-fhirpath 0.5.11 (the latest release; `main` has no evaluator changes since v0.5.11). Model: `octofhir_fhirschema::EmbeddedSchemaProvider` 0.3.43. Results are the same for R4 and R5.
**Rust:** 1.97.1 (the build needed `--ignore-rust-version` because the crate declares 1.98). **OS:** Linux x86_64.

Each case below was reproduced with a small standalone program that follows the README: `FhirPathEngine::new(Arc::new(create_function_registry()), provider)`, then the input is read with `Collection::from_json_str` and evaluated with `engine.evaluate(expr, &EvaluationContext::new(input, provider, None, None, None))`.

### 1. `<`, `>`, `<=`, `>=` on a FHIR Quantity use `unit` (the display text) instead of `code`

Input:
```json
{"resourceType":"Observation","status":"final","code":{"text":"systolic"},
 "valueQuantity":{"value":150,"unit":"mmHg","system":"http://unitsofmeasure.org","code":"mm[Hg]"}}
```
| expression | expected | actual |
|---|---|---|
| `Observation.value > 140 'mm[Hg]'` | `true` | `{}` |
| `Observation.value >= 140 'mm[Hg]'` | `true` | `{}` |
| `Observation.value < 90 'mm[Hg]'` | `false` | `{}` |
| `Observation.value.where($this > 140 'mm[Hg]').exists()` | `true` | `false` |
| `Observation.value = 150 'mm[Hg]'` | `true` | `true` (equality is correct) |

What changes the result is only the `unit` display text:
- `{"value":84,"unit":"kilograms","code":"kg"}` gives `> 80 'kg'` → `{}`.
- With `"unit":"kg","code":"Cel"`, `> 38 'Cel'` → `{}`. With no `unit` element at all, it → `true`.
- If `unit` is the same as `code` (for example `"[lb_av]"`), all the comparisons work.

The ordering operators (`less_than_operator.rs` and the others) pass the Quantity's `unit` field to `quantity_utils::compare_quantities`. Equality goes through the `*_with_codes` path instead. #183 fixed `.code`/`.system` navigation, but this comparison path was not part of that change.

Spec: FHIR R4/R5 "Use of FHIR Quantity" says: "The Mapping from FHIR Quantity to FHIRPath System.Quantity can only be applied if the FHIR Quantity has a UCUM code - i.e. a system of http://unitsofmeasure.org, and a code is present." FHIRPath (N1 and 3.0.0) says: "When comparing quantities, the dimensions of each quantity must be the same, but not necessarily the unit."

Many vital-signs resources have this shape (`unit: "mmHg"`, `code: "mm[Hg]"`; `lbs`/`[lb_av]`). For them, threshold checks return empty, and `where()` filters drop the matching observations.

### 2. Arithmetic and comparison operators use the first item of a multi-item operand instead of raising an error

| expression | expected | actual |
|---|---|---|
| `(1 \| 2) + 1` | error | `2` |
| `(@2015-01-01 \| @2016-01-01) + 1 year` | error | `@2016-01-01` |
| `(@2016-01-01 \| @2015-01-01) < @2015-06-01` | error | `false` |
| `(@2015-01-01 \| @2016-01-01) < @2015-06-01` | error | `true` |
| `(3 \| 1) > 2` / `(1 \| 3) > 2` | error | `true` / `false` |

As the last rows show, the answer depends on the order of the items. By contrast, `('a' | 'b') & 'c'` already raises an error. The code comment in `less_than_operator.rs` is "For comparison, we compare the first elements".

Spec (N1 and 3.0.0, Comparison): "Both arguments must be collections with single values, and the evaluator will throw an error if either collection has more than one item." Math: "The math operators require each operand to be a single item." Singleton evaluation: "... ELSE The evaluation will end and signal an error to the calling environment".

### 3. `toDate()`, `toDateTime()` and `toTime()` return empty for multiple items instead of an error

| expression | expected | actual |
|---|---|---|
| `('2015' \| '2016').toDate()` | error | `{}` |
| `('2015' \| '2016').toDateTime()` | error | `{}` |
| `('10:00' \| '11:00').toTime()` | error | `{}` |

`toInteger()`, `toDecimal()`, `toString()`, `toBoolean()` and `convertsToDate()` already raise "can only be called on a single item". It looks like these three functions were not included in the 0.5.8 change "conversions refuse several items".

Spec (N1 toDate(), and the same sentence in 3.0.0): "If the input collection contains multiple items, the evaluation of the expression will end and signal an error to the calling environment."

### 4. Integer conversion accepts values outside the 32-bit range

| expression | expected | actual |
|---|---|---|
| `'-9999999999'.convertsToInteger()` | `false` | `true` |
| `'2147483648'.toInteger()` | `{}` | `2147483648` |

Arithmetic already applies the 32-bit range (`2147483647 + 1` → `{}`, and `'2147483648'.toInteger() + 0` → `{}`), so the conversion functions disagree with the arithmetic.

Spec (N1, 3.0.0 and 3.1.0-ballot): "The Integer type represents whole numbers in the range -2^31 to 2^31-1."

### 5. `repeat()` drops projected items that are equal to input items

| expression | expected | actual |
|---|---|---|
| `(1 \| 2).repeat($this)` | `1, 2` | `{}` |
| `(1 \| 2).repeat(iif($this < 3, $this + 1, {}))` | `2, 3` | `1, 2, 3` |

Spec (3.0.0): "add items to the output collection only if they are not already in the output collection ... adding all items in the input collection to an input queue, then for each item in the input queue evaluate the repeat expression. If the result of the repeat expression is not in the output collection, add it to both the output collection and also the input queue."

In the official test suite, these cases correspond to testQuantityArithmetic95 (case 1), testResultTypes97 and testQuantityArithmetic84 (case 2), testCollectionToDate (case 3), testStringLiteralConvertsToIntegerTooSmall (case 4) and testRepeat6 (case 5). In that cross-engine run, octofhir-fhirpath passes more of the tests than any other engine except the HL7 Java reference implementation.

Found with an independent cross-engine run of the official FHIRPath tests (https://github.com/Frostbyrne/fhirpath-conformance); prepared by an AI system (Claude, Anthropic) and verified by running the snippets above.