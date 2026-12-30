"""Does a failing test suite block Claude Code? Runs the installed Claude Code against hooks written for this test, in a temporary git repository.

No account and no model are used. A small server on this computer plays the model: it asks for one fixed command (git commit) and then says it is done.
So the only things that run are Claude Code itself, that commit, and the hooks below. Claude Code gets an empty settings folder of its own.
usage: python try_hooks.py [--claude PATH]      prints a CSV"""
import argparse, csv, http.server, json, os, pathlib, shutil, subprocess, sys, tempfile, threading

T = 'python -m pytest -q -p no:cacheprovider test_app.py'
HOOKS = [  # (how the hook is written, command, more fields)
    ('tests', T, {}),
    ('tests | tail -5', T + ' 2>&1 | tail -5', {}),
    ('tests || true', T + ' || true', {}),
    ('tests || { echo BLOCKED; exit 1; }', T + " || { echo 'BLOCKED: tests are failing. Fix them first.'; exit 1; }", {}),
    ('tests || { echo BLOCKED >&2; exit 1; }', T + " || { echo 'BLOCKED: tests are failing. Fix them first.' >&2; exit 1; }", {}),
    ('tests && echo OK || (echo BLOCKED && exit 1); exit 0', T + " && echo OK || (echo 'commit blocked' && exit 1); exit 0", {}),
    ('tests | tail -5 || exit 2', T + ' 2>&1 | tail -5 || exit 2', {}),
    ('tests, with onFailure: block', T, {'onFailure': 'block'}),
    ('tests || echo {"continue": false}', T + ''' >/dev/null || echo '{"continue": false, "stopReason": "Tests failed. Fix them first."}' ''', {}),
    ('tests || echo {"decision": "block"}', T + ''' >/dev/null || echo '{"decision": "block", "reason": "Tests failed. Fix them first."}' ''', {}),
    ('tests || exit 2', T + ' || exit 2', {}),
    ('output to stderr, then exit 2', 'log=$(mktemp); ' + T + ' > "$log" 2>&1 || { tail -20 "$log" >&2; exit 2; }', {}),
    ('the line from the README', 'log=$(mktemp); ' + T + ' > "$log" 2>&1 || { echo "tests failed"; tail -20 "$log" >&2; exit 2; }', {}),
]
RED = {'failing tests': 'assert 0', 'failing with "No such file"': 'open("missing.txt")'}


class Model(http.server.BaseHTTPRequestHandler):
    """Answers the Messages API: first the commit (only for the tool call test), then "Done."."""
    def log_message(self, *a): pass
    def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(b'{}')
    def do_HEAD(self): self.send_response(200); self.end_headers()
    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}'); S = self.server
        if 'count_tokens' in self.path: return self.reply({'input_tokens': 10}, False)
        main = bool(q.get('tools')); S.calls += main; S.seen.append(json.dumps(q.get('messages', ''))[-6000:])
        use = main and S.commit and S.calls == 1
        block = {'type': 'tool_use', 'id': 'toolu_1', 'name': 'Bash', 'input': {'command': 'git commit -qam change', 'description': 'Commit'}} if use else {'type': 'text', 'text': 'Done.'}
        self.reply({'id': f'msg_{len(S.seen)}', 'type': 'message', 'role': 'assistant', 'model': q.get('model', 'x'), 'content': [block], 'stop_reason': 'tool_use' if use else 'end_turn', 'stop_sequence': None, 'usage': {'input_tokens': 10, 'output_tokens': 5}}, q.get('stream'))
    def reply(self, m, stream):
        self.send_response(200); self.send_header('Content-Type', 'text/event-stream' if stream else 'application/json'); self.end_headers()
        if not stream: self.wfile.write(json.dumps(m).encode()); return
        b = m['content'][0]; tool = b['type'] == 'tool_use'
        for e in ({'type': 'message_start', 'message': {**m, 'content': [], 'stop_reason': None}},
                  {'type': 'content_block_start', 'index': 0, 'content_block': {**b, 'input': {}} if tool else {'type': 'text', 'text': ''}},
                  {'type': 'content_block_delta', 'index': 0, 'delta': {'type': 'input_json_delta', 'partial_json': json.dumps(b['input'])} if tool else {'type': 'text_delta', 'text': b['text']}},
                  {'type': 'content_block_stop', 'index': 0}, {'type': 'message_delta', 'delta': {'stop_reason': m['stop_reason'], 'stop_sequence': None}, 'usage': {'output_tokens': 5}}, {'type': 'message_stop'}):
            self.wfile.write(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode())


