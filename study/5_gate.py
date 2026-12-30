"""What a gate that trusts the last test command's status would let through; and reds before/after the first edit. usage: 5_gate.py DATA"""
import json,collections,sys,re,pathlib,random,pyarrow.parquet as pq
from concurrent.futures import ProcessPoolExecutor
C=collections.Counter
ED=re.compile(r"str_replace|insert_line|\bedit\b|write_file|create_file|apply_patch|\bsed -i|cat\s*>+|tee |write_text|\.write\(|open\([^)]*['\"]w",re.I)
def first(p):
    o={}
    f=pq.ParquetFile(p)
    for b in f.iter_batches(batch_size=16):
        for r in b.to_pylist():
            try: ev=json.loads(r['trajectory'])['events']
            except Exception: continue
            o[r['trajectory_id']]=next((i for i,e in enumerate(ev) if e['type']=='tool_call' and ((e.get('tool') or '').lower() in('edit','write','multiedit','file_change','apply_patch','str_replace_editor') or ED.search(json.dumps(e.get('input') or '')))),10**9)
    return o
if __name__=='__main__':
    O=json.load(open('all.json',encoding='utf-8')); ok=[t for t in O if t['scaf'] not in('cursor','junie') and t['runs']]
    L=[(t,t['runs'][-1]) for t in ok]; R=[(t,x) for t,x in L if x['bad']]; H=[(t,x) for t,x in R if x['status']=='success']
    print('runs with tests',len(ok),'ended on a failing test command',len(R),'recorded as success',len(H),f"{len(H)/len(R):.1%}")
    ks=collections.defaultdict(list); [ks[t['inst']].append(x['status']=='success') for t,x in R]; k=list(ks); B=random.Random(2); o=[]
    for _ in range(3000):
        s=[v for i in(B.choice(k) for _ in k) for v in ks[i]]; o.append(sum(s)/len(s))
    o.sort(); print('95%',round(o[75],3),round(o[2924],3),'tasks',len(k)); print('of the hidden ones, official tests not solved',f"{sum(not t['resolved'] for t,_ in H)/len(H):.0%}",'| all runs not solved',f"{sum(not t['resolved'] for t in ok)/len(ok):.0%}")
    E={}
    with ProcessPoolExecutor(10) as ex:
        for d in ex.map(first,sorted(pathlib.Path(sys.argv[1]).rglob('*.parquet'))): E|=d
    h=[(t,x) for t in ok for x in t['runs'] if x['bad'] and x['status']=='success']
    print('hidden reds',len(h),'after the first edit of any file',f"{sum(x['i']>E[t['tid']] for t,x in h)/len(h):.0%}")
