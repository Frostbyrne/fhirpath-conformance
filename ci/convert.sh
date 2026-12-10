#!/usr/bin/env bash
# Regenerate suite/json/<suite>/*.json from suite/fhir-test-cases/<suite>/* with HAPI (runners/hapi/.../Convert.java).
set -euo pipefail
cd "$(dirname "$0")/.."
. ci/inputs.sh
mkdir -p runners/hapi/src/main/java && cp runners/java-common/Harness.java runners/hapi/src/main/java/
(cd runners/hapi && mvn -q -B package dependency:build-classpath -Dmdep.outputFile=cp.txt -DskipTests)
CP="runners/hapi/target/classes:$(cat runners/hapi/cp.txt)"
for s in r4 r5; do
  java -cp "$CP" Convert "$s" "suite/fhir-test-cases/$s" "suite/json/$s" $(inputs "$s")
done
