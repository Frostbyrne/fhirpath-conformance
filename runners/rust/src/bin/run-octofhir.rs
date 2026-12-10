// octofhir-fhirpath runner: run-octofhir cases.jsonl out.jsonl
// Set up as the crate's own official-suite runner (crates/fhirpath-dev-tools/src/bin/test-runner.rs at v0.5.11), minus
// the terminology provider (the terminology tests are skipped): EmbeddedSchemaProvider for the case's suite (R4 or R5),
// create_function_registry(), FhirPathEngine::new(registry, provider). Input: the case's JSON file read with
// Collection::from_json_str (the crate's documented lossless path: decimals keep their digits).
// A case with a context: the context is evaluated first and the expression is evaluated on its single result, with
// %resource and %rootResource set to the input resource through EvaluationContext::set_variable.
use std::collections::HashMap;
use std::io::{BufRead, Write};
use std::sync::Arc;
use std::time::{Duration, Instant};

use octofhir_fhir_model::FhirVersion;
use octofhir_fhirpath::{Collection, EvaluationContext, FhirPathEngine, FhirPathValue, ModelProvider, create_function_registry};
use serde_json::{Value, json};

const QTYPES: [&str; 7] = ["Quantity", "Age", "Duration", "Distance", "Count", "SimpleQuantity", "MoneyQuantity"];

fn type_of(v: &FhirPathValue) -> String {
    let ti = v.type_info();
    let name = ti.name.clone().unwrap_or_else(|| ti.type_name.clone());
    match &ti.namespace {
        Some(ns) if !ns.is_empty() => format!("{ns}.{name}"),
        _ => name,
    }
}

fn render(v: &FhirPathValue) -> Value {
    let t = type_of(v);
    let val: Option<String> = match v {
        FhirPathValue::Boolean(b, _, _) => Some(b.to_string()),
        FhirPathValue::Integer(i, _, _) => Some(i.to_string()),
        // serde serialisation keeps the source text of a decimal read from the input
        FhirPathValue::Decimal(_, _, _) => serde_json::to_string(v).ok(),
        FhirPathValue::String(s, _, _) => Some(s.clone()),
        FhirPathValue::Date(_, _, _) | FhirPathValue::DateTime(_, _, _) | FhirPathValue::Time(_, _, _) => v.to_string().ok(),
        FhirPathValue::Quantity { value, unit, code, .. } => {
            let u = code.clone().or_else(|| unit.clone());
            Some(match u { Some(u) => format!("{value} '{u}'"), None => value.to_string() })
        }
        FhirPathValue::Resource(_, _, _) => {
            let short = t.rsplit('.').next().unwrap_or("").to_string();
            if QTYPES.contains(&short.as_str()) {
                let j = v.to_json_value();
                let num = j.get("value").map(|x| x.to_string());
                let u = j.get("code").or_else(|| j.get("unit")).and_then(|x| x.as_str()).map(str::to_string);
                num.map(|n| match u { Some(u) => format!("{n} '{u}'"), None => n })
            } else {
                None
            }
        }
        _ => None,
    };
    json!({"type": t, "value": val})
}

#[tokio::main(flavor = "current_thread")]
async fn main() {
    let args: Vec<String> = std::env::args().collect();
    let root = std::env::var("REPO_ROOT").unwrap_or_else(|_| ".".into());
    let timeout = Duration::from_secs(std::env::var("CASE_TIMEOUT").ok().and_then(|s| s.parse().ok()).unwrap_or(20));
    let input = std::fs::File::open(&args[1]).expect("cases");
    let mut out = std::io::BufWriter::new(std::fs::File::create(&args[2]).expect("out"));
    let mut engines: HashMap<String, (FhirPathEngine, Arc<dyn ModelProvider + Send + Sync>)> = HashMap::new();
    let mut files: HashMap<String, String> = HashMap::new();
    for line in std::io::BufReader::new(input).lines() {
        let line = line.unwrap();
        if line.trim().is_empty() { continue; }
        let c: Value = serde_json::from_str(&line).unwrap();
        if !c["skip"].is_null() { continue; }
        let suite = c["suite"].as_str().unwrap().to_string();
        if !engines.contains_key(&suite) {
            let ver = if suite == "r4" { FhirVersion::R4 } else { FhirVersion::R5 };
            let provider: Arc<dyn ModelProvider + Send + Sync> = Arc::new(octofhir_fhirschema::EmbeddedSchemaProvider::new(ver));
            let engine = FhirPathEngine::new(Arc::new(create_function_registry()), provider.clone()).await.expect("engine");
            engines.insert(suite.clone(), (engine, provider));
        }
        let (engine, provider) = engines.get(&suite).unwrap();
        let t0 = Instant::now();
        let mut o = json!({"id": c["id"], "engine": "octofhir-fhirpath@0.5.11", "ok": true, "result": [], "error": null, "phase": null});
        let expr = c["expression"].as_str().unwrap().to_string();
        let res: Result<Vec<Value>, (String, String)> = async {
            let coll = match c["inputjson"].as_str() {
                Some(p) => {
                    let text = match files.get(p) {
                        Some(t) => t.clone(),
                        None => {
                            let t = std::fs::read_to_string(format!("{root}/{p}")).map_err(|e| ("load".to_string(), e.to_string()))?;
                            files.insert(p.to_string(), t.clone());
                            t
                        }
                    };
                    Collection::from_json_str(&text, Some(provider.clone())).await.map_err(|e| ("load".to_string(), e.to_string()))?
                }
                None => Collection::empty(),
            };
            let root_item = coll.first().cloned();
            let mut focus = coll;
            let mut on_element = false;
            if let Some(ctx) = c["context"].as_str() {
                on_element = true;
                let ec = EvaluationContext::new(focus.clone(), provider.clone(), None, None, None);
                let r = engine.evaluate(ctx, &ec).await.map_err(|e| ("eval".to_string(), e.to_string()))?;
                let items: Vec<FhirPathValue> = r.value.iter().cloned().collect();
                if items.len() != 1 { return Err(("eval".to_string(), format!("context selected {} items", items.len()))); }
                focus = Collection::single(items[0].clone());
            }
            let ec = EvaluationContext::new(focus, provider.clone(), None, None, None);
            if on_element {
                // the focus is an element of the input: %resource / %rootResource stay the input resource
                // (EvaluationContext::set_variable, as a validator host does for an element's invariant)
                if let Some(rv) = root_item.clone() {
                    ec.set_variable("resource".to_string(), rv.clone());
                    ec.set_variable("rootResource".to_string(), rv);
                }
            }
            let r = tokio::time::timeout(timeout, engine.evaluate(&expr, &ec)).await
                .map_err(|_| ("timeout".to_string(), format!("no answer within {} s", timeout.as_secs())))?
                .map_err(|e| ("eval".to_string(), e.to_string()))?;
            Ok(r.value.iter().map(render).collect())
        }.await;
        match res {
            Ok(items) => { o["result"] = Value::Array(items); }
            Err((phase, msg)) => {
                o["ok"] = json!(false);
                o["phase"] = json!(phase);
                o["error"] = json!(msg.chars().take(500).collect::<String>());
            }
        }
        o["ms"] = json!(t0.elapsed().as_millis() as u64);
        writeln!(out, "{}", o).unwrap();
        out.flush().unwrap();
    }
}
