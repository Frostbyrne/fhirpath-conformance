// HAPI FHIR's FHIRPath, R4: FhirContext.forR4Cached().newFhirPath() - what a HAPI R4 application gets (FhirPathR4, which
// wraps org.hl7.fhir.r4.fhirpath.FHIRPathEngine over a HapiWorkerContext and turns off case-sensitive 'as' and the
// singleton rule for 'as'). Only HAPI's public IFhirPath API is used: parse(), then evaluate(). It has no static check.
// A test with a context: the context is evaluated first and the expression is then evaluated on that element, so
// %resource there is not the input resource (IFhirPath has no way to pass it).
//   java -cp ... HapiR4 cases-r4.jsonl out.jsonl
import ca.uhn.fhir.context.FhirContext;
import ca.uhn.fhir.fhirpath.IFhirPath;
import com.fasterxml.jackson.databind.JsonNode;
import org.hl7.fhir.instance.model.api.IBase;
import org.hl7.fhir.instance.model.api.IBaseResource;
import org.hl7.fhir.r4.model.Base;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class HapiR4 {
  static final FhirContext CTX = FhirContext.forR4Cached();
  static final IFhirPath FP = CTX.newFhirPath();
  static final Map<String, IBaseResource> cache = new HashMap<>();

  public static void main(String[] a) throws Exception {
    Harness.main("hapi-r4@" + HapiVersions.hapi() + " (core " + HapiVersions.core("org.hl7.fhir.r4") + ")", a[0], a[1], HapiR4::run);
  }

  static List<String[]> run(JsonNode c) throws Harness.PhaseException {
    String expr = Harness.str(c, "expression"), input = Harness.str(c, "inputfile"), context = Harness.str(c, "context");
    try { FP.parse(expr); } catch (Exception e) { throw new Harness.PhaseException("parse", e); }
    IBaseResource res = null;
    if (input != null) {
      try {
        res = cache.get(input);
        if (res == null) {
          String s = new String(Files.readAllBytes(Harness.inputFile(c)), StandardCharsets.UTF_8);
          res = (input.endsWith(".json") ? CTX.newJsonParser() : CTX.newXmlParser()).parseResource(s);
          cache.put(input, res);
        }
      } catch (Exception e) { throw new Harness.PhaseException("load", e); }
    }
    List<IBase> out;
    try {
      IBase focus = res;
      if (context != null) {
        List<IBase> f = FP.evaluate(res, context, IBase.class);
        if (f.size() != 1) throw new IllegalStateException("context selected " + f.size() + " items");
        focus = f.get(0);
      }
      out = FP.evaluate(focus, expr, IBase.class);
    } catch (Exception e) { throw new Harness.PhaseException("eval", e); }
    List<String[]> r = new ArrayList<>();
    for (IBase b : out) r.add(render((Base) b));
    return r;
  }

  static String pv(Base b, String n) {
    List<Base> l = b.listChildrenByName(n);
    return l.isEmpty() ? null : l.get(0).primitiveValue();
  }

  static String[] render(Base b) {
    String t = b.fhirType();
    if (Harness.QTYPES.contains(t)) return new String[] {t, Harness.quantity(pv(b, "value"), pv(b, "code"), pv(b, "unit"))};
    if (b.hasPrimitiveValue()) return new String[] {t, b.primitiveValue()};
    return new String[] {t, null};
  }
}
