"""Can a failing test suite block your coding agent? Reads the hooks in Claude Code settings files as text. Runs nothing.

usage: python check_hooks.py [settings.json ...]      default: .claude/settings.json, .claude/settings.local.json and ~/.claude/settings.json

By the documentation a hook blocks with exit code 2 or with a JSON decision. "onFailure": "block" makes any other failure block too, but it has
no effect on Stop, SubagentStop and TaskCompleted hooks and on hooks that run in the background.
Any other exit code, such as the 1 of pytest and go test or the 101 of cargo test, is an error that does not block. "continue": false ends the
agent's turn, it does not block the tool call or send the agent back to work."""
import json, pathlib, re, sys

RUNNER = r'(?:pytest|py\.test|vitest|jest|tox|nox)'
OTHER = r'(?:npm|pnpm|yarn|bun)\s+(?:run\s+|-\S+\s+|--\S+\s+)*test\b|cargo\s+(?:nextest|test)\b|go\s+test\b|make\s+(?:-\S+\s+)*test\w*\b'
BEFORE = (r'(?:(?:uv|poetry|hatch|pdm|rye|pipenv|conda)\s+run\s+(?:-\S+(?:\s+[\w.-]+)?\s+)*|npx\s+(?:-\S+\s+)*'
          r'|(?:[\w$"{}./\\:~-]*python[\d.]*(?:\.exe)?"?|"?\$\{?\w+\}?"?)\s+(?:-\S+\s+)*?-m\s+|[\w$"{}./\\:~-]*/|(?:\w+=\S+\s+)+|timeout\s+\S+\s+|time\s+)*')
START = re.compile(rf'(?:^|[;&|({{\n]|\bthen\b|\bdo\b|\belse\b|\bif\b|!|\$\()\s*(?:{BEFORE})(?:{RUNNER}(?=["\s;|&)]|$)|{OTHER})')
BLOCKS = re.compile(r'\bexit\s+2\b|exit\(\s*2\s*\)|"?\\?"?decision\\?"?\s*:\s*\\?"?(block|deny)|permissionDecision|return\s+2\b|(?<![-\w])\w+=2(?=\s*(?:[;})\n]|&&|$))|\*\s*2\s*\)\)')
GATES = ('PreToolUse', 'Stop', 'SubagentStop', 'TaskCompleted'); NO_ONFAILURE = ('Stop', 'SubagentStop', 'TaskCompleted', 'TeammateIdle')

ENDS = '"continue": false ends the turn of the agent, but the tool call is not blocked, and an agent that wants to stop can stop'


def verdict(hook, event='PreToolUse'):
    """None when the command does not run a test suite itself, else (can block, reason)"""
    c = hook.get('command') or ''
    s = re.sub(r"\b((?:echo|printf|grep)\s+(?:-\S+\s+)*)('[^']*'|\"[^\"]*\")", lambda x: x[1] + 'X' * len(x[2]), c)      # words inside messages are not commands
    m = START.search(s)
    if not m: return None
    step = re.sub(r'2>&1|&>\S*', '', re.split(r';|\n|&&|\|\|', s[m.end():])[0])
    piped = re.search(r'(?<!\|)\|(?!\|)', step) and not re.search(r'pipefail|PIPESTATUS', c)
    later = c[m.end():]      # an exit 2 before the tests is about something else
    if piped and re.search(r'grep\s+-\w*q[^;\n]*(;\s*then|&&)', later) and BLOCKS.search(later): return True, 'it searches the text for a failure and then blocks'
    if piped: return False, 'the pipe hides the failure: the shell returns the exit code of the last command'
    if BLOCKS.search(later): return True, 'it returns exit code 2 or a blocking decision somewhere'
    if re.search(r'continue\\?"?\s*:\s*false', later): return False, ENDS
    if hook.get('async') and not hook.get('asyncRewake'): return False, 'it runs in the background'
    after = s[m.end():]
    if re.match(r'(?:[^;\n]|;\s*\})*?\|\|\s*(true|echo|:|exit 0|printf)', after) or re.search(r'[;\n]\s*(exit 0|true)\s*[\'"]?\s*$', after): return False, 'the failure is thrown away'
    if re.search(r'\bmake\s+(?:-\S+\s+)*test', s): return True, 'make returns 2 when a test fails'
    if hook.get('onFailure') == 'block' and event not in NO_ONFAILURE and not hook.get('asyncRewake'): return True, 'onFailure is "block"'
    return False, 'a failure returns another exit code than 2, and only 2 blocks'


def hooks(settings):
    for event, groups in (settings.get('hooks') or {}).items() if isinstance(settings, dict) and isinstance(settings.get('hooks'), dict) else ():
        for g in groups if isinstance(groups, list) else ():
            for h in (g.get('hooks') or []) if isinstance(g, dict) else ():
                if isinstance(h, dict) and isinstance(h.get('command'), str): yield event, h


def main(files):
    n = bad = 0
    for f in files:
        try: d = json.loads(pathlib.Path(f).read_text(encoding='utf-8-sig'))
        except FileNotFoundError: continue
        except ValueError as e: print(f'{f}: not valid JSON ({e})'); continue
        for event, h in hooks(d):
            v = verdict(h, event)
            if not v or event not in GATES: continue
            n += 1; bad += not v[0]
            print(f"{'can block   ' if v[0] else 'CANNOT BLOCK'}  {f}  {event}\n    {' '.join(h['command'].split())[:160]}\n    {v[1]}\n")
    print(f'{n} hooks run a test suite where a failure could block the agent, {bad} of them cannot block' if n else 'no hook here runs a test suite directly in its command')
    return 1 if bad else 0


if __name__ == '__main__':
    here = ['.claude/settings.json', '.claude/settings.local.json', str(pathlib.Path.home() / '.claude/settings.json')]
    sys.exit(main(sys.argv[1:] or here))
