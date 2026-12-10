TITLE: FHIRPath: Quantity +/- and Time +/- duration throw "Unable to cast ... to DateTime"; DateTime.toDate() keeps the timezone offset

**Describe the bug**

Three FHIRPath problems in 6.10.0 (Hl7.Fhir.R4 and Hl7.Fhir.R5, also unchanged on `develop` at 6c25ee6). None of them is in `IGNORE_TESTCASES` or in an existing issue I could find. The conformance tests that cover them were added to fhir-test-cases after the SDK's copy of the suite was taken.

**To Reproduce**

```csharp
using Hl7.Fhir.Model;
using Hl7.Fhir.FhirPath;

var p = new Patient();
foreach (var e in new[] {
    "1 'mg' + 2 'mg'",                                    // 1
    "5 'mg' - 2 'mg'",                                    // 1
    "3 'm' + 3 'cm'",                                     // 1
    "@T01:00:00 + 2 hours",                               // 2
    "@T01:00:00 - 2 hours",                               // 2
    "@2024-01-15T23:30:00-05:00.toDate()",                // 3
    "@2024-01-15T23:30:00-05:00.toDate() = @2024-01-15",  // 3
})
{
    try { Console.WriteLine($"{e} => [{string.Join(", ", p.Select(e))}]"); }
    catch (Exception ex) { Console.WriteLine($"{e} => {ex.Message}"); }
}
```

**1. Adding or subtracting two quantities throws, even when both have the same unit**

| Expression | Expected | Actual |
|---|---|---|
| `1 'mg' + 2 'mg'` | `3 'mg'` | `InvalidOperationException: Invocation of operator '+' failed: Unable to cast object of type 'Hl7.Fhir.ElementModel.Types.Quantity' to type 'Hl7.Fhir.ElementModel.Types.DateTime'.` |
| `5 'mg' - 2 'mg'` | `3 'mg'` | same error for `-` |
| `1 day + 2 days` | `3 days` | same error |
| `3 'm' + 3 'cm'` | `303 'cm'` (spec example) | same error |

In `SymbolTableInit.cs` the `(P.Quantity, P.Quantity)` overloads of `binary.+` and `binary.-` are commented out (lines 100 and 107). They were active up to v5.12.0, after #1442 and #2595, and have been commented out since v6.0.0. Overload resolution then picks `(P.DateTime, P.Quantity)`, which explains the misleading cast message. This looks like the same fallback mechanism as #3755, but for a different pair of operand types. #3727 and #3728 cover only `*` and `/`.

Spec, FHIRPath 2.0.0 (N1) §6.6.3 and §6.6.4 (the 3.0.0 text is the same):
> **+ (addition)** For Integer, Decimal, and quantity, adds the operands. [...] When adding quantities, the dimensions of each quantity must be the same, but not necessarily the unit. `3 'm' + 3 'cm' // 303 'cm'`
>
> **- (subtraction)** Subtracts the right operand from the left operand (supported for Integer, Decimal, and Quantity).

Tests: `testQuantityArithmetic1`–`52`, `87`–`96` and `testSystemQuantity4`–`18` (R4 and R5).

**2. Adding a duration to a Time, or subtracting one from it, throws**

| Expression | Expected | Actual |
|---|---|---|
| `@T01:00:00 + 2 hours` | `@T03:00:00` | `Invocation of operator '+' failed: Unable to cast object of type 'Hl7.Fhir.ElementModel.Types.Time' to type 'Hl7.Fhir.ElementModel.Types.DateTime'.` |
| `@T23:00:00 + 2 hours` | `@T01:00:00` | same error |
| `@T01:00:00 - 2 hours` | `@T23:00:00` | same error for `-` |
| `@T10:00 + 30 minutes` | `@T10:30` | same error |

`binary.+` and `binary.-` have overloads only for `DateTime` and `Date` on the left, not for `Time`.

Spec, N1 §6.7 and §6.7.1:
> Date and time arithmetic operators are used to add time-valued quantities to date/time values. The left operand must be a Date, DateTime, or Time value, and the right operand must be a Quantity with a time-valued unit [...]
> For Time values, the quantity unit must be one of: hours, minutes, seconds, or milliseconds (or an equivalent unit)

The 3.1.0 CI build adds the example `@T23:30:00 + 1 hour // @T00:30:00 ; overflow midnight`.

Tests: R5 `testPlusTime1`, `testPlusTime2`, `testPlusTime3`, `testMinus8` and `testResultTypes53`.

**3. `toDate()` on a DateTime with an offset returns a Date that carries the offset**

| Expression | Expected | Actual |
|---|---|---|
| `@2024-01-15T23:30:00-05:00.toDate()` | `@2024-01-15` | `2024-01-15-05:00` (System.Date) |
| `@2024-01-15T23:30:00Z.toDate()` | `@2024-01-15` | `2024-01-15+00:00` |
| `@2024-01-15T23:30:00-05:00.toDate() = @2024-01-15` | `true` | `{ }` |

`DateTime.TruncateToDate()` passes `HasOffset` to `Date.FromDateTimeOffset`. As a result, a date taken from a timezone-bearing dateTime (for example the `patient-birthTime` extension) never equals a plain date.

Spec: a FHIRPath Date uses the `YYYY-MM-DD` format (N1 §4.1.5), so it has no timezone component. The 3.1.0 CI build makes this explicit for `toDate()`:
> the item is a DateTime, in which case the year, month, and day components are extracted directly without timezone conversion/normalization
> `@2024-01-15T23:30:00-05:00.toDate() // returns @2024-01-15`

Tests: `testDateTimeLiteralToDate` and `testDateTimeToDate` (R4 and R5).

**Version used:**
- FHIR version: R4 and R5
- Version: 6.10.0 (latest on NuGet); `develop` has the same code

**Additional context**

Found with an independent cross-engine run of the official FHIRPath tests (https://github.com/Frostbyrne/fhirpath-conformance); prepared by an AI system (Claude, Anthropic) and verified by running the snippets above.