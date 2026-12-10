// Shared case loop for the Java runners (copied into each Maven project by ci/run.sh, so each project builds alone).
// Reads the suite's JSONL cases, runs one engine on each (cases with "skip" set are not run), writes one JSON line per
// case: {"id", "engine", "ok", "result": [{"type", "value"}], "error", "phase", "ms"}.
//   ok=true: the engine returned a collection (result, possibly []); ok=false: it raised an error (error, phase).
//   phase: "parse" | "check" (static check) | "eval" | "load" (input could not be loaded) | "timeout".
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class Harness {
  public static final ObjectMapper M = new ObjectMapper();
  /** Longer values are cut (an engine that writes out 1e999999999 in full makes a billion-character string). */
  static final int MAX_VALUE = 100_000;

  /** An engine error in a known phase. */
  public static final class PhaseException extends Exception {
    public final String phase;
    public PhaseException(String phase, Throwable cause) {
      super(cause.getClass().getSimpleName() + ": " + cause.getMessage(), cause);
      this.phase = phase;
    }
  }

  public interface Engine {
    /** Evaluate case c; each result item is {type, value} (value null for a complex type). */
    List<String[]> run(JsonNode c) throws PhaseException;
  }

  public static String str(JsonNode c, String k) {
    JsonNode n = c.get(k);
    return n == null || n.isNull() ? null : n.asText();
  }

  /** Root of the repository (the cases' inputjson paths and suite/fhir-test-cases are relative to it). */
  public static Path repo() {
    String r = System.getenv("REPO_ROOT");
    return Paths.get(r == null ? "." : r);
  }

  public static Path inputFile(JsonNode c) {
    return repo().resolve("suite/fhir-test-cases").resolve(str(c, "suite")).resolve(str(c, "inputfile"));
  }

  public static void main(String engineName, String casesFile, String outFile, Engine engine) throws Exception {
    List<String> lines = Files.readAllLines(Paths.get(casesFile), StandardCharsets.UTF_8);
    int timeoutSec = Integer.parseInt(System.getenv().getOrDefault("CASE_TIMEOUT", "20"));
    ExecutorService ex = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
    try (BufferedWriter w = Files.newBufferedWriter(Paths.get(outFile), StandardCharsets.UTF_8)) {
      for (String line : lines) {
        if (line.isBlank()) continue;
        JsonNode c = M.readTree(line);
        if (str(c, "skip") != null) continue;
        ObjectNode o = M.createObjectNode();
        o.put("id", str(c, "id"));
        o.put("engine", engineName);
        long t0 = System.nanoTime();
        Future<List<String[]>> f = ex.submit(() -> engine.run(c));
        try {
          List<String[]> r = f.get(timeoutSec, TimeUnit.SECONDS);
          o.put("ok", true);
          ArrayNode a = o.putArray("result");
          for (String[] it : r) {
            ObjectNode i = a.addObject();
            i.put("type", it[0]);
            if (it[1] == null) i.putNull("value");
            else if (it[1].length() > MAX_VALUE) i.put("value", it[1].substring(0, 200) + "...[truncated by the runner: " + it[1].length() + " characters]");
            else i.put("value", it[1]);
          }
          o.putNull("error");
          o.putNull("phase");
        } catch (TimeoutException te) {
          f.cancel(true);
          ex.shutdownNow();
          ex = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
          o.put("ok", false);
          o.putArray("result");
          o.put("error", "no answer within " + timeoutSec + " s");
          o.put("phase", "timeout");
        } catch (java.util.concurrent.ExecutionException ee) {
          Throwable e = ee.getCause();
          o.put("ok", false);
          o.putArray("result");
          String msg = e.getMessage() == null ? e.getClass().getSimpleName() : e.getMessage();
          o.put("error", msg.length() > 500 ? msg.substring(0, 500) : msg);
          o.put("phase", e instanceof PhaseException ? ((PhaseException) e).phase : "eval");
        } catch (Throwable e) {
          o.put("ok", false);
          o.putArray("result");
          o.put("error", "runner: " + e);
          o.put("phase", "eval");
        }
        o.put("ms", (System.nanoTime() - t0) / 1_000_000);
        w.write(M.writeValueAsString(o));
        w.write('\n');
        w.flush();
      }
    }
    ex.shutdownNow();
  }

  /** "<value> '<unit>'" for a Quantity: the value's own text (its precision kept), then the UCUM code, else the unit. */
  public static String quantity(String value, String code, String unit) {
    String u = code != null ? code : unit;
    return value + (u == null ? "" : " '" + u + "'");
  }

  public static final java.util.Set<String> QTYPES = java.util.Set.of(
      "Quantity", "Age", "Duration", "Distance", "Count", "SimpleQuantity", "MoneyQuantity");

  private Harness() {}
}
