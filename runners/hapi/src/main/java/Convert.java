// The suite's XML input files as FHIR JSON, for the engines that read JSON only (fhirpath.js, Medplum, fhirpathpy,
// the Rust engines): HAPI parses each XML file with the model of its suite (r4: FhirContext.forR4, r5: forR5) and
// writes it with HAPI's JSON encoder (pretty printed). JSON input files are copied unchanged.
//   java -cp ... Convert <suite: r4|r5> <dir of inputs> <out dir> file...
import ca.uhn.fhir.context.FhirContext;
import ca.uhn.fhir.parser.IParser;
import org.hl7.fhir.instance.model.api.IBaseResource;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

public class Convert {
  public static void main(String[] a) throws Exception {
    FhirContext ctx = a[0].equals("r4") ? FhirContext.forR4Cached() : FhirContext.forR5Cached();
    Path in = Paths.get(a[1]), out = Paths.get(a[2]);
    Files.createDirectories(out);
    for (int i = 3; i < a.length; i++) {
      String f = a[i];
      String base = f.substring(0, f.lastIndexOf('.'));
      if (f.endsWith(".json")) { Files.copy(in.resolve(f), out.resolve(f), java.nio.file.StandardCopyOption.REPLACE_EXISTING); continue; }
      try {
        IBaseResource r = ctx.newXmlParser().parseResource(Files.readString(in.resolve(f), StandardCharsets.UTF_8));
        IParser j = ctx.newJsonParser().setPrettyPrint(true);
        Files.writeString(out.resolve(base + ".json"), j.encodeResourceToString(r) + "\n", StandardCharsets.UTF_8);
        System.err.println("converted " + a[0] + "/" + f);
      } catch (Exception e) {
        System.err.println("FAILED " + a[0] + "/" + f + ": " + e);
      }
    }
  }
}
