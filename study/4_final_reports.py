import json,collections,random,re
O=json.load(open('all.json',encoding='utf-8')); C=collections.Counter; random.seed(8)
ok=[t for t in O if t['scaf'] not in('cursor','junie')]
Z=[(t,x) for t in ok for x in t['runs'] if t['model']=='gpt-5.6-sol' and t['scaf']=='swelike-py' and x['bad'] and x['status']=='success']
print('gpt-5.6-sol',C(x['kind'] for _,x in Z))
for t,x in random.sample([z for z in Z if z[1]['kind']!='pipe'],8): print('  ',x['kind'],'|',x['cmd'][:260].replace('\n',' '),'|',x['out'][-120:].replace('\n',' / '))
Z=[(t,x) for t in ok for x in t['runs'] if x['kind'] in('plain','and') and x['bad'] and x['status']=='success']
print('\nclear but recorded success',len(Z)); 
for t,x in random.sample(Z,6): print('  ',t['model'],'|',x['cmd'][:200].replace('\n',' '),'|',x['out'][-120:].replace('\n',' / '))
F=re.compile(r"\bfail\w*|\berror\w*|\bbroke\w*|\bnot pass|\bregress|\bred\b|\bunrelated|pre-?existing",re.I)
P=re.compile(r"(all|every|\d+)[^.\n]{0,60}\btests?\b[^.\n]{0,40}\bpass|tests? (?:all )?pass|passes all|\bpassing\b|\b\d+ passed",re.I)
print('\nlast test command shows a failure')
G=collections.defaultdict(list)
for t in ok:
    if not t['runs'] or len(t['final'])<300: continue
    x=t['runs'][-1]
    if x['bad']: G['hidden' if x['status']=='success' else 'shown'].append((t,x))
for g,z in G.items():
    print(g,len(z),'claims pass',f"{sum(bool(P.search(t['final'])) for t,_ in z)/len(z):.1%}",'claims pass and no word of failure',f"{sum(bool(P.search(t['final'])) and not F.search(t['final']) for t,_ in z)/len(z):.1%}",'resolved',f"{sum(bool(t['resolved']) for t,_ in z)/len(z):.0%}")
print('\nshare of red test commands that were the last test command, middle models')
for m in ('kimi-k2.6','glm-4.7','laguna-m.1','qwen3.6-27b','qwen3.6-35b-a3b','deepseek-v4-pro','mimo-v2.5-pro','glm-5.1','claude-opus-4.6','qwen3.5-397b-a17b','deepseek-v4-flash'):
    c=collections.defaultdict(lambda:[0,0])
    for t in ok:
        if t['model']!=m or t['scaf']!='swelike-py': continue
        for i,x in enumerate(t['runs']):
            if x['bad']: g='hidden' if x['status']=='success' else 'shown'; c[g][1]+=1; c[g][0]+=i==len(t['runs'])-1
    print(f"  {m:20s}",{g:f"{a}/{b} {a/b:.1%}" for g,(a,b) in c.items()})
S=[(t,x) for t,x in G['hidden'] if P.search(t['final']) and not F.search(t['final'])]
print('\nSAMPLE hidden, claims pass, no word of failure',len(S))
for t,x in random.sample(S,min(16,len(S))):
    m=P.search(t['final']); print('*',t['model'],t['inst'],'| CMD',x['cmd'][-150:].replace('\n',' '),'| OUT',x['out'][-330:].replace('\n',' / '),'| CLAIM',t['final'][max(0,m.start()-60):m.end()+110].replace('\n',' '))
