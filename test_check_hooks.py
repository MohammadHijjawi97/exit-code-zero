import pytest
from check_hooks import ENDS, hooks, main, verdict

CAN = ['npm test >&2 || exit 2', 'out=$(uv run pytest -q 2>&1) || { echo "$out" | tail -40 >&2; exit 2; }', 'make test', 'set -o pipefail; pytest | tail -5 || exit 2',
       '''npm test >/dev/null || echo '{"decision":"block","reason":"red"}' ''']
CANNOT = ['pytest', 'uv run pytest -q', 'pytest | tail -5', 'python -m pytest -q 2>&1 | tail -5 || exit 2', 'npm test || { echo BLOCKED; exit 1; }', 'cargo test || true', 'cd "$CLAUDE_PROJECT_DIR" && pnpm test', 'go test ./... ; exit 0']
NOT_A_TEST_RUN = ['echo "run pytest before you commit"', 'ruff check .', '.claude/hooks/check.sh', 'pip install pytest']


@pytest.mark.parametrize('c', CAN)
def test_can_block(c): assert verdict({'command': c})[0] is True
@pytest.mark.parametrize('c', CANNOT)
def test_cannot_block(c): assert verdict({'command': c})[0] is False
@pytest.mark.parametrize('c', NOT_A_TEST_RUN)
def test_not_a_test_run(c): assert verdict({'command': c}) is None


def test_on_failure_block():
    assert verdict({'command': 'pytest', 'onFailure': 'block'})[0] is True
    assert verdict({'command': 'pytest', 'onFailure': 'block'}, 'Stop')[0] is False      # the field has no effect there
    assert verdict({'command': 'pytest', 'onFailure': 'block', 'async': True})[0] is False
    assert verdict({'command': 'pytest || true', 'onFailure': 'block'})[0] is False
    assert verdict({'command': "grep -q 'git commit' || exit 0; npm test"}) == (False, 'a failure returns another exit code than 2, and only 2 blocks')
    assert verdict({'command': "grep -q 'git commit' || exit 0; npm test", 'onFailure': 'block'})[0] is True
    assert verdict({'command': 'if pytest | grep -q FAILED; then echo red >&2; exit 2; fi'})[0] is True
    assert verdict({'command': '[ -z "$TAG" ] && { echo no tag >&2; exit 2; }; npm test && npm run build'})[0] is False
    assert verdict({'command': 'out=$("$PY" -m pytest -q 2>&1); [ $? -eq 0 ] || echo \'{"decision":"block","reason":"red"}\''})[0] is True
    assert verdict({'command': 'npm test; exit 0'})[1] == 'the failure is thrown away'
    assert verdict({'command': 'pytest | tail', 'onFailure': 'block'})[0] is False


def test_number_two_and_continue_false():
    assert verdict({'command': 'npx jest --maxWorkers=2'})[0] is False and verdict({'command': 'pytest --maxfail=2'})[0] is False
    assert verdict({'command': 'pytest -q || rc=2; exit $rc'})[0] is True
    assert verdict({'command': '''npm test || echo '{"continue": false, "stopReason": "red"}' '''}) == (False, ENDS)
    assert verdict({'command': 'out=$(npm test 2>&1 | tail -20); if echo "$out" | grep -q FAIL; then echo red >&2; exit 2; fi'})[0] is True


def test_reads_a_settings_file(tmp_path, capsys):
    f = tmp_path / 'settings.json'
    f.write_text('{"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "npm test"}]}], "PostToolUse": [{"hooks": [{"command": "npm test"}]}]}}')
    assert main([str(f)]) == 1 and '1 hooks run a test suite' in capsys.readouterr().out
    assert list(hooks({'hooks': []})) == []
