# The input files each suite's cases use (sourced by ci/run.sh and ci/convert.sh)
inputs() { python3 -I -c "import json,sys;print(' '.join(sorted({json.loads(l)['inputfile'] for l in open(sys.argv[1]) if json.loads(l)['inputfile']})))" "suite/cases-$1.jsonl"; }
