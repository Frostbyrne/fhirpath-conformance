#!/usr/bin/env python3
"""Score runner outputs against the suite's expected outputs.

    python -I score.py <raw dir with <engine>-<suite>.jsonl files> <out dir>

Writes to <out dir>:
  matrix.csv     one row per test (suite/name), one column per engine-suite run: pass | fail | error | skip | -
                 ("-": the engine is not run on that suite, e.g. Medplum on r5)
  details.csv    one row per (run, test) that is not a pass: status, reason, expected, got, error
  SUMMARY.md     pass rates, per-group tables, disagreement clusters
  scores.json    the numbers behind SUMMARY.md
Comparison rules (and why each is safe): COMPARE.md.
"""
import collections
import csv
import json
import os
import re
import sys
from decimal import Decimal, InvalidOperation

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------------------------------------------------
# normalisation (COMPARE.md)

DATE_TYPES = {"date", "datetime", "time", "instant"}


def norm_type(t):
    """'System.String' / 'FHIR.string' / 'string' -> 'string' (namespace dropped, compared case-insensitively)."""
    if t is None:
        return None
    t = str(t)
    if "." in t:
        t = t.rsplit(".", 1)[1]
    return t.lower()


def strip_literal_prefix(v):
    """The suite writes dates and times as FHIRPath literals (@2014-01-01, @T10:30:00); engines write the value only."""
    if v.startswith("@T"):
        return v[2:]
    if v.startswith("@"):
        return v[1:]
    return v


def norm_value(v, t):
    if v is None:
        return None
    v = str(v)
    t = norm_type(t)
    if t in DATE_TYPES or (t is None and v.startswith("@")):
        v = strip_literal_prefix(v)
        if t == "time" and v.startswith("T"):
            v = v[1:]
    elif t == "boolean":
        v = v.lower() if v in ("True", "False", "TRUE", "FALSE") else v
    return v


QTY = re.compile(r"^\s*([-+]?[0-9][0-9.eE+-]*)\s*(?:'([^']*)'|([A-Za-z]+))?\s*$")


def dec(s):
    try:
        return Decimal(s)
    except (InvalidOperation, TypeError, ValueError):
        return None


def same_number(a, b):
    da, db = dec(a), dec(b)
    return da is not None and db is not None and da == db


def compare_item(exp, got):
    """-> None (match) | 'type' | 'precision' | 'value'. exp = {type, value}; got = {type, value}."""
    et, ev = exp.get("type"), exp.get("value")
    gt, gv = got.get("type"), got.get("value")
    problems = []
    if et and gt is not None and norm_type(et) != norm_type(gt):
        problems.append("type")
    if ev not in (None, ""):
        # an untyped expected output (some R4 tests) is read with the engine's type
        tt = et or gt
        e = norm_value(ev, tt)
        g = norm_value(gv, gt or et) if gv is not None else None
        if g is None:
            problems.append("value")
        elif e != g:
            if norm_type(tt) == "decimal" and same_number(e, g):
                problems.append("precision")
            elif norm_type(tt) == "quantity":
                me, mg = QTY.match(e), QTY.match(g)
                if me and mg and (me.group(2) or me.group(3)) == (mg.group(2) or mg.group(3)) and same_number(me.group(1), mg.group(1)):
                    problems.append("precision")
                else:
                    problems.append("value")
            else:
                problems.append("value")
    if not problems:
        return None
    if "value" in problems:
        return "value"
    if "precision" in problems:
        return "precision"
    return "type"


def predicate(result):
    """The reference harness's FHIRPathEngine.convertToBoolean: one Boolean -> its value; otherwise non-empty -> true."""
    if len(result) == 1 and norm_type(result[0].get("type")) == "boolean" and result[0].get("value") in ("true", "false"):
        return [{"type": "boolean", "value": result[0]["value"]}]
    return [{"type": "boolean", "value": "true" if result else "false"}]


def score_case(c, r):
    """-> (status, reason). status: pass | fail | error | skip. reason: a short machine-readable tag."""
    if c.get("skip"):
        return "skip", "suite-skip"
    if r is None:
        return "error", "no-output"
    if c.get("invalid"):
        if r.get("ok"):
            return "fail", f"no-error:{c['invalid']}"
        if r.get("phase") == "timeout":
            return "error", "timeout"
        return "pass", f"error-as-expected:{r.get('phase')}"
    if not r.get("ok"):
        if r.get("phase") == "timeout":
            return "error", "timeout"
        return "error", f"error:{r.get('phase')}"
    got = r.get("result") or []
    if c.get("predicate"):
        got = predicate(got)
    exp = c.get("expected") or []
    if len(got) != len(exp):
        if not exp:
            return "fail", "count:expected-empty"
        if not got:
            return "fail", "count:got-empty"
        return "fail", f"count:{len(exp)}->{len(got)}"
    kinds = []
    if c.get("ordered", True):
        kinds = [compare_item(e, g) for e, g in zip(exp, got)]
    else:
        left = list(got)
        for e in exp:
            best = None
            for i, g in enumerate(left):
                k = compare_item(e, g)
                if k is None:
                    best = (i, None)
                    break
                if best is None or (k in ("type", "precision") and best[1] == "value"):
                    best = (i, k)
            kinds.append(best[1])
            left.pop(best[0])
    kinds = [k for k in kinds if k]
    if not kinds:
        return "pass", ""
    if "value" in kinds:
        return "fail", "value"
    if "precision" in kinds and "type" in kinds:
        return "fail", "precision+type"
    if "precision" in kinds:
        return "fail", "precision-only"
    return "fail", "type-only"


# ---------------------------------------------------------------------------------------------------------------------
# root-cause hypotheses (SUMMARY.md): a readable label per failing (run, test), from the reason, the error text and
# the test's group. They are hypotheses to direct a reader to the raw output, not verdicts.

UNIMPL = re.compile(r"not (yet )?(implemented|supported)|unknown function|unknown symbol|is not a function|"
                    r"no such function|unsupported function|not a known function|undefined function|"
                    r"function .* (is )?not (found|defined)|not available|cannot find function|"
                    r"no function|not a valid function|has no method|unrecognized function|not a known|unsupported", re.I)


def fn_name(err):
    m = re.search(r"(?:function|symbol|Function)\s*[:'\"`]?\s*'?([A-Za-z_][A-Za-z0-9_]*)", err or "")
    return m.group(1) if m else None


def hypothesis(c, status, reason, r):
    err = (r or {}).get("error") or ""
    g = c["group"]
    if reason.startswith("no-error:semantic"):
        return "no static (semantic) check: invalid=semantic expression evaluated without error"
    if reason.startswith("no-error:syntax"):
        return "accepts syntax the suite says is invalid"
    if reason.startswith("no-error:execution"):
        return f"no execution error where the suite expects one ({g})"
    if reason == "timeout":
        return "timeout"
    if reason == "no-output":
        return "runner produced no line (crash)"
    if status == "error":
        if "HAPI-0274" in err:
            return "HAPI-0274: HapiWorkerContext.getUcumService() is unsupported (no UCUM in HAPI's FHIRPath)"
        if UNIMPL.search(err):
            f = fn_name(err)
            return f"not implemented: {f}" if f else "not implemented (function/feature)"
        if reason == "error:parse":
            return f"parse error on a valid expression ({g})"
        if reason == "error:load":
            return "input could not be loaded"
        if reason == "error:check":
            return f"static check rejects a valid expression ({g})"
        return f"unexpected evaluation error ({g})"
    if reason == "precision-only":
        return "decimal/quantity precision (trailing zeros) differs"
    if reason in ("type-only", "precision+type"):
        return "result type differs (e.g. System.String vs FHIR id/code), value equal"
    if reason == "count:got-empty":
        return f"empty result where the suite expects a value ({g})"
    if reason == "count:expected-empty":
        return f"a value where the suite expects empty ({g})"
    return f"wrong value ({g})"


def kind_of(reason):
    if reason.startswith("no-error:"):
        return "no error where one is expected (" + reason.split(":", 1)[1] + ")"
    if reason.startswith("error:") or reason in ("timeout", "no-output"):
        return "engine error on a valid expression"
    if reason in ("precision-only",):
        return "precision only"
    if reason in ("type-only", "precision+type"):
        return "type name only"
    if reason == "count:got-empty":
        return "empty instead of a value"
    if reason == "count:expected-empty":
        return "a value instead of empty"
    return "different value"


# ---------------------------------------------------------------------------------------------------------------------

def load_stable():
    out = {}
    for s in ("r4", "r5"):
        p = os.path.join(HERE, "suite", f"stable-{s}.txt")
        if os.path.exists(p):
            out[s] = {l.strip() for l in open(p, encoding="utf-8") if l.strip()}
    return out


STABLE = load_stable()


def load_cases():
    cases = {}
    for s in ("r4", "r5"):
        with open(os.path.join(HERE, "suite", f"cases-{s}.jsonl"), encoding="utf-8") as f:
            cases[s] = [json.loads(l) for l in f if l.strip()]
    return cases


def load_runs(raw):
    runs = {}
    for fn in sorted(os.listdir(raw)):
        m = re.match(r"^(.+)-(r4|r5)\.jsonl$", fn)
        if not m:
            continue
        rows = {}
        engine = None
        with open(os.path.join(raw, fn), encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    o = json.loads(line)
                except json.JSONDecodeError:
                    continue
                rows[o["id"]] = o
                engine = engine or o.get("engine")
        runs[(m.group(1), m.group(2))] = {"rows": rows, "engine": engine or m.group(1)}
    return runs


def pct(a, b):
    return f"{100.0 * a / b:.1f}%" if b else "n/a"


def short(v, n=80):
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    return s if len(s) <= n else s[: n - 1] + "…"


def main():
    raw, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    cases = load_cases()
    runs = load_runs(raw)
    keys = sorted(runs, key=lambda k: (k[1], k[0]))
    res = {}  # (name, suite) -> {id: (status, reason, hypothesis)}
    for k in keys:
        name, s = k
        rows = runs[k]["rows"]
        d = {}
        for c in cases[s]:
            r = rows.get(c["id"])
            st, why = score_case(c, r)
            d[c["id"]] = (st, why, hypothesis(c, st, why, r) if st in ("fail", "error") else "")
        res[k] = d

    # matrix.csv
    cols = [f"{n}-{s}" for n, s in keys]
    with open(os.path.join(out, "matrix.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["suite", "group", "test", "extension"] + cols)
        for s in ("r4", "r5"):
            for c in cases[s]:
                w.writerow([s, c["group"], c["name"], int(c["extension"])] +
                           [res[k][c["id"]][0] if k[1] == s else "-" for k in keys])

    # details.csv
    with open(os.path.join(out, "details.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["run", "engine", "suite", "group", "test", "status", "reason", "hypothesis", "expression",
                    "expected", "got", "error"])
        for k in keys:
            n, s = k
            for c in cases[s]:
                st, why, hyp = res[k][c["id"]]
                if st in ("pass", "skip"):
                    continue
                r = runs[k]["rows"].get(c["id"]) or {}
                w.writerow([f"{n}-{s}", runs[k]["engine"], s, c["group"], c["name"], st, why, hyp, c["expression"],
                            json.dumps(c["expected"], ensure_ascii=False) if not c["invalid"] else f"<{c['invalid']} error>",
                            json.dumps(r.get("result"), ensure_ascii=False), (r.get("error") or "")[:300]])

    # numbers
    scores = {}
    for k in keys:
        n, s = k
        tot = collections.Counter()
        lenient = 0
        for c in cases[s]:
            if c["extension"]:
                continue
            st, why, _ = res[k][c["id"]]
            tot[st] += 1
            if st == "pass" or why in ("precision-only", "type-only", "precision+type"):
                lenient += 1
        ext = collections.Counter(res[k][c["id"]][0] for c in cases[s] if c["extension"])
        st_ran = st_pass = 0
        for c in cases[s]:
            if c["extension"] or c["name"] not in STABLE.get(s, ()):
                continue
            st = res[k][c["id"]][0]
            if st != "skip":
                st_ran += 1
                st_pass += st == "pass"
        ran = tot["pass"] + tot["fail"] + tot["error"]
        scores[f"{n}-{s}"] = {"engine": runs[k]["engine"], "suite": s, "pass": tot["pass"], "fail": tot["fail"],
                              "error": tot["error"], "skip": tot["skip"], "ran": ran,
                              "pass_rate": round(tot["pass"] / ran, 4) if ran else None,
                              "lenient_pass": lenient, "lenient_rate": round(lenient / ran, 4) if ran else None,
                              "extension": dict(ext), "stable_ran": st_ran, "stable_pass": st_pass,
                              "stable_rate": round(st_pass / st_ran, 4) if st_ran else None}
    with open(os.path.join(out, "scores.json"), "w", encoding="utf-8") as f:
        json.dump(scores, f, indent=1)

    # SUMMARY.md
    L = ["# FHIRPath conformance: summary", "",
         "Generated by `score.py` from the raw runner output. Comparison rules: `COMPARE.md`. One column per engine and "
         "suite (r4 = `tests-fhir-r4.xml` with the engine's R4 model, r5 = `tests-fhir-r5.xml` with its R5 model).", "",
         "## Pass rates", "",
         "Core suite = every test except the `documentFunctions` group (functions of the Java reference engine only, "
         "reported separately) and the suite-level skips (terminology server, CDA, profile validation, lenient "
         "polymorphics). *Strict* = the reference harness's rule (same count, type and text of every item). *Lenient* "
         "also accepts a result whose only differences are decimal trailing zeros or a type name (e.g. `string` for "
         "`id`). An engine error on a test that expects one (`invalid=`) is a pass, whatever the error.", "",
         "*Stable subset* = the tests that were already in the suite, unchanged (same expression, input, outputs), at "
         "fhir-test-cases commit `f3c460b1` (2026-09-17); about 45% of today's tests were added or changed after it, "
         "many together with fixes in org.hl7.fhir.core, so engines released earlier have had no chance to follow them "
         "(`suite/stable-*.txt`).", "",
         "| run | engine (as reported) | ran | pass | fail | error | strict | lenient | stable subset | documentFunctions pass |",
         "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for k in keys:
        x = scores[f"{k[0]}-{k[1]}"]
        e = x["extension"]
        L.append(f"| {k[0]}-{k[1]} | `{x['engine']}` | {x['ran']} | {x['pass']} | {x['fail']} | {x['error']} | "
                 f"{pct(x['pass'], x['ran'])} | {pct(x['lenient_pass'], x['ran'])} | "
                 f"{pct(x['stable_pass'], x['stable_ran'])} ({x['stable_ran']}) | "
                 f"{e.get('pass', 0)}/{sum(v for kk, v in e.items() if kk != 'skip')} |")
    L.append("")

    for s in ("r4", "r5"):
        ks = [k for k in keys if k[1] == s]
        if not ks:
            continue
        L += [f"## Per group, {s} (strict passes / tests run)", "",
              "| group | tests | " + " | ".join(k[0] for k in ks) + " |",
              "|---|---:|" + "---:|" * len(ks)]
        groups = collections.OrderedDict()
        for c in cases[s]:
            groups.setdefault(c["group"], []).append(c)
        for g, cs in groups.items():
            row = [g + (" (ext)" if cs[0]["extension"] else ""), str(len(cs))]
            for k in ks:
                st = [res[k][c["id"]][0] for c in cs]
                ran = sum(1 for x in st if x != "skip")
                p = sum(1 for x in st if x == "pass")
                row.append(f"{p}/{ran}" if ran else "skip")
            L.append("| " + " | ".join(row) + " |")
        L.append("")

    # disagreements
    L += ["## Tests where engines disagree with the expected output", "",
          "Core-suite tests (non-extension, not skipped) that at least one run fails, by how many runs of that suite "
          "fail them. A test that every engine fails may be a suite problem or behaviour only the reference engine "
          "has; check before blaming the engines.", ""]
    for s in ("r4", "r5"):
        ks = [k for k in keys if k[1] == s]
        if not ks:
            continue
        rows = []
        for c in cases[s]:
            if c["extension"] or c["skip"]:
                continue
            bad = [k[0] for k in ks if res[k][c["id"]][0] in ("fail", "error")]
            if bad:
                rows.append((len(bad), c, bad))
        rows.sort(key=lambda x: (-x[0], x[1]["group"], x[1]["name"]))
        allfail = [x for x in rows if x[0] == len(ks)]
        L += [f"### {s}: {len(rows)} tests failed by at least one of {len(ks)} runs; {len(allfail)} failed by all", ""]
        if allfail:
            L += ["Failed by every run:", "", "| group | test | expression | expected |", "|---|---|---|---|"]
            for _, c, _ in allfail:
                exp = f"<{c['invalid']} error>" if c["invalid"] else short(
                    [e.get("value") if e.get("value") is not None else f"({e.get('type')})" for e in c["expected"]], 60)
                L.append(f"| {c['group']} | {c['name']} | `{short(c['expression'], 70).replace('|', '¦')}` | {exp.replace('|', '¦')} |")
            L.append("")
        others = [k for k in ks if k[0] != "hl7core" and not k[0].endswith("-precise")]
        if len(others) >= 2 and any(k[0] == "hl7core" for k in ks):
            ob = [x for x in rows if all(res[k][x[1]["id"]][0] in ("fail", "error") for k in others)
                  and res[("hl7core", s)][x[1]["id"]][0] == "pass"]
            L += [f"Passed by hl7core but failed by every other engine ({', '.join(k[0] for k in others)}): {len(ob)} "
                  "tests. These are where the suite and the reference implementation agree with each other and with no "
                  "other engine; some may be behaviour the spec leaves open (see the groups' descriptions in the suite).", "",
                  "| group | tests | examples |", "|---|---:|---|"]
            byg = collections.defaultdict(list)
            for _, c, _ in ob:
                byg[c["group"]].append(c)
            for g, cs in sorted(byg.items(), key=lambda x: -len(x[1])):
                ex = "<br>".join(f"{c['name']}: `{short(c['expression'], 60)}`".replace("|", "¦") for c in cs[:2])
                L.append(f"| {g} | {len(cs)} | {ex} |")
            L.append("")
        ref = [k for k in ks if k[0] == "hl7core"]
        if ref:
            only_ref_fail = [x for x in rows if x[2] == ["hl7core"]]
            L += [f"Failed by hl7core (the reference implementation) only: {len(only_ref_fail)}", ""]

    # cross-engine clusters
    L += ["## Cross-engine clusters", "",
          "Core-suite tests failed by two or more runs of a suite, grouped by test group and by the kind of failure the "
          "failing runs most often show. `reference` = whether hl7core (the reference implementation) passes them.", ""]
    for s in ("r4", "r5"):
        ks = [k for k in keys if k[1] == s]
        if not ks:
            continue
        cl = collections.defaultdict(list)
        for c in cases[s]:
            if c["extension"] or c["skip"]:
                continue
            bad = [k for k in ks if res[k][c["id"]][0] in ("fail", "error")]
            if len(bad) < 2:
                continue
            kinds = collections.Counter(kind_of(res[k][c["id"]][1]) for k in bad)
            cl[(c["group"], kinds.most_common(1)[0][0])].append((c, bad))
        L += [f"### {s}", "", "| group | kind | tests | runs failing (tests) | reference | examples |",
              "|---|---|---:|---|---|---|"]
        for (g, kind), items in sorted(cl.items(), key=lambda x: -len(x[1])):
            runs_c = collections.Counter(k[0] for _, bad in items for k in bad)
            refk = ("hl7core", s)
            ref = "n/a"
            if refk in res:
                rp = sum(1 for c, _ in items if res[refk][c["id"]][0] == "pass")
                ref = f"passes {rp}/{len(items)}"
            ex = "<br>".join(f"{c['name']}: `{short(c['expression'], 50)}`".replace("|", "¦") for c, _ in items[:2])
            L.append(f"| {g} | {kind} | {len(items)} | " + ", ".join(f"{n} ({v})" for n, v in runs_c.most_common()) +
                     f" | {ref} | {ex} |")
        L.append("")

    # clusters per run
    L += ["## Root-cause clusters per run", "",
          "Each failing (run, test) gets a hypothesis label from its failure reason, error text and group "
          "(`score.py: hypothesis`). Up to 2 examples each; the full list is in `details.csv`.", ""]
    for k in keys:
        n, s = k
        cl = collections.defaultdict(list)
        for c in cases[s]:
            if c["extension"]:
                continue
            st, why, hyp = res[k][c["id"]]
            if st in ("fail", "error"):
                cl[hyp].append(c)
        if not cl:
            continue
        L += [f"### {n}-{s}", "", "| n | hypothesis | examples |", "|---:|---|---|"]
        for hyp, cs in sorted(cl.items(), key=lambda x: -len(x[1]))[:25]:
            ex = []
            for c in cs[:2]:
                r = runs[k]["rows"].get(c["id"]) or {}
                got = r.get("error") if not r.get("ok") else [i.get("value") for i in (r.get("result") or [])]
                exp = f"<{c['invalid']} error>" if c["invalid"] else [e.get("value") for e in c["expected"]]
                ex.append(f"{c['name']}: `{short(c['expression'], 50)}` expected {short(exp, 40)} got {short(got, 60)}")
            L.append(f"| {len(cs)} | {hyp} | " + "<br>".join(x.replace("|", "¦") for x in ex) + " |")
        L.append("")
    with open(os.path.join(out, "SUMMARY.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    for k in keys:
        x = scores[f"{k[0]}-{k[1]}"]
        print(f"{k[0]}-{k[1]:3} {x['engine']:45} ran {x['ran']:5} strict {pct(x['pass'], x['ran']):>6} lenient {pct(x['lenient_pass'], x['ran']):>6} stable {pct(x['stable_pass'], x['stable_ran']):>6}")


if __name__ == "__main__":
    main()
