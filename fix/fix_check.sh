#!/bin/bash
# Exit code of a passing and a failing test file under four ways to run "tests | filter"
F=("tail -20" "head -5" "grep FAILED")
echo "way,filter,passing file (want 0),failing file (want not 0)"
for f in "${F[@]}"; do
  for w in plain pipefail first keep; do
    r=()
    for t in test_green.py test_red.py; do
      c="python -m pytest -p no:cacheprovider -v $t"
      case $w in
        plain) bash -c "$c 2>&1 | $f" >/dev/null;;
        pipefail) bash -c "set -o pipefail; $c 2>&1 | $f" >/dev/null;;
        first) bash -c "$c 2>&1 | $f; exit \${PIPESTATUS[0]}" >/dev/null;;
        keep) bash -c "l=\$(mktemp); s=0; $c >\"\$l\" 2>&1 || s=\$?; $f \"\$l\"; rm \"\$l\"; exit \$s" >/dev/null;;
      esac
      r+=($?)
    done
    echo "$w,$f,${r[0]},${r[1]}"
  done
done
