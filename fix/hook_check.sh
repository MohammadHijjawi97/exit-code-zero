#!/bin/bash
# The line for a Claude Code hook: exit code 2 and the output on stderr when a test fails, exit code 0 when all pass. Runs it on a passing and a failing suite.
cd "$(dirname "$0")" || exit 1; bad=0
for shell in "sh -c" "bash -c" "bash -ec" "bash -eo pipefail -c"; do
  for suite in test_green.py test_red.py; do
    want=0; [ $suite = test_red.py ] && want=2
    err=$($shell 'log=$(mktemp); python3 -m pytest -p no:cacheprovider -q '$suite' > "$log" 2>&1 || { tail -20 "$log" >&2; exit 2; }' 2>&1 >/dev/null); got=$?
    seen=no; echo "$err" | grep -q failed && seen=yes
    echo "$shell  $suite  exit code $got (want $want)  failure shown on stderr: $seen"
    [ $got = $want ] && { [ $want = 0 ] || [ $seen = yes ]; } || bad=1
  done
done
exit $bad
