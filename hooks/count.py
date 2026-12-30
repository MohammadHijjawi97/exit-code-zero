"""How many public Claude Code hooks that run a test suite can block the agent when a test fails?
Reads the collected settings files as text and runs nothing. Project names are left out on purpose.
usage: python hooks/count.py hooks.jsonl      (made by collect.py)"""
import collections, csv, json, pathlib, re, sys
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent))
from check_hooks import ENDS, GATES, hooks, verdict

# read one by one: these name a test command but do not run it, or hand it to a program of their own that decides
NOT_COUNTED = re.compile(r'chains --workspace=frontend|before-stop|claude-gate|claude-hook-cli|dist/cli\.js|tmux|Auto-commit|case "\$cmd" in python\||re\.(?:search|match)\(r|test\("\(\^|=~ \^\(npm run test')
files = {}
for l in open(sys.argv[1], encoding='utf-8'):
    x = json.loads(l); files[(x['repo'], x['path'])] = x
R = []; n = commands = 0
for (repo, _), x in files.items():
    try: H = list(hooks(json.loads(x['text'])))
    except (TypeError, ValueError): continue
    n += bool(H); commands += len(H)
    R += [(repo, e, *v, ' '.join(h['command'].split())) for e, h in H for v in [verdict(h, e)] if v and not NOT_COUNTED.search(h['command'])]
print(f'{n} settings files with hooks, {commands} hook commands, {len(R)} of them run a test suite')
with open(HERE / 'counts.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f, lineterminator='\n'); w.writerow(['event', 'can_block', 'reason', 'hooks'])
    for k, c in sorted(collections.Counter(r[1:4] for r in R).items()): w.writerow([k[0], 'yes' if k[1] else 'no', k[2], c])
G = [r for r in R if r[1] in GATES]; E = [r for r in G if r[3] == ENDS]; B = [r for r in G if not r[2] and r[3] != ENDS]; T = {r[4]: r for r in G}
print(f'at an event where a hook can block: {len(G)} hooks in {len({r[0] for r in G})} projects. {len(B)} ({len(B) / len(G):.0%}) do nothing when a test fails, {len(E)} more only end the turn of the agent')
print(f'counting every command text once: {sum(not r[2] and r[3] != ENDS for r in T.values())} of {len(T)} ({sum(not r[2] and r[3] != ENDS for r in T.values()) / len(T):.0%})')
for k, c in collections.Counter(r[3] for r in B).most_common(): print(f'  {c:4} {k}')
say = [r for r in B if not re.search('No git tag', r[4]) and re.search(r'(?i)\bblock(ed)?\b\s*:|commit blocked|merge blocked|gates? failed|checks failed|fix (them |errors |all |the issues )?before', r[4]) and not re.search('report only|systemMessage', r[4])]
print(f'{len(say)} of them print that something is blocked or must be fixed first'); print(len([r for r in B if 'pipe' in r[3] and re.search(r'exit 2|"block"', r[4])]), 'have exit 2, but behind a pipe')
print('PostToolUse:', collections.Counter(r[2] for r in R if r[1] == 'PostToolUse'))
if '--show' in sys.argv:
    for r in say: print('  -', r[3][:20], '|', r[4][-140:].encode('ascii', 'replace').decode())
