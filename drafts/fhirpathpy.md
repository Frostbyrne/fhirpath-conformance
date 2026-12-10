TITLE: DateTime + calendar duration depends on the server timezone; is/as precedence; true.toString() gives 'True'; ''.startsWith('') is false

Version: fhirpathpy 3.0.2 (latest on PyPI; `main` at bb18247 has the same code), Python 3.14. Each snippet uses only `fhirpathpy.evaluate`.

### 1. DateTime + year/month/week/day is computed in the server's local timezone, so the result instant depends on `TZ`

```python
from fhirpathpy import evaluate
for e in [
    "@2024-03-01T05:00:00+10:00 + 1 month",
    "(@2024-03-01T05:00:00+10:00 + 1 month) = @2024-04-01T05:00:00+10:00",
    "@2024-03-09T12:00:00-06:00 + 1 day",
    "@1973-12-25T00:00:00.000+10:00 + 7 days",
]:
    print(e, "->", evaluate({}, e))
```
Run with `TZ=UTC`, `TZ=America/New_York` and `TZ=Australia/Sydney`:

| Expression | TZ=UTC | TZ=America/New_York | TZ=Australia/Sydney | Expected (any TZ) |
|---|---|---|---|---|
| `@2024-03-01T05:00:00+10:00 + 1 month` | `2024-03-29T19:00:00Z` (= 03-30 05:00+10:00) | `2024-03-29T14:00:00-04:00` | `2024-04-01T06:00:00+11:00` | `2024-04-01T05:00:00+10:00` |
| `… + 1 month = @2024-04-01T05:00:00+10:00` | `false` | `false` | `true` | `true` |
| `@2024-03-09T12:00:00-06:00 + 1 day` | `2024-03-10T18:00:00Z` | `2024-03-10T13:00:00-04:00` (one hour early) | `2024-03-11T05:00:00+11:00` | `2024-03-10T12:00:00-06:00` |
| `@1973-12-25T00:00:00.000+10:00 + 7 days` (official testPlusDate3) | `1973-12-31T14:00:00.000Z` | `1973-12-31T09:00:00.000-05:00` | … | `1974-01-01T00:00:00.000+10:00` |

`FP_DateTime.plus` in `engine/nodes.py` converts a value that has an offset to server local time before it applies calendar units, then rebuilds the result at the server offset (`build_in_local_timezone`). PR #102 describes this as intended, to match fhirpath.js. In practice, the month is added to the month component of a different wall-clock date. That changes the instant by up to two days for month and year steps and by one hour across a server-side DST change. The calendar date of the result also changes with the host.

Spec (N1 §6.7, unchanged in 3.0.0): "**month** The month, positive or negative is divided by 12, and the integer portion of the result is added to the year component. The remaining portion of months is added to the month component." "**day** The day, positive or negative, is added to the day component, respecting calendar month and calendar year lengths." §6.7.1: "Returns the value of the given Date, DateTime, or Time, incremented by the time-valued quantity". The "implementation decision" about timezone offsets in §6.1.1 covers comparison, not arithmetic. The official tests testPlusDate3–8 and 18–22 expect the input offset to be kept.

Why it matters: due dates such as `authoredOn + 1 month` or `onset + 1 day` give different answers on servers with different `TZ` settings.

### 2. `is` / `as` bind more loosely than `|` and `<`/`>`

```python
obs = {"resourceType": "Observation", "status": "final", "code": {"text": "x"},
       "effectiveDateTime": "2024-05-01"}
from fhirpathpy.models import models
for e in ["@2025-01-01 > Observation.effective as dateTime",
          "@2025-01-01 > (Observation.effective as dateTime)",
          "1 > 2 is Boolean",
          "(1 | 1 is Integer).count()"]:
    try: print(e, "->", evaluate(obs, e, {}, models["r4"]))
    except Exception as ex: print(e, "->", type(ex).__name__)
```
| Expression | Actual | Expected |
|---|---|---|
| `@2025-01-01 > Observation.effective as dateTime` | `[]` | `[true]` |
| `@2025-01-01 > (Observation.effective as dateTime)` | `[true]` | `[true]` |
| `1 > 2 is Boolean` (testPrecedence3) | `[true]` | error (`1 > (2 is Boolean)`) |
| `(1 \| 1 is Integer).count()` (testPrecedence4) | `1` | `2` |

`fhirpathpy/parser/FHIRPath.g4` lists `#typeExpression` after `#unionExpression` and `#inequalityExpression`. Spec N1 §6.8: "#05: +, -, & #06: is, as #07: | #08: >, <, >=, <= #09: =, ~, !=, !~". In practice, a rule that compares a threshold with a cast operand returns empty instead of true or false.

### 3. `toString()` on a Boolean returns Python's `'True'` / `'False'`

| Expression | Actual | Expected |
|---|---|---|
| `true.toString()` | `['True']` | `['true']` |
| `Patient.active.toString()` (active = true) | `['True']` | `['true']` |
| `true.toString() = 'true'` | `[false]` | `[true]` |
| `'flag=' & true.toString()` | `['flag=True']` | `['flag=true']` |

`invocations/misc.py` `to_string` returns `str(value)`. The repo's own `testBooleanLiteralToString` passes only because `tests/conftest.py` `compare()` evaluates the expected `'true'` to `True` and then compares `str()` of both sides. Spec N1 §5.5.8: "the item is a Boolean, where true results in 'true' and false in 'false'".

### 4. `''.startsWith('')` and `''.endsWith('')` return false

`''.startsWith('')` → `[false]` and `''.endsWith('')` → `[false]`; `''.contains('')` → `[true]`. In `invocations/strings.py`, `if not string ... return False` also catches the empty string. Spec N1 §5.6.3: "If prefix is the empty string (''), the result is true." (§5.6.4 says the same for `endsWith`.) This is official test testStartsWith10.

### 5. `~` on a decimal with a large exponent exhausts memory

Read the official `parameters-example-large-exponents.json` with `json.load(f, parse_float=Decimal)` and evaluate it with `models["r4"]`. `Parameters.parameter[2].value ~ 1` (valueDecimal `1e999999999`) raises `MemoryError` under a 1.5 GB limit. `= 1` and `> 1` return at once. `equality.decimal_places` formats `f"{d:.{abs(exponent)}f}"`, which builds a string of about 10^9 characters. The expected result is `false` (testLargeExponentDecEquivalent).

This is separate from #122, which covers Quantity unit conversion and Quantity `<`/`>`. Tests already on the repo's `disable: true` list are not included here.

These come from a cross-engine matrix in which the stable subset is the tests that the HL7 Java reference engine and at least one other engine both pass. testPlusDate3, testPrecedence3, testBooleanLiteralToString and testStartsWith10 are in that subset.

Found with an independent cross-engine run of the official FHIRPath tests (https://github.com/Frostbyrne/fhirpath-conformance); prepared by an AI system (Claude, Anthropic) and verified by running the snippets above.