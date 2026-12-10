TITLE: FHIRPath tests: a plain number added to a quantity takes the quantity's unit, but the spec says the result is empty (2 + 2 'cm')

The FHIRPath tests added in a8cff5e ("Add more fhirpath test cases for type reasoning", 2026-12-06) expect an Integer or Decimal added to a Quantity to take the other operand's unit ("a plain number is plastic"). The FHIRPath spec text says the opposite. The same tests are in the r4, r4b, r5 and r6 copies of `tests-fhir-*.xml` (checked at bde5d07).

### 1. Integer/Decimal (or unit '1') + Quantity

| test | expression | expected in the suite | per the spec text |
|---|---|---|---|
| testQuantityArithmetic34 | `1 'mg' + 1` | `2 'mg'` | empty |
| testQuantityArithmetic35 | `1 + 1 'mg'` | `2 'mg'` | empty |
| testQuantityArithmetic36 | `3 'mg' - 1` | `2 'mg'` | empty |
| testQuantityArithmetic37 | `1 - 3 'mg'` | `-2 'mg'` | empty |
| testQuantityArithmetic38 | `1.5 + 1 'mg'` | `2.5 'mg'` | empty |
| testQuantityArithmetic39 | `1 'mg' + 1 '1'` | `2 'mg'` | empty |
| testQuantityArithmetic42 | `(1 day + 1) = 2 days` | `true` | empty |
| testQuantityArithmetic43 | `(1 year + 1) = 2 years` | `true` | empty |
| testQuantityArithmetic44 | `(1 'mg' + 1) is System.Quantity` | `true` | empty |
| testQuantityArithmetic45 | `(Observation.value + 1) = 186 '[lb_av]'` | `true` | empty |

(testQuantityArithmetic40/41, `1 '1' + 1` and `1 '1' - 3 '1'`, agree with the spec.)

FHIRPath 3.0.0 (STU), and unchanged in 3.1.0-ballot and the current CI build, section + (addition):

> Note: Performing addition with mixed type parameters of either Integer, Long or Decimal and Quantity will result in an Implicit conversion of the Numeric argument to a Quantity (with the UCUM default unit '1'). This means that unless the unit of the quantity was '1' too, the addition will return empty as the units are not commensurate.

> `2 + 2 'cm'     // empty ({ }) ; implicit conversion to UCUM default units 2 '1', these units are not commensurate`

Results from a standalone run (no test harness), literal-only expressions:

```
org.hl7.fhir.r5 7.0.10 (SimpleWorkerContextBuilder().fromNothing() + UcumEssenceService, FHIRPathEngine.evaluate):
2 + 2 'cm'      => 4 'cm'      (spec example: empty)
1 + 1 'mg'      => 2 'mg'
1 'mg' + 1 '1'  => 2 'mg'
(1 year + 1) = 2 years => true

fhirpath.js 6.0.0:
2 + 2 'cm'      => []
1 + 1 'mg'      => []
1 'mg' + 1 '1'  => []
2 + 2 '1'       => [4 '1']
```

The org.hl7.fhir.core behavior looks intentional (`isPlastic()` in FHIRPathEngine, e065fa16d). If "plastic" numbers are the intended direction, the spec text and its `2 + 2 'cm'` example would need a change through HL7 Jira first. Until then, the tests fail every implementation that follows the published text. In our cross-engine run, all non-reference engines fail 35/37/38 on R4 and 34-39 and 42-45 on R5 (fhirpath.js, fhirpathpy, Firely, HAPI, octofhir). The clinical concern: a dimensionless number added to a dose silently becomes milligrams.

Suggested change: expect an empty result for 34-39 and 42-45, or mark them as depending on a pending spec change.

### 2. testSystemQuantity16: which unit wins when a calendar keyword and a UCUM unit are equal

`(4 days + 1 'd').unit` is expected to be `d` (description: "a calendar keyword and the UCUM unit ...: the UCUM unit"). The spec, section Unit Conversions / Most/Least Granular Unit (3.0.0 and 3.1.0-ballot):

> If the conversion factors are 1 (the units are equal), then choose the unit of the operator's left argument. This is required for both quantity addition (most granular) and quantity equivalence (least granular).

and the calendar table gives `day/days = 1 'd'`. So the left operand's unit applies, `days`, which is what the suite's own testSystemQuantity14 expects for `(4 days + 1 day).unit`. core 7.0.10 returns `d` for both `(4 days + 1 'd')` and `(1 'd' + 4 days)`. fhirpath.js 6.0.0 returns `days` and `'d'` respectively, following the left operand.

Not included above: testNegativeRoundPrecision is already covered by #356. testSystemQuantity19 (`'1 year'.toQuantity()`) is marked in its own description as before the committee.

Found with an independent cross-engine run of the official FHIRPath tests (https://github.com/Frostbyrne/fhirpath-conformance); prepared by an AI system (Claude, Anthropic) and verified by running the snippets above.