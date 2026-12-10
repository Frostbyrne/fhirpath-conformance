TITLE: DateTime + duration is computed in the host time zone (offset, precision and even the instant change with TZ); Decimal results are typed Integer; System.Quantity .unit keeps its quotes

Three spec deviations seen in fhirpath 6.0.0, which is the current npm release and matches `master` at the 6.0.0 merge. They come from the public API only (`fhirpath.evaluate({}, expr)`, no model needed). Results are the same with `preciseMath: true`. Node v22.

## 1. `DateTime + duration` depends on the host time zone

```js
// run with TZ=UTC, TZ=America/New_York, TZ=Australia/Sydney
const fhirpath = require('fhirpath');
for (const e of [
  "@1973-12-25T00:00:00.000+10:00 + 1 hour",
  "(@1973-12-25T00:00:00.000+10:00 + 1 hour).hourOf()",
  "(@2024-03-09T12:00:00-05:00 + 1 day) = @2024-03-10T12:00:00-05:00",
  "@2024-03-09T12:00:00 + 1 day",
]) console.log(e, '=>', JSON.stringify(fhirpath.evaluate({}, e)));
```

| expression | expected | TZ=UTC | TZ=America/New_York | TZ=Australia/Sydney |
|---|---|---|---|---|
| `@1973-12-25T00:00:00.000+10:00 + 1 hour` | `1973-12-25T01:00:00.000+10:00` | `1973-12-24T15:00:00-00:00` | `1973-12-24T10:00:00-05:00` | `1973-12-25T02:00:00+11:00` |
| `(…same…).hourOf()` | `1` | `15` | `10` | `2` |
| `(@2024-03-09T12:00:00-05:00 + 1 day) = @2024-03-10T12:00:00-05:00` | `true` | `true` | **`false`** (result is `2024-03-10T12:00:00-04:00`, 23 h later) | `true` |
| `@2024-03-09T12:00:00 + 1 day` (no offset) | `2024-03-10T12:00:00` | `…-00:00` | `…-04:00` | `…+11:00` |

So the result's offset becomes the host's offset, millisecond precision is dropped (`.000` disappears), a value with no offset gets one, and near a DST change the instant itself moves. The same expression therefore gives different answers in a browser and on a server. `FP_TimeBase.plus` (src/types.js) adds the quantity to a JS `Date` and formats the result with `isoDateTime()` in local time. The repo's own YAML tests compare DateTime results with `compare()`/`new Date()`, which hides the offset and precision part. That is why `testPlusDate3`–`8` and `18`–`22` from the official suite are not in the disabled list, although they fail on the exact value.

Spec (FHIRPath N1, §6.7 Date/Time Arithmetic): "day: The day, positive or negative, is added to the day component, respecting calendar month and calendar year lengths. hour: The hours, positive or negative, are added to the hour component, with each 24 hour block counting as a calendar day …" and §6.7.1: "Returns the value of the given Date, DateTime, or Time, incremented by the time-valued quantity". The 3.1.0 ballot adds: "calculations involving date/times and calendar durations SHALL use calendar semantics as specified in [ISO8601]".

## 2. Decimal results are typed as Integer when they are whole numbers

```js
"(2 / 1) is Decimal"           // [false]; (2 / 1) is Integer -> [true]
"(1.5 * 2) is Decimal"         // [false]
"(2.5 + 0.5) is Decimal"       // [false]
"1.toDecimal() is Decimal"     // [false]; also '1.0'.toDecimal(), true.toDecimal()
"(1.5 * 2).convertsToInteger()"// [true]
```
Expected: `true`, `true`, `true`, `true`, `false`.

Spec (N1 §6.6.2): "The result of a division is always Decimal, even if the inputs are both Integer." N1 §5.5.6: "toDecimal() : Decimal — … this function will return a single decimal if: the item is an Integer or Decimal …".

## 3. `.unit` of a System.Quantity includes the literal quotes

```js
"(3 'mg').unit"                 // ["'mg'"]  (expected "mg")
"(3 'mg').unit = 'mg'"          // [false]   (expected true)
"'3 \\'mg\\''.toQuantity().unit" // ["'mg'"]
```
With an R4 Observation whose `valueQuantity.code` is `[lb_av]`, `(Observation.value + 1 'kg').unit` gives `"'[lb_av]'"`.

Spec (N1 §4.1.8): "the value component is defined as a Decimal, and the unit element is represented as a String that is required to be either a valid [UCUM] unit or one of the calendar duration keywords". The quotes are part of the literal syntax ("followed by a (single-quoted) string").

Official-suite tests affected: `testPlusDate3`–`8`, `18`–`22` (R4 and R5; in the suite before Sept 2026), `testResultTypes17`, `testResultTypes64`, and `testSystemQuantity2`, `5`, `7`, `10`, `11`, `12`. I didn't find any existing issues for these. The `~` ordering issue is already #193 and is not repeated here.

Found with an independent cross-engine run of the official FHIRPath tests (https://github.com/Frostbyrne/fhirpath-conformance); prepared by an AI system (Claude, Anthropic) and verified by running the snippets above.