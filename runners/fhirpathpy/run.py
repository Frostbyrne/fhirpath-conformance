"""fhirpathpy runner: python -I run.py cases.jsonl out.jsonl

evaluate(resource, expr, {"resource": r, "rootResource": r}, models[suite], {"returnRawData": True}), the model chosen by
the case's suite (fhirpathpy.models r4 / r5). The JSON input is read with json.loads(parse_float=decimal.Decimal), so
that decimals keep their digits (fhirpathpy computes with Decimal itself). %resource / %rootResource are passed
explicitly as the reference harness does (fhirpathpy only sets %context itself).
A case with a context: the context is evaluated first (raw data, so the node keeps its path and type) and the
expression is then evaluated on that single node.
Result items: type from fhirpathpy's own TypeInfo.from_value(), value from its own text form (get_text / FP_Quantity
asStr), see COMPARE.md.
"""
import json
import os
import sys
import time
from decimal import Decimal
from importlib.metadata import version

from fhirpathpy import evaluate, parse
from fhirpathpy.engine.nodes import FP_Quantity, FP_Type, ResourceNode, TypeInfo
from fhirpathpy.engine.util import get_data, get_text
from fhirpathpy.models import models

ENGINE = f"fhirpathpy@{version('fhirpathpy')}"
ROOT = os.environ.get("REPO_ROOT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
QTYPES = ("Quantity", "Age", "Duration", "Distance", "Count", "SimpleQuantity", "MoneyQuantity")
_cache = {}


def load(c):
    if not c.get("inputjson"):
        return None
    p = c["inputjson"]
    if p not in _cache:
        with open(os.path.join(ROOT, p), encoding="utf-8") as f:
            _cache[p] = f.read()
    return json.loads(_cache[p], parse_float=Decimal)  # fresh copy: fhirpathpy annotates the resource


def render(item):
    try:
        ti = TypeInfo.from_value(item)
        t = f"{ti.namespace}.{ti.name}" if ti.namespace else ti.name
    except Exception:
        t = None
    data = get_data(item)
    if isinstance(item, ResourceNode) and item.data is None:
        return {"type": t, "value": None}
    if isinstance(data, bool):
        return {"type": t, "value": "true" if data else "false"}
    if isinstance(data, FP_Quantity):
        return {"type": t, "value": data.asStr}
    if isinstance(data, (int, float, Decimal)):
        return {"type": t, "value": str(data)}
    if isinstance(data, FP_Type):
        return {"type": t, "value": str(get_text(data))}
    if isinstance(data, str):
        return {"type": t, "value": data}
    if isinstance(data, dict) and t and t.split(".")[-1] in QTYPES:
        u = data.get("code", data.get("unit"))
        return {"type": t, "value": f"{data.get('value')}" + ("" if u is None else f" '{u}'")}
    return {"type": t, "value": None}


def run(c):
    r = {"id": c["id"], "engine": ENGINE, "ok": True, "result": [], "error": None, "phase": None}
    t0 = time.time()
    phase = "load"
    try:
        res = load(c)
        phase = "parse"
        parse(c["expression"])
        phase = "eval"
        model = models[c["suite"]]
        env = {"resource": res, "rootResource": res} if res is not None else {}
        opts = {"returnRawData": True}
        focus = res if res is not None else {}
        if c.get("context"):
            f = evaluate(res, c["context"], env, model, opts)
            if len(f) != 1:
                raise ValueError(f"context selected {len(f)} items")
            focus = f[0]
        out = evaluate(focus, c["expression"], env, model, opts)
        r["result"] = [render(x) for x in out]
    except RecursionError as e:
        r.update(ok=False, phase=phase, error=f"RecursionError: {e}"[:500])
    except Exception as e:
        r.update(ok=False, phase=phase, error=f"{type(e).__name__}: {e}"[:500])
    r["ms"] = int((time.time() - t0) * 1000)
    return r


def main():
    with open(sys.argv[1], encoding="utf-8") as src, open(sys.argv[2], "w", encoding="utf-8") as dst:
        for line in src:
            if not line.strip():
                continue
            c = json.loads(line)
            if c.get("skip"):
                continue
            dst.write(json.dumps(run(c)) + "\n")
            dst.flush()


if __name__ == "__main__":
    main()
