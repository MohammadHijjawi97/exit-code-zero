#!/usr/bin/env python3
"""How often did your own coding agent run tests in a way that hides the failure?

Reads the session logs that Claude Code and Codex keep on your machine and prints counts.
Nothing is sent anywhere and nothing is written. Python 3.9+, no packages needed.

  python check_my_logs.py                 look in the default folders
  python check_my_logs.py DIR [DIR ...]   look in other folders
  python check_my_logs.py --show 5        also print 5 hidden failures (commands from your own logs)
"""
import argparse, collections, json, pathlib, re, sys

RUN = re.compile(r"(?:^|[\s;&|(/'\"])(pytest|py\.test|cargo\s+(?:\+\S+\s+)?(?:nextest\s+run|test)|go\s+test|(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?test\S*"
                 r"|(?:npx\s+|pnpm\s+exec\s+|bunx\s+)?(?:jest|vitest)\b|mvn\w*\s[^|;&]*\b(?:test|verify)|\.?/?gradlew?\s[^|;&]*test)(?=$|[\s;&|)'\"])")
NOT_A_RUN = re.compile(r"(pip|uv pip|apt|which|grep|rg|cat|echo|find|ls|sed|git|conda|command)\b")
# Only the test runner's own result line counts as a failure.
FAILED = re.compile(r"(?m)(^=+ .*?\b[1-9]\d* (?:failed|errors?)\b.* in [\d.]+|^(?:\d+ \w+, )*[1-9]\d* (?:failed|errors?)\b.* in [\d.]+"
                    r"|^test result: FAILED|^error: test failed|^--- FAIL: |^FAIL\t\S+|^\s*Tests:?\s+(?:\d+ \w+[,| ]+)*[1-9]\d* failed"
                    r"|^\[\w+\]\s+Tests run: \d+, (?:Failures: [1-9]|Failures: 0, Errors: [1-9])|^BUILD FAILED)")

