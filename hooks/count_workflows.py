"""Read collected GitHub workflow files as text. Nothing is run.
For each step that runs a Python test suite: is the test command piped, and does the shell of that step notice a failure on the left of the pipe?
usage: count_workflows.py workflows.jsonl      (made by collect.py)"""
import sys, json, re, collections, yaml
RUN = re.compile(r'(?:^|[\s/"\'(])(pytest|py\.test)(?=$|[\s"\')])|\bpython[\d.]*\s+-m\s+(?:pytest|unittest)\b|\b(tox|nox)\b(?!\S)')
NOT = re.compile(r'\b(pip3?|uv pip|conda|mamba|apt(-get)?|poetry add|uv add|pipx install|brew|echo|printf|which|command -v|cat|grep|sed|rm|mkdir|cp|git)\b[^|]*$')
def shell_of(step, job, wf):
    s = step.get('shell') or (((job.get('defaults') or {}).get('run') or {}).get('shell')) or (((wf.get('defaults') or {}).get('run') or {}).get('shell'))
    on = json.dumps(job.get('runs-on') or '').lower(); mx = json.dumps((job.get('strategy') or {}).get('matrix') or '').lower() if 'matrix' in on else ''
    win = 'windows' in on; both = 'windows' in mx and re.search('ubuntu|macos', mx); allwin = 'windows' in mx and not both
    if s is None:
        if win or allwin: return 'powershell', False
        if job.get('container'): return 'default in a container (sh -e)', True
        return 'default (bash -e)', True
    s = str(s).strip()
    if s in ('pwsh', 'powershell', 'cmd', 'python') or s.startswith(('pwsh', 'powershell', 'cmd', 'python')): return s.split()[0], False
    if s == 'bash': return 'shell: bash (pipefail on)', False
    if s == 'sh': return 'shell: sh', True
    if 'pipefail' in s: return 'custom with pipefail', False
    if s.startswith(('bash', 'sh', '/bin', '/usr/bin')): return 'custom, no pipefail', True
    return 'other', False
def commands(t):
    t = re.sub(r'\\\r?\n', ' ', t); t = '\n'.join(l for l in t.splitlines() if not l.strip().startswith('#')); t = re.sub(r"'[^'\n]*'|\"[^\"\n]*\"", lambda m: re.sub(r'[|;&]', '_', m[0]), t)
    return [c.strip() for c in re.split(r'\n|;|&&|\|\|', t) if c.strip()]
X = {}
for l in open(sys.argv[1], encoding='utf-8'):
    x = json.loads(l); X[(x['repo'], x['path'])] = x
rows = []; bad = 0; n = 0
for (repo, path), x in X.items():
    try: wf = yaml.load(x['text'] or '', Loader=getattr(yaml, 'CSafeLoader', yaml.SafeLoader)); jobs = wf['jobs']; assert isinstance(jobs, dict)
    except Exception: bad += 1; continue
    n += 1
    for jn, job in jobs.items():
        for i, st in enumerate((job or {}).get('steps') or [] if isinstance(job, dict) else []):
            if not isinstance(st, dict) or not isinstance(st.get('run'), str): continue
            t = st['run']; C = commands(t); hit = []
            for c in C:
                p = [q.strip() for q in re.split(r'(?<!\|)\|&?(?!\|)', c)]
                k = [q for q, y in enumerate(p) if RUN.search(y) and not NOT.search(y[:RUN.search(y).start() + 1])]
                if k: hit.append((c, k[0] < len(p) - 1, p[k[0] + 1].split()[0] if k[0] < len(p) - 1 and p[k[0] + 1] else ''))
            if not hit: continue
            sh, blind = shell_of(st, job, wf); piped = [h for h in hit if h[1]]
            guard = bool(re.search(r'pipefail|PIPESTATUS', t)); soft = st.get('continue-on-error') not in (None, False) or job.get('continue-on-error') not in (None, False) or bool(re.search(r'\|\|\s*(true|:|echo|exit 0)', t)) or bool(re.search(r'(?m)^\s*set \+e', t))
            later = bool(re.search(r'\bexit\s+(1|\$)|\bfalse\b\s*$', t))
            v = 'not piped' if not piped else 'piped, the shell notices' if not blind else 'piped, guarded in the script' if guard else 'piped, failure allowed on purpose' if soft else 'piped, output checked afterwards' if later else 'PIPED, FAILURE HIDDEN'
            rows.append(dict(repo=repo, path=path, stars=x['stars'], pushed=x['pushed'], archived=x['archived'], job=str(jn), step=st.get('name') or '', index=i, shell=sh, verdict=v, into=piped[0][2] if piped else '', command=(piped or hit)[0][0]))
W = lambda f: len({(r['repo'], r['path']) for r in rows if f(r)}); Rn = lambda f: len({r['repo'] for r in rows if f(r)})
print('files', len(X), 'not readable', bad, '| with a test step', W(lambda r: 1), 'files', Rn(lambda r: 1), 'repositories,', len(rows), 'steps')
for v, c in collections.Counter(r['verdict'] for r in rows).most_common(): print(f'{v:40} steps {c:5}  files {W(lambda r: r["verdict"] == v):5}  repositories {Rn(lambda r: r["verdict"] == v):5}')
print('piped into', collections.Counter(r['into'] for r in rows if r['into']).most_common(12)); print('hidden, piped into', collections.Counter(r['into'] for r in rows if r['verdict'].isupper()).most_common(8))
