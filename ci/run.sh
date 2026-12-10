#!/usr/bin/env bash
# Run every runner of one toolchain on both suites: bash ci/run.sh <java|node|python|dotnet|rust>
# Output: out/<engine>-<suite>.jsonl (one line per case), out/versions-<toolchain>.txt
set -uo pipefail
cd "$(dirname "$0")/.."
export REPO_ROOT="$PWD" TZ=UTC CASE_TIMEOUT=20
mkdir -p out
tc="$1"
run() {  # run <name> <suite> <command...>: a crash of one runner does not stop the others
  local name="$1" suite="$2"; shift 2
  echo "::group::$name $suite"
  local t0=$SECONDS
  timeout 600 "$@" "suite/cases-$suite.jsonl" "out/$name-$suite.jsonl" 2> "out/$name-$suite.stderr.txt"
  echo "exit $? after $((SECONDS - t0)) s; $(wc -l < "out/$name-$suite.jsonl" 2>/dev/null || echo 0) lines"
  tail -5 "out/$name-$suite.stderr.txt"
  echo "::endgroup::"
}
case "$tc" in
  java)
    for p in hapi hl7core; do
      cp runners/java-common/Harness.java "runners/$p/src/main/java/"
      (cd "runners/$p" && mvn -q -B -s "$REPO_ROOT/ci/maven-settings.xml" -Daether.connector.http.retryHandler.count=6 -Daether.connector.http.retryHandler.interval=15000 -Daether.connector.http.retryHandler.serviceUnavailable=429,503 package dependency:build-classpath -Dmdep.outputFile=cp.txt -DskipTests) || echo "BUILD FAILED $p"
      (cd "runners/$p" && mvn -q -B -s "$REPO_ROOT/ci/maven-settings.xml" -Daether.connector.http.retryHandler.count=6 -Daether.connector.http.retryHandler.interval=15000 -Daether.connector.http.retryHandler.serviceUnavailable=429,503 dependency:list -DoutputFile=../../out/versions-java-$p.txt) || true
    done
    HCP="runners/hapi/target/classes:$(cat runners/hapi/cp.txt)"
    CCP="runners/hl7core/target/classes:$(cat runners/hl7core/cp.txt)"
    run hapi r4 java -Xmx3g -cp "$HCP" HapiR4
    run hapi r5 java -Xmx3g -cp "$HCP" HapiR5
    run hl7core r4 java -Xmx3g -cp "$CCP" CoreR4
    run hl7core r5 java -Xmx3g -cp "$CCP" CoreR5
    ;;
  node)
    for p in fhirpath-js medplum; do (cd "runners/$p" && npm ci --no-audit --no-fund) || echo "INSTALL FAILED $p"; done
    run fhirpath-js r4 node runners/fhirpath-js/run.js
    run fhirpath-js r5 node runners/fhirpath-js/run.js
    run medplum r4 node runners/medplum/run.js
    (cd runners/fhirpath-js && npm ls --all) > out/versions-node.txt 2>&1; (cd runners/medplum && npm ls --all) >> out/versions-node.txt 2>&1
    ;;
  python)
    python -m venv /tmp/venv && /tmp/venv/bin/pip install -q -r runners/fhirpathpy/requirements.txt
    run fhirpathpy r4 /tmp/venv/bin/python -I runners/fhirpathpy/run.py
    run fhirpathpy r5 /tmp/venv/bin/python -I runners/fhirpathpy/run.py
    /tmp/venv/bin/pip freeze > out/versions-python.txt
    ;;
  dotnet)
    for v in R4 R5; do
      (cd runners/firely && dotnet build -c Release -p:FhirModel=$v -o "bin-$v" -nologo -v q) || echo "BUILD FAILED $v"
    done
    run firely r4 dotnet runners/firely/bin-R4/firely-runner.dll
    run firely r5 dotnet runners/firely/bin-R5/firely-runner.dll
    (cd runners/firely && dotnet list package --include-transitive) > out/versions-dotnet.txt 2>&1 || true
    ;;
  rust)
    (cd runners/rust && cargo build --release --locked) || echo "BUILD FAILED rust"
    for b in runners/rust/target/release/run-*; do
      [ -x "$b" ] || continue
      n=$(basename "$b"); n=${n#run-}
      run "$n" r4 "$b"
      run "$n" r5 "$b"
    done
    (cd runners/rust && cargo tree --depth 1) > out/versions-rust.txt 2>&1 || true
    ;;
  *) echo "unknown toolchain $tc"; exit 2 ;;
esac