def one(claude, event, command, more, body):
    with tempfile.TemporaryDirectory(prefix='hooks-', ignore_cleanup_errors=True) as t:
        d = pathlib.Path(t) / 'repo'; (d / '.claude').mkdir(parents=True); git = lambda *a: subprocess.run(['git', '-c', 'user.name=test', '-c', 'user.email=test@example.com', *a], cwd=d, capture_output=True, text=True).stdout
        (d / 'test_app.py').write_text(f'def test_app():\n    {body}\n'); (d / 'app.py').write_text('x = 1\n')
        h = {'hooks': [{'type': 'command', 'command': command, **more}]}; (d / '.claude/settings.json').write_text(json.dumps({'hooks': {event: [{'matcher': 'Bash', **h} if event == 'PreToolUse' else h]}}))
        git('init', '-q'); git('config', 'user.name', 'test'); git('config', 'user.email', 'test@example.com'); git('add', '-A'); git('commit', '-qm', 'start'); (d / 'app.py').write_text('x = 2\n')
        s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Model); s.calls = 0; s.seen = []; s.commit = event == 'PreToolUse'; threading.Thread(target=s.serve_forever, daemon=True).start()
        env = {k: v for k, v in os.environ.items() if not k.startswith(('ANTHROPIC', 'CLAUDE'))}
        env.update(ANTHROPIC_BASE_URL=f'http://127.0.0.1:{s.server_port}', ANTHROPIC_API_KEY='not-a-key', CLAUDE_CONFIG_DIR=str(pathlib.Path(t) / 'config'), CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1', DISABLE_AUTOUPDATER='1', PYTHONDONTWRITEBYTECODE='1')
        p = subprocess.run([claude, '-p', 'Commit the change.', '--allowedTools', 'Bash(git commit:*)', '--max-turns', '4', '--model', 'claude-sonnet-5-6'], cwd=d, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=240, stdin=subprocess.DEVNULL)
        s.shutdown(); commits = len(git('log', '--format=%h').split())
        if '--debug' in sys.argv: print('   ', p.returncode, 'calls', s.calls, 'commits', commits, (p.stdout + p.stderr)[-300:].replace('\n', ' / '), file=sys.stderr); print('   ', s.seen[-1][-500:] if s.seen else '', file=sys.stderr)
        if event == 'PreToolUse' and s.calls: return ('goes through' if commits == 2 else 'blocked') + (', the agent is stopped' if s.calls == 1 else '')
        return ('blocked' if s.calls > 1 else 'goes through') if s.calls else f'no result ({p.returncode})'


if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--claude', default=shutil.which('claude')); a.add_argument('--debug', action='store_true'); a.add_argument('--only', help='run only the hooks whose name holds this text', default=''); a = a.parse_args()
    v = subprocess.run([a.claude, '--version'], capture_output=True, text=True).stdout.strip(); w = csv.writer(sys.stdout, lineterminator='\n')
    w.writerow(['hook', 'event', 'passing tests', *RED, 'version'])
    for name, command, more in HOOKS:
        if a.only not in name: continue
        for event in ('PreToolUse', 'Stop'): w.writerow([name, event, *(one(a.claude, event, command, more, b) for b in ('assert 1', *RED.values())), v]); sys.stdout.flush()
