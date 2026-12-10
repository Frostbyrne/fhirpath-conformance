#!/usr/bin/env bash
# Regenerate suite/json/<suite>/*.json from suite/fhir-test-cases/<suite>/* with HAPI (runners/hapi/.../Convert.java).
set -euo pipefail
cd "$(dirname "$0")/.."
export REPO_ROOT="$PWD"
. ci/inputs.sh
mkdir -p runners/hapi/src/main/java && cp runners/java-common/Harness.java runners/hapi/src/main/java/
(cd runners/hapi && mvn -q -B -s "$REPO_ROOT/ci/maven-settings.xml" -Daether.connector.http.retryHandler.count=6 -Daether.connector.http.retryHandler.interval=15000 -Daether.connector.http.retryHandler.serviceUnavailable=429,503 package dependency:build-classpath -Dmdep.outputFile=cp.txt -DskipTests)
CP="runners/hapi/target/classes:$(cat runners/hapi/cp.txt)"
for s in r4 r5; do
  java -cp "$CP" Convert "$s" "suite/fhir-test-cases/$s" "suite/json/$s" $(inputs "$s")
done
