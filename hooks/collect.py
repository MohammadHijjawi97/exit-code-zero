"""Collect public gate files from GitHub: a random sample of workflow files, and all matching Claude Code settings files.
Needs the GitHub CLI, signed in. Takes about an hour, code search allows 10 requests a minute.
usage: collect.py OUTDIR {workflows|hooks} [N_SIZES]"""
import sys, json, time, random, subprocess, urllib.request, urllib.parse, urllib.error, pathlib
OUT = pathlib.Path(sys.argv[1]); KIND = sys.argv[2]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 60
TOK = subprocess.run(['gh', 'auth', 'token'], capture_output=True, text=True).stdout.strip()
last = [0.0]
def call(url, body=None):
    for k in range(8):
        r = urllib.request.Request(url, json.dumps(body).encode() if body else None, {'Authorization': f'Bearer {TOK}', 'Accept': 'application/vnd.github+json', 'User-Agent': 'gate-study'})
        try: return json.load(urllib.request.urlopen(r, timeout=60))
        except urllib.error.HTTPError as e:
            w = e.headers.get('Retry-After') or max(5, int(e.headers.get('X-RateLimit-Reset') or 0) - time.time() + 2 if e.headers.get('X-RateLimit-Remaining') == '0' else 15)
            if e.code == 422: return {'total_count': 0, 'items': []}
            print('wait', e.code, round(float(w)), flush=True); time.sleep(min(float(w), 90))
        except Exception as e: print('again', repr(e)[:80], flush=True); time.sleep(5)
    return {'total_count': 0, 'items': []}
def search(q, page=1):
    time.sleep(max(0, 6.6 - (time.time() - last[0]))); last[0] = time.time()
    return call('https://api.github.com/search/code?' + urllib.parse.urlencode(dict(q=q, per_page=100, page=page)))
def everything(q):
    """all results of a query with fewer than 1,000 hits, else the first 1,000 (marked)"""
    a = search(q); t = a['total_count']; it = a['items']
    for p in range(2, min(10, (t + 99) // 100) + 1): it += search(q, p)['items']
    return t, it
def texts(items):
    o = []
    for i in range(0, len(items), 40):
        b = items[i:i + 40]
        q = 'query{' + ' '.join(f'r{j}:repository(owner:{json.dumps(x["repo"].split("/")[0])},name:{json.dumps(x["repo"].split("/")[1])}){{stargazerCount isArchived pushedAt object(oid:"{x["sha"]}"){{... on Blob{{text}}}}}}' for j, x in enumerate(b)) + '}'
        d = call('https://api.github.com/graphql', {'query': q}).get('data') or {}
        for j, x in enumerate(b):
            r = d.get(f'r{j}') or {}; o.append({**x, 'stars': r.get('stargazerCount'), 'archived': r.get('isArchived'), 'pushed': r.get('pushedAt'), 'text': (r.get('object') or {}).get('text')})
    return o
f = open(OUT / f'{KIND}.jsonl', 'a', encoding='utf-8'); seen = set(); log = open(OUT / f'{KIND}_queries.jsonl', 'a')
def keep(q, t, it):
    z = [dict(repo=x['repository']['full_name'], path=x['path'], sha=x['sha'], q=q) for x in it]; z = [x for x in z if (x['repo'], x['path']) not in seen]; [seen.add((x['repo'], x['path'])) for x in z]
    for x in texts(z): f.write(json.dumps(x) + '\n')
    f.flush(); log.write(json.dumps(dict(q=q, total=t, got=len(it), new=len(z))) + '\n'); log.flush(); print(time.strftime('%H:%M:%S'), q, 'total', t, 'got', len(it), 'new', len(z), 'all', len(seen), flush=True)
if KIND == 'workflows':
    R = random.Random(11)                    # exact file sizes drawn at random; every file of that size that matches is taken
    for s in R.sample(range(300, 12000, 2), N):
        q = f'pytest path:.github/workflows size:{s}..{s + 1}'; keep(q, *everything(q))
else:
    for w in ('pytest', '"npm test"', '"npm run test"', '"cargo test"', '"go test"', 'vitest', 'jest'):
        lo = 0
        for hi in (700, 1000, 1300, 1600, 2000, 2500, 3000, 3600, 4300, 5200, 6500, 8500, 12000, 400000):
            q = f'{w} hooks filename:settings.json path:.claude size:{lo}..{hi}'; keep(q, *everything(q)); lo = hi + 1