COLOUR = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|(?<![\w\])])\[(?:\d{1,3}(?:;\d{1,3})*)?m")      # with or without the escape character
NO_TESTS = re.compile(r"(?:^|\s)(?:--version|--help|-h|-V|--collect-only|--co|--fixtures|--markers|--no-run)(?=\s|$)|(?:^|\s)install(?=\s|$)|\b(?:uv|yarn|pnpm|bun|poetry)\s+add\b")


def split(c):
    """Split a shell command at its top level: [(part, operator that follows it)]."""
    out, buf, quote, depth, i = [], '', None, 0, 0
    while i < len(c):
        x = c[i]
        if quote:
            buf += x
            if x == '\\' and quote == '"' and i + 1 < len(c): buf += c[i + 1]; i += 1
            elif x == quote: quote = None
        elif x in '\'"': quote = x; buf += x
        elif x == '\\' and i + 1 < len(c): buf += x + c[i + 1]; i += 1
        elif x == '(': depth += 1; buf += x
        elif x == ')': depth = max(0, depth - 1); buf += x
        elif depth == 0 and c[i:i + 2] in ('||', '&&'): out.append((buf, c[i:i + 2])); buf = ''; i += 1
        elif depth == 0 and x == '|': out.append((buf, '|')); buf = ''; i += c[i + 1:i + 2] == '&'
        elif depth == 0 and x in ';\n': out.append((buf, ';')); buf = ''
        elif depth == 0 and x == '&' and not (buf.endswith('>') or c[i + 1:i + 2] == '>'): out.append((buf, '&')); buf = ''
        else: buf += x
        i += 1
    out.append((buf, ''))
    return [(s.strip(), op) for s, op in out if s.strip()]


def kind(cmd):
    """None if the command runs no tests, else: plain, pipe, guarded, seq, and, or."""
    c = re.sub(r"<<-?\s*(['\"]?)(\w+)\1.*?\n\2\b", ' HEREDOC ', cmd, flags=re.S)
    c = re.sub(r'\\\n', ' ', c)
    m = re.match(r"""^\s*(?:/bin/)?(?:ba)?sh\s+-l?c\s+(['"])(.*)\1\s*$""", c, re.S)
    if m: c = m[2]
    parts = split(c)
    hits = [i for i, (s, _) in enumerate(parts)
            if RUN.search(' ' + (s if s.startswith('(') else re.sub(r"(['\"]).*?\1", 'Q', s))) and not NOT_A_RUN.match(s)]
    if not hits: return None
    last = parts[hits[-1]][0]
    if NO_TESTS.search(last) and not re.search('mvn|gradle', last): return None
    if re.search(r'pipefail|PIPESTATUS|pipestatus', c): return 'guarded'
    i = hits[-1]; op = parts[i][1]
    if op in (';', '&'): return 'seq' if parts[i + 1:] else 'plain'
    return {'|': 'pipe', '||': 'or', '&&': 'and'}.get(op, 'plain')


def text(c):
    if isinstance(c, str): return c
    if isinstance(c, list): return '\n'.join(text(x) for x in c)
    if isinstance(c, dict): return text(c.get('text') or c.get('content') or c.get('output') or '')
    return ''


def claude(lines):
    """Claude Code: (command, output, recorded as success?)"""
    calls = {}
    for d in lines:
        m = d.get('message')
        for b in (m.get('content') if isinstance(m, dict) and isinstance(m.get('content'), list) else []):
            if not isinstance(b, dict): continue
            if b.get('type') == 'tool_use' and isinstance(b.get('input'), dict) and isinstance(b['input'].get('command'), str): calls[b.get('id')] = b['input']['command']
            elif b.get('type') == 'tool_result' and b.get('tool_use_id') in calls: yield calls.pop(b['tool_use_id']), text(b.get('content')), not b.get('is_error')


def codex(lines):
    """Codex: (command, output, recorded as success?)"""
    calls = {}
    for d in lines:
        p = d.get('payload') if isinstance(d.get('payload'), dict) else d
        if p.get('type') in ('function_call', 'custom_tool_call', 'local_shell_call'):
            a = p.get('arguments') or p.get('input') or p.get('action')
            try: a = json.loads(a) if isinstance(a, str) else a
            except ValueError: continue
            c = (a.get('command') or a.get('cmd')) if isinstance(a, dict) else None
            if isinstance(c, list): c = c[-1] if c else None
            if isinstance(c, str): calls[p.get('call_id')] = c
        elif p.get('type') in ('function_call_output', 'custom_tool_call_output') and p.get('call_id') in calls:
            o = p.get('output'); code = None
            try: j = json.loads(o) if isinstance(o, str) else o
            except ValueError: j = None
            if isinstance(j, dict): code = (j.get('metadata') or {}).get('exit_code'); o = j.get('output', o)
            t = text(o)
            if code is None:
                m = re.search(r'(?:exited with code|Exit code:?)\s*(\d+)', t); code = int(m[1]) if m else None
            if code is not None: yield calls.pop(p['call_id']), t, code == 0


def main():
    a = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    a.add_argument('folders', nargs='*'); a.add_argument('--show', type=int, default=0)
    a = a.parse_args(); home = pathlib.Path.home()
    folders = [pathlib.Path(f) for f in a.folders] or [home / '.claude/projects', home / '.codex/sessions']
    n = collections.Counter(); hidden = []; files = 0; seen = set()
    for f in (x for d in folders if d.exists() for x in d.rglob('*.jsonl')):
        rows = []
        try:
            with open(f, encoding='utf-8', errors='replace') as fh:
                for l in fh:
                    try: d = json.loads(l)
                    except ValueError: continue
                    if isinstance(d, dict): rows.append(d)
        except OSError: continue
        files += 1
        for reader in (claude, codex):
            for cmd, out, ok in reader(rows):
                k = kind(cmd)
                if not k: continue
                out = COLOUR.sub('', out)
                key = (cmd, out)            # resumed sessions repeat their history
                if key in seen: continue
                seen.add(key)
                n['tests'] += 1; n['pipe'] += k == 'pipe'
                if FAILED.search(out):
                    n['failed'] += 1; n['failed in a pipe'] += k == 'pipe'
                    if ok: n['hidden'] += 1; n['hidden in a pipe'] += k == 'pipe'; hidden.append((cmd, FAILED.search(out)[0]))
    pct = lambda x, y: f'{x:,} of {y:,} ({x / y:.0%})' if y else f'{x} of {y}'
    print(f'session files read:                  {files:,}')
    print(f'test commands found:                 {n["tests"]:,}')
    print(f'sent through a pipe (| tail ...):    {pct(n["pipe"], n["tests"])}')
    print(f'the output shows a failure:          {n["failed"]:,}')
    print(f'of those, recorded as success:       {pct(n["hidden"], n["failed"])}')
    print(f'   and with a pipe in the command:   {pct(n["hidden in a pipe"], n["hidden"])}')
    for cmd, line in hidden[-a.show:] if a.show else []:
        print('\n$', re.sub(r'\s+', ' ', cmd)[:200]); print(' ', line[:160])
    if not n['tests']: print('\nNo test commands found. Pass the folder that holds your session logs.'); return 1
    return 0


if __name__ == '__main__': sys.exit(main())
