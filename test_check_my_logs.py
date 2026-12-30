"""The checker, tested on small made-up logs where the right counts are known."""
import json, pathlib, subprocess, sys, pytest
from check_my_logs import kind
RED = '..F\n=== 1 failed, 2 passed in 0.10s ==='; GREEN = '...\n=== 3 passed in 0.10s ==='


@pytest.mark.parametrize('cmd,want', [
    ('pytest | tail -20', 'pipe'), ('cd app && python -m pytest tests -q 2>&1 | tail -5', 'pipe'), ('pytest -q', 'plain'), ('set -o pipefail; pytest | tail -5', 'guarded'),
    ('pytest | tail -5; exit ${PIPESTATUS[0]}', 'guarded'), ('pytest; echo done', 'seq'), ('pytest || true', 'or'), ('cargo test | grep FAILED', 'pipe'), ('npm test 2>&1 | head -50', 'pipe'),
    ('go test ./... | tail', 'pipe'), ('grep -rn pytest . | head', None), ('pip install pytest | tail -1', None), ('ls | tail', None), ('echo "pytest | tail"', None), ('pytest -k "a | b"', 'plain'),
    ('pytest --version | head -1', None), ('pytest --collect-only -q | tail', None), ('mvn test install | tail', 'pipe')])
def test_kind(cmd, want): assert kind(cmd) == want


def claude(rows):
    for i, (cmd, out, err) in enumerate(rows):
        yield {'message': {'role': 'assistant', 'content': [{'type': 'tool_use', 'id': f't{i}', 'name': 'Bash', 'input': {'command': cmd}}]}}
        yield {'message': {'role': 'user', 'content': [{'type': 'tool_result', 'tool_use_id': f't{i}', 'content': out, 'is_error': err}]}}


def codex(rows):
    for i, (cmd, out, code) in enumerate(rows):
        yield {'payload': {'type': 'function_call', 'call_id': f'c{i}', 'arguments': json.dumps({'command': ['bash', '-lc', cmd]})}}
        yield {'payload': {'type': 'function_call_output', 'call_id': f'c{i}', 'output': json.dumps({'output': out, 'metadata': {'exit_code': code}})}}


def check(tmp_path, rows):
    (tmp_path / 's.jsonl').write_text('not json\n' + '\n'.join(map(json.dumps, rows)), encoding='utf-8')
    return subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name('check_my_logs.py')), str(tmp_path)], capture_output=True, text=True).stdout


def test_claude_code(tmp_path):
    o = check(tmp_path, claude([('pytest | tail -5', RED, False), ('pytest', RED + ' ', True), ('pytest | tail -3', GREEN, False), ('ls', 'x', False)]))
    assert 'test commands found:                 3' in o and 'recorded as success:       1 of 2 (50%)' in o and 'with a pipe in the command:   1 of 1 (100%)' in o


def test_coloured_output(tmp_path):
    red = '\x1b[31m=== \x1b[31m\x1b[1m1 failed\x1b[0m, \x1b[32m2 passed\x1b[0m\x1b[31m in 0.10s\x1b[0m\x1b[31m ===\x1b[0m'
    o = check(tmp_path, claude([('pytest --color=yes | tail -5', red, False)]))
    assert 'recorded as success:       1 of 1 (100%)' in o


def test_codex(tmp_path):
    o = check(tmp_path, codex([('pytest | tail -5', RED, 0), ('pytest', RED, 1)]))
    assert 'test commands found:                 2' in o and 'recorded as success:       1 of 2 (50%)' in o


def test_repeated_history_counts_once(tmp_path):
    rows = list(claude([('pytest | tail -5', RED, False)])); assert 'test commands found:                 1' in check(tmp_path, rows + rows)
