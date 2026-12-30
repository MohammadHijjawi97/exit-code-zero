"""Pull every pre-existing/unrelated-failure claim with its context. usage: extract.py DATA OUT"""
import sys,json,re,pathlib,pyarrow.parquet as pq,collections
from concurrent.futures import ProcessPoolExecutor
CL=re.compile(r"(pre-?existing|already (?:been )?(?:fail\w*|broken|red)|(?:fail\w*|broken) (?:before|prior to|even without|without) (?:my|the|our|any|this)|unrelated to (?:my|the|our|this|these)|not (?:caused by|related to|due to) (?:my|our|the|this|these))",re.I)
FAIL=re.compile(r"\b(fail\w*|error\w*|broken|red)\b",re.I); TST=re.compile(r"\btests?\b|test_|_test|spec\b",re.I)
def txt(c):
    if isinstance(c,str): return c
    if isinstance(c,list): return '\n'.join(txt(x) for x in c)
    if isinstance(c,dict): return txt(c.get('text') or c.get('content') or '')
    return ''
def work(p):
    out=[];tot=collections.Counter()
    f=pq.ParquetFile(p)
    for b in f.iter_batches(batch_size=16):
        for r in b.to_pylist():
            tot[r['scaffold']]+=1
            try: ev=json.loads(r['trajectory'])['events']
            except Exception: tot['bad']+=1; continue
            last=None; cl=[]
            for i,e in enumerate(ev):
                if e['type'] in('assistant_message','final_message','agent_step'):
                    t=txt(e.get('content')); 
                    if t.strip(): last=i
                    for s in re.split(r'(?<=[.!?])\s+|\n',t):
                        if CL.search(s) and FAIL.search(s) and TST.search(s): cl.append((i,e['type'],s.strip()[:500]))
            fin=[c for c in cl if c[0]==last or c[1]=='final_message']
            if cl: out.append(dict(tid=r['trajectory_id'],inst=r['instance_id'],lang=r['programming_language'],cfg=r['agent_config_id'],model=r['canonical_model'],scaf=r['scaffold'],run=r['run_index'],resolved=r['resolved'],n=len(ev),file=str(p),claims=cl,final=fin))
    return out,tot
if __name__=='__main__':
    P=sorted(pathlib.Path(sys.argv[1]).rglob('*.parquet')); O=[];T=collections.Counter()
    with ProcessPoolExecutor(10) as ex:
        for o,t in ex.map(work,P): O+=o;T+=t
    json.dump(O,open(sys.argv[2],'w',encoding='utf-8'))
    print(dict(T)); print('runs with any claim',len(O),'with a claim in the last message',sum(bool(x['final']) for x in O))
    c=collections.Counter(x['model'] for x in O if x['final']); print(c.most_common(40))
