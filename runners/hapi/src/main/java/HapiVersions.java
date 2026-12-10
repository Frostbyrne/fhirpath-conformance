import java.io.InputStream;
import java.util.Properties;

final class HapiVersions {
  static String pom(String group, String artifact) {
    try (InputStream in = HapiVersions.class.getResourceAsStream("/META-INF/maven/" + group + "/" + artifact + "/pom.properties")) {
      Properties p = new Properties(); p.load(in); return p.getProperty("version");
    } catch (Exception e) { return "?"; }
  }
  static String hapi() { return pom("ca.uhn.hapi.fhir", "hapi-fhir-base"); }
  static String core(String artifact) { return pom("ca.uhn.hapi.fhir", artifact); }
  private HapiVersions() {}
}
