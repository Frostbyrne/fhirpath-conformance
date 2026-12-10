#!/usr/bin/env python3
"""Convert the official FHIRPath test XML (fhir-test-cases r4/r5) to the JSONL case format every runner reads.

    python -I suite/to_jsonl.py            # writes suite/cases-r4.jsonl and suite/cases-r5.jsonl

One line per test, in file order:
  id           "<suite>/<test name>" (test names are unique within each file)
  suite        "r4" | "r5"  (the FHIR model the test file is written against)
  group        enclosing <group name>
  name         test name
  expression   the FHIRPath text (XML entities decoded, whitespace kept)
  inputfile    original input file name (XML or JSON) or null; inputjson: the JSON form runners without an XML parser
               use (suite/json/<suite>/<name>.json, see suite/json/README.md), or null
  mode         the test's mode attribute, else its <expression>'s, else its group's (element, strict, html, tx, cda,
               custom, semantic, lenient/polymorphics) or null
  context      FHIRPath evaluated first; the expression is then evaluated on its single result (%resource stays the
               input resource), or null.  contextType: the static type for that context (only for static checkers)
  expected     [{type, value}] from the <output> elements, in order ([] = the empty collection)
  invalid      "syntax" | "semantic" | "execution" | null: the engine is expected to report an error
  predicate    true when predicate="true" (the result is converted to a Boolean before comparison), else false
  ordered      false when ordered="false" (outputs compared as a multiset), else true
  version      the FHIRPath version the test requires (e.g. "2.1.0"), or null for 2.0.0 (normative)
  skipStaticCheck  true when the reference harness skips its static check for the test
  skip         null, or the reason no engine is run on it (see COMPARE.md "Suite-level skips")
  extension    true for groups that test functions outside FHIRPath and FHIR (the documentFunctions group,
               mode="custom"): run, but reported separately and left out of headline pass rates

The hacker group (wrapped in <hacker> so that tests/group/test readers don't run it) is left out on purpose:
its expressions are written to exhaust memory or run for ever, and this harness runs on shared machines.
"""
import json
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "fhir-test-cases")


def local(tag):
    return tag.rsplit("}", 1)[-1]


def skip_reason(t, mode, expr):
    if mode == "tx":
        return "needs a terminology server (%terminologies)"
    if mode == "cda":
        return "needs the CDA logical model packages (hl7.cda.uv.core, hl7.cda.us.ccda)"
    if mode == "lenient/polymorphics":
        return "lenient/polymorphics is a core-engine option (polymorphic names like valueQuantity), not FHIRPath"
    if "conformsTo(" in expr:
        return "needs a profile validation service (the reference harness stubs Patient=true, Person=false)"
    return None


def convert(suite):
    path = os.path.join(SRC, suite, "fhirpath", f"tests-fhir-{suite}.xml")
    root = ET.parse(path).getroot()
    out = []
    for g in root:
        if local(g.tag) != "group":
            continue  # <hacker> and comments are skipped
        gname = g.get("name")
        for t in g:
            if local(t.tag) not in ("test", "modeTest"):
                continue
            e = next(c for c in t if local(c.tag) == "expression")
            expr = e.text or ""
            mode = t.get("mode") or e.get("mode") or g.get("mode")
            inp = t.get("inputfile") or None
            injson = None
            if inp:
                base = inp.rsplit(".", 1)[0]
                injson = f"suite/json/{suite}/{base}.json"
            expected = [{"type": o.get("type"), "value": o.text if o.text is not None else None}
                        for o in t if local(o.tag) == "output"]
            out.append({
                "id": f"{suite}/{t.get('name')}",
                "suite": suite,
                "group": gname,
                "name": t.get("name"),
                "expression": expr,
                "inputfile": inp,
                "inputjson": injson,
                "mode": mode,
                "context": t.get("context") or None,
                "contextType": t.get("contextType") or None,
                "expected": expected,
                "invalid": e.get("invalid") or t.get("invalid") or None,
                "predicate": t.get("predicate") == "true",
                "ordered": t.get("ordered") != "false",
                "version": t.get("version") or None,
                "skipStaticCheck": t.get("skipStaticCheck") == "true",
                "skip": skip_reason(t, mode, expr),
                "extension": g.get("mode") == "custom",
            })
    ids = [c["id"] for c in out]
    assert len(ids) == len(set(ids)), "duplicate test names"
    return out


def main():
    for suite in ("r4", "r5"):
        cases = convert(suite)
        with open(os.path.join(HERE, f"cases-{suite}.jsonl"), "w", encoding="utf-8") as f:
            for c in cases:
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
        print(suite, len(cases), "cases,", sum(1 for c in cases if c["skip"]), "skipped,",
              sum(1 for c in cases if c["invalid"]), "invalid", file=sys.stderr)


if __name__ == "__main__":
    main()
