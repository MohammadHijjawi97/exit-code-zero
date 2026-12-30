import json,collections,random,statistics as st
O=json.load(open('all.json',encoding='utf-8')); C=collections.Counter
ok=[t for t in O if t['scaf']!='junie']
A=[(t,x) for t in ok for x in t['runs']]
print('runs',len(ok),'with tests',sum(bool(t['runs']) for t in ok),'commands',len(A),'models',len({t['model'] for t in ok if t['runs']}),'tasks',len({t['inst'] for t in ok if t['runs']}))
print('error types',C(x['et'] for _,x in A if x['status']=='error').most_common(8))
k=lambda x:'pipe' if x['kind']=='pipe' else 'clear' if x['kind'] in('plain','and') else x['kind']
print('kinds',{a:f"{n} {n/len(A):.1%}" for a,n in C(k(x) for _,x in A).items()})
print('runs that piped at least one',sum(any(x['kind']=='pipe' for x in t['runs']) for t in ok)/sum(bool(t['runs']) for t in ok))
for nm,sel in(('all runners',lambda x:x['bad']),('pytest summary line only',lambda x:x['strict'] and x['runner']=='pytest')):
    R=[(t,x) for t,x in A if sel(x)]
    print('\n',nm,'red test runs',len(R),'recorded as success',round(sum(x['status']=='success' for _,x in R)/len(R),3))
    for g in('pipe','clear','seq','or','guarded'):
        z=[x for _,x in R if k(x)==g]; print('   ',g,len(z),'recorded as success',round(sum(x['status']=='success' for x in z)/max(1,len(z)),4))
N=[x for _,x in A if x['bad'] and k(x)!='pipe']; print('\nall failing commands without a pipe',len(N),'recorded as success',round(sum(x['status']=='success' for x in N)/len(N),4))
print('\nno verdict in the output, pytest:',{g:round(sum(not x['bad'] and not x['good'] for _,x in A if x['runner']=='pytest' and k(x)==g)/max(1,sum(x['runner']=='pytest' and k(x)==g for _,x in A)),3) for g in('pipe','clear')})
print('median output chars, pytest',{g:st.median([x['n'] for _,x in A if x['runner']=='pytest' and k(x)==g]) for g in('pipe','clear')})
Q=C((t['part'],x['status']) for t,x in A if t['scaf']=='cursor' and x['bad'] and x['kind']=='pipe'); print('\nCursor, failing and piped, by part of the data',dict(Q))
print('\nsame tool (swelike-py), by model')
M=collections.defaultdict(list)
for t,x in A:
    if t['scaf']=='swelike-py': M[t['model']].append((t['inst'],x))
B=random.Random(4)
for m,z in sorted(M.items(),key=lambda a:-sum(k(x)=='pipe' for _,x in a[1])/len(a[1])):
    by=collections.defaultdict(list); [by[i].append(x) for i,x in z]; ks=list(by); o=[]
    for _ in range(400):
        q=[x for i in(B.choice(ks) for _ in ks) for x in by[i]]; o.append(sum(k(x)=='pipe' for x in q)/len(q))
    o.sort(); red=[x for _,x in z if x['bad']]
    print(f"{m:24s} cmds {len(z):5d} tasks {len(ks):3d} piped {sum(k(x)=='pipe' for _,x in z)/len(z):6.1%} [{o[10]:.0%}-{o[389]:.0%}]  red {len(red):5d} as success {sum(x['status']=='success' for x in red)/max(1,len(red)):.0%}")
