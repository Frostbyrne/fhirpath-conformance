// Firely .NET SDK FHIRPath runner (Hl7.Fhir.R4 or Hl7.Fhir.R5, chosen by the project in r4/ or r5/).
// Set up as the SDK's own spec-suite test (src/Hl7.FhirPath.R4.Tests/PocoTests/FhirPathEvaluatorTestFromSpec.cs at tag
// v6.10.0): ElementNavFhirExtensions.PrepareFhirSymbolTableFunctions(), a FhirPathCompiler, inputs read with
// Fhir{Json,Xml}Deserializer.OSTRICH and turned into a PocoNode, evaluation with a new FhirEvaluationContext (the
// evaluator infers %resource / %rootResource from the node). A case with a context: the context is evaluated first and
// the expression is evaluated on each node it selects (exactly one is required).
//   dotnet firely-runner.dll cases.jsonl out.jsonl
using System.Diagnostics;
using System.Globalization;
using System.Text.Json;
using System.Text.Json.Nodes;
using Hl7.Fhir.ElementModel;
using Hl7.Fhir.FhirPath;
using Hl7.Fhir.Model;  // ToPocoNode() for a Resource
using Hl7.Fhir.Serialization;
using Hl7.FhirPath;
using PocoNode = Hl7.Fhir.Model.PocoNode;
using P = Hl7.Fhir.ElementModel.Types;

ElementNavFhirExtensions.PrepareFhirSymbolTableFunctions();
var compiler = new FhirPathCompiler();
var sdk = typeof(Hl7.Fhir.Model.Patient).Assembly;
var ver = sdk.GetCustomAttributes(typeof(System.Reflection.AssemblyInformationalVersionAttribute), false)
    .OfType<System.Reflection.AssemblyInformationalVersionAttribute>().FirstOrDefault()?.InformationalVersion ?? sdk.GetName().Version?.ToString() ?? "?";
if (ver.Contains('+')) ver = ver[..ver.IndexOf('+')];
var engine = $"firely-{sdk.GetName().Name}@{ver}";
var root = Environment.GetEnvironmentVariable("REPO_ROOT") ?? ".";
var cache = new Dictionary<string, PocoNode>();
var timeout = TimeSpan.FromSeconds(int.Parse(Environment.GetEnvironmentVariable("CASE_TIMEOUT") ?? "20"));

PocoNode Load(JsonObject c)
{
    var f = (string)c["inputfile"]!;
    if (!cache.TryGetValue(f, out var node))
    {
        var content = File.ReadAllText(Path.Combine(root, "suite", "fhir-test-cases", (string)c["suite"]!, f));
        Hl7.Fhir.Model.Resource r = f.EndsWith(".json", StringComparison.OrdinalIgnoreCase)
            ? FhirJsonDeserializer.OSTRICH.Deserialize<Hl7.Fhir.Model.Resource>(content)
            : FhirXmlDeserializer.OSTRICH.Deserialize<Hl7.Fhir.Model.Resource>(content);
        node = r.ToPocoNode();
        cache[f] = node;
    }
    return node;
}

List<PocoNode> Eval(PocoNode? input, string expr)
{
    var compiled = compiler.Compile(expr);
    return compiled(input is null ? [] : input, new FhirEvaluationContext()).ToList();
}

string? Child(ITypedElement e, string name) => e.Children(name).FirstOrDefault()?.Value is { } v ? P.Any.Convert(v).ToString() : null;

JsonObject Render(PocoNode n)
{
    var te = (ITypedElement)n;
    var type = te.InstanceType;
    string? value;
    if (te.Value is not null) value = P.Any.Convert(te.Value).ToString();
    else if (type is "Quantity" or "Age" or "Duration" or "Distance" or "Count" or "SimpleQuantity" or "MoneyQuantity")
    {
        var u = Child(te, "code") ?? Child(te, "unit");
        value = Child(te, "value") + (u is null ? "" : $" '{u}'");
    }
    else value = null;
    return new JsonObject { ["type"] = type, ["value"] = value };
}

using var w = new StreamWriter(args[1]);
foreach (var line in File.ReadLines(args[0]))
{
    if (string.IsNullOrWhiteSpace(line)) continue;
    var c = JsonNode.Parse(line)!.AsObject();
    if (c["skip"] is JsonValue) continue;
    var o = new JsonObject { ["id"] = (string)c["id"]!, ["engine"] = engine, ["ok"] = true, ["result"] = new JsonArray(), ["error"] = null, ["phase"] = null };
    var sw = Stopwatch.StartNew();
    var phase = "load";
    var task = System.Threading.Tasks.Task.Run(() =>
    {
        PocoNode? input = c["inputfile"] is JsonValue ? Load(c) : null;
        phase = "parse";
        try { compiler.Compile((string)c["expression"]!); }
        catch (FormatException) { throw; }
        catch (Exception) { phase = "check"; throw; }  // e.g. an unknown function, reported when compiling
        phase = "eval";
        List<PocoNode> focus = input is null ? [] : [input];
        if (c["context"] is JsonValue)
        {
            focus = Eval(input, (string)c["context"]!);
            if (focus.Count != 1) throw new InvalidOperationException($"context selected {focus.Count} items");
        }
        return focus.Count == 0 ? Eval(null, (string)c["expression"]!) : Eval(focus[0], (string)c["expression"]!);
    });
    try
    {
        if (!task.Wait(timeout)) { o["ok"] = false; o["phase"] = "timeout"; o["error"] = $"no answer within {timeout.TotalSeconds} s"; }
        else { var a = new JsonArray(); foreach (var n in task.Result) a.Add(Render(n)); o["result"] = a; }
    }
    catch (AggregateException ae)
    {
        var e = ae.InnerException ?? ae;
        var msg = $"{e.GetType().Name}: {e.Message}";
        o["ok"] = false; o["phase"] = phase; o["error"] = msg.Length > 500 ? msg[..500] : msg;
    }
    catch (Exception e)
    {
        o["ok"] = false; o["phase"] = "eval"; o["error"] = "runner: " + e.Message;
    }
    o["ms"] = sw.ElapsedMilliseconds;
    w.WriteLine(o.ToJsonString());
    w.Flush();
}
