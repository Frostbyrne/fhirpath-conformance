// org.hl7.fhir.core FHIRPathEngine, R4 model (org.hl7.fhir.r4), set up as the core project's own R4 FHIRPathTests sets it
// up: a SimpleWorkerContext loaded from hl7.fhir.r4.core#4.0.1 with UCUM, host services from BaseHostServices, the
// static check (FHIRPathEngine.check / checkOnTypes, unless skipStaticCheck) before evaluation, the object model
// (generated classes) by default and the element model (what the validator uses) for mode="element".
//   java -cp ... CoreR4 cases-r4.jsonl out.jsonl
import com.fasterxml.jackson.databind.JsonNode;
import org.fhir.ucum.UcumEssenceService;
import org.hl7.fhir.exceptions.FHIRException;
import org.hl7.fhir.exceptions.PathEngineException;
import org.hl7.fhir.r4.context.IWorkerContext;
import org.hl7.fhir.r4.context.SimpleWorkerContext;
import org.hl7.fhir.r4.elementmodel.Manager;
import org.hl7.fhir.r4.fhirpath.BaseHostServices;
import org.hl7.fhir.r4.fhirpath.ExpressionNode;
import org.hl7.fhir.r4.fhirpath.FHIRPathEngine;
import org.hl7.fhir.r4.fhirpath.TypeDetails;
import org.hl7.fhir.r4.formats.JsonParser;
import org.hl7.fhir.r4.formats.XmlParser;
import org.hl7.fhir.r4.model.Base;
import org.hl7.fhir.r4.model.Identifier;
import org.hl7.fhir.r4.model.ValueSet;
import org.hl7.fhir.utilities.fhirpath.FHIRPathConstantEvaluationMode;
import org.hl7.fhir.utilities.npm.FilesystemPackageCacheManager;
import org.hl7.fhir.utilities.npm.NpmPackage;

import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class CoreR4 {
  static FHIRPathEngine fp;
  static final Map<String, Base> objects = new HashMap<>();

  static class Host extends BaseHostServices {
    Host(IWorkerContext c) { super(c); }
    @Override public boolean log(String argument, List<Base> focus) { return false; }
    @Override public Base resolveReference(FHIRPathEngine engine, Object appContext, String url, Identifier identifier, Base refContext) { return null; }
    @Override public boolean conformsToProfile(FHIRPathEngine engine, Object appContext, Base item, String url) throws FHIRException { throw new FHIRException("no profile service: " + url); }
    @Override public ValueSet resolveValueSet(FHIRPathEngine engine, Object appContext, String url) { return context.fetchResource(ValueSet.class, url); }
    @Override public boolean paramIsType(String name, int index) { return false; }
  }

  public static void main(String[] a) throws Exception {
    NpmPackage npm = new FilesystemPackageCacheManager.Builder().build().loadPackage("hl7.fhir.r4.core", "4.0.1");
    SimpleWorkerContext ctx = SimpleWorkerContext.fromPackage(npm, true);
    try (InputStream ue = CoreR4.class.getClassLoader().getResourceAsStream("ucum-essence.xml")) {
      if (ue != null) ctx.setUcumService(new UcumEssenceService(ue));
      else System.err.println("WARNING: ucum-essence.xml not on the classpath: no UCUM service");
    }
    fp = new FHIRPathEngine(ctx);
    fp.setHostServices(new Host(ctx));
    // FHIRPathTests.java (R4) does this before each test; with an R4 context the engine otherwise defaults to not
    // enforcing the singleton rule for 'as'
    fp.setDoNotEnforceAsSingletonRule(false);
    String engine = "hl7core-r4@" + version();
    Harness.main(engine, a[0], a[1], CoreR4::run);
  }

  static String version() {
    try (InputStream in = FHIRPathEngine.class.getResourceAsStream("/META-INF/maven/ca.uhn.hapi.fhir/org.hl7.fhir.r4/pom.properties")) {
      java.util.Properties p = new java.util.Properties(); p.load(in); return p.getProperty("version");
    } catch (Exception e) { return "?"; }
  }

  static byte[] bytes(JsonNode c) throws Exception { return Files.readAllBytes(Harness.inputFile(c)); }

  static List<String[]> run(JsonNode c) throws Harness.PhaseException {
    String expr = Harness.str(c, "expression");
    String input = Harness.str(c, "inputfile");
    String mode = Harness.str(c, "mode");
    String context = Harness.str(c, "context");
    String contextType = Harness.str(c, "contextType");
    ExpressionNode node;
    try { node = fp.parse(expr); } catch (Exception e) { throw new Harness.PhaseException("parse", e); }
    Base res = null;
    if (input != null) {
      try {
        res = objects.get(input);
        if (res == null) {
          res = input.endsWith(".json") ? new JsonParser().parse(new ByteArrayInputStream(bytes(c))) : new XmlParser().parse(new ByteArrayInputStream(bytes(c)));
          objects.put(input, res);
        }
      } catch (Exception e) { throw new Harness.PhaseException("load", e); }
    }
    if (!c.path("skipStaticCheck").asBoolean(false)) {
      try {
        String rt = res == null ? null : res.fhirType();
        if (contextType != null) fp.checkOnTypes(res, "Resource", rt, Arrays.asList(contextType.split("\\|")), node, new ArrayList<>());
        else if (context != null) fp.check(res, "Resource", rt, context, node);
        else if (res == null) fp.check(null, null, null, node);
        else fp.check(res, "Resource", rt, rt, node);
      } catch (Exception e) { throw new Harness.PhaseException("check", e); }
    }
    List<Base> out;
    try {
      Base root = res;
      if ("element".equals(mode) && input != null) {
        root = Manager.parse(fp.getWorker(), new ByteArrayInputStream(bytes(c)), input.endsWith(".json") ? Manager.FhirFormat.JSON : Manager.FhirFormat.XML);
      }
      if (context == null) out = fp.evaluate(root, node);
      else {
        List<Base> focus = fp.evaluate(root, fp.parse(context));
        if (focus.size() != 1) throw new FHIRException("context selected " + focus.size() + " items");
        out = fp.evaluate(null, root, root, focus.get(0), node);
      }
    } catch (Exception e) { throw new Harness.PhaseException("eval", e); }
    List<String[]> r = new ArrayList<>();
    for (Base b : out) r.add(render(b));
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
