"""Every test command in the logs: was the exit code hidden, did the output show a failure, what did the harness record?
usage: runs.py DATA OUT"""
import sys,json,re,ast,pathlib,collections,pyarrow.parquet as pq
from concurrent.futures import ProcessPoolExecutor
from extract import txt
RUN=re.compile(r"(?:^|[\s;&|(/'\"])(pytest|py\.test|cargo\s+(?:\+\S+\s+)?(?:nextest\s+run|test)|go\s+test|(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?test\S*|(?:npx\s+|pnpm\s+exec\s+|bunx\s+)?(?:jest|vitest)\b|mvn\w*\s[^|;&]*\b(?:test|verify)|\.?/?gradlew?\s[^|;&]*test)(?=$|[\s;&|)'\"])")
def strip(c):
    c=re.sub(r"<<-?\s*(['\"]?)(\w+)\1.*?\n\2\b",' HEREDOC ',c,flags=re.S)
    return re.sub(r'\\\n',' ',c)
def split(c):
    """top-level tokens: list of (segment, operator that follows)"""
    o=[];b='';q=None;i=0;d=0
    while i<len(c):
        x=c[i]
        if q:
            b+=x
            if x=='\\' and q=='"' and i+1<len(c): b+=c[i+1]; i+=1
            elif x==q: q=None
        elif x in '\'"': q=x; b+=x
        elif x=='\\' and i+1<len(c): b+=x+c[i+1]; i+=1
        elif x=='(' : d+=1; b+=x
        elif x==')' : d=max(0,d-1); b+=x
        elif d==0 and c[i:i+2] in('||','&&'): o.append((b,c[i:i+2])); b=''; i+=1
        elif d==0 and x=='|': o.append((b,'|')); b=''; i+=(c[i+1:i+2]=='&')
        elif d==0 and x==';' or d==0 and x=='\n': o.append((b,';')); b=''
        elif d==0 and x=='&' and not (b.endswith('>') or c[i+1:i+2]=='>'): o.append((b,'&')); b=''
        else: b+=x
        i+=1
    o.append((b,'')); return [(s.strip(),p) for s,p in o if s.strip()]
def classify(cmd):
    c=strip(cmd); m=re.match(r"""^\s*(?:/bin/)?(?:ba)?sh\s+-l?c\s+(['"])(.*)\1\s*$""",c,re.S)
    if m: c=m[2]
    T=split(c); H=[i for i,(s,_) in enumerate(T) if RUN.search(' '+re.sub(r"(['\"]).*?\1",'Q',s) if not s.startswith('(') else s) and not re.match(r'(pip|uv pip|apt|which|grep|rg|cat|echo|find|ls|sed|git|conda|command)\b',s)]
    if not H: return None
    i=H[-1]; s,op=T[i]; runner=re.sub(r'\s+',' ',RUN.search(' '+s)[1]).split(' ')[0]
    if re.search(r'pipefail|PIPESTATUS|pipestatus',c): return runner,'guarded',''
    if op=='|':
        f=[]; j=i+1
        while j<len(T):
            f.append(re.split(r'\s',T[j][0])[0])
            if T[j][1]!='|': break
            j+=1
        return runner,'pipe',f
    rest=T[i+1:]
    if op=='||': return runner,'or',''
    if op in(';','&'): return (runner,'seq','') if rest else (runner,'plain','')
    if op=='&&': return runner,'and',''
    return runner,'plain',''

BAD=re.compile(r"(?m)(^=+ .*?\b[1-9]\d* (?:failed|errors?)\b.* in [\d.]+|^(?:\d+ \w+, )*[1-9]\d* (?:failed|errors?)\b.* in [\d.]+|^ {4,}[1-9]\d* failed$|^test result: FAILED|^error: test failed|^error: could not compile|^--- FAIL: |^FAIL\t\S+|^FAIL$|^\s*Tests:?\s+(?:\d+ \w+[,| ]+)*[1-9]\d* failed|^\[\w+\]\s+Tests run: \d+, (?:Failures: [1-9]|Failures: 0, Errors: [1-9])|BUILD FAILURE$|^BUILD FAILED)")
GOOD=re.compile(r"(?m)(^=*.*?\b[1-9]\d* passed\b|^test result: ok|^ok\s+\S+|^PASS\b|^\s*Tests:?\s+.*?[1-9]\d* passed|Tests run:.*?Failures: 0, Errors: 0|BUILD SUCCESS)")
STRICT=re.compile(r"(?m)(^=+ .*?\b[1-9]\d* (?:failed|errors?)\b.* in [\d.]+|^[1-9]\d* failed\b.* in [\d.]+|^(?:.*, )?[1-9]\d* errors? in [\d.]+)")
COLOUR=re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|(?<![\w\])])\[(?:\d{1,3}(?:;\d{1,3})*)?m")   # with or without the escape character
NOTEST=re.compile(r"(?:^|\s)(?:--version|--help|-h|-V|--collect-only|--co|--fixtures|--markers|--no-run)(?=\s|$)|(?:^|\s)install(?=\s|$)|\b(?:uv|yarn|pnpm|bun|poetry)\s+add\b")
def runs_tests(cmd):
    """False for commands that name a test runner but run no test, such as pytest --version"""
    c=strip(cmd); m=re.match(r"""^\s*(?:/bin/)?(?:ba)?sh\s+-l?c\s+(['"])(.*)\1\s*$""",c,re.S)
    if m: c=m[2]
    H=[s for s,_ in split(c) if RUN.search(' '+re.sub(r"(['\"]).*?\1",'Q',s) if not s.startswith('(') else s) and not re.match(r'(pip|uv pip|apt|which|grep|rg|cat|echo|find|ls|sed|git|conda|command)\b',s)]
    s=re.split(r'\s(?:mvnw?|\S*gradlew?)\s',' '+H[-1])[0] if re.search(r'mvn|gradle',H[-1]) else H[-1]
    return not NOTEST.search(s)
def body(q):
    c=q.get('content')
    if isinstance(c,dict):      # Cursor nests the result: content.success or content.failure
        for k in ('success','failure'):
            if isinstance(c.get(k),dict) and 'exitCode' in c[k]: return c[k].get('interleavedOutput') or (c[k].get('stdout') or '')+(c[k].get('stderr') or '')
    t=txt(c); e=q.get('error')
    if t.strip() or not e: return t
    try: d=ast.literal_eval(e) if isinstance(e,str) else e
    except Exception:
        try: d=json.loads(e)
        except Exception: return str(e)
    return txt(d.get('output') or d.get('stdout') or '')+txt(d.get('stderr') or '') if isinstance(d,dict) else str(d)
def etype(q):
    m=re.search(r"'type': '(\w+)'",str(q.get('error') or '')); return m[1] if m else None
def work(p):
    out=[]; f=pq.ParquetFile(p)
    for b in f.iter_batches(batch_size=16):
        for r in b.to_pylist():
            try: ev=json.loads(r['trajectory'])['events']
            except Exception: continue
            R={e.get('tool_call_id'):e for e in ev if e['type']=='tool_result'}; L=[]
            for i,e in enumerate(ev):
                if e['type']!='tool_call': continue
                inp=e.get('input') or {}; c=inp.get('command') if isinstance(inp,dict) else None
                if isinstance(c,list): c=c[-1] if c else None
                if not isinstance(c,str) or not RUN.search(' '+c): continue
                k=classify(c); q=R.get(e.get('tool_call_id'))
                if not k or not q or not runs_tests(c): continue
                t=COLOUR.sub('',body(q))
                L.append(dict(i=i,cmd=c[:600],runner=k[0],kind=k[1],filt=k[2],status=q.get('status'),code=q.get('exit_code'),et=etype(q),bad=bool(BAD.search(t)),strict=bool(STRICT.search(t)),good=bool(GOOD.search(t)),n=len(t),out=t[-700:]))
            fm=[txt(e.get('content')) for e in ev if e['type'] in('assistant_message','final_message','agent_step') and txt(e.get('content')).strip()]
            out.append(dict(tid=r['trajectory_id'],inst=r['instance_id'],lang=r['programming_language'],model=r['canonical_model'],scaf=r['scaffold'],part=next((x for x in pathlib.Path(p).parts if x.startswith(('python_','multilingual_'))),''),resolved=r['resolved'],ex=r['exit_status'],n=len(ev),runs=L,final=fm[-1][-5000:] if fm else ''))
    return out
if __name__=='__main__':
    P=sorted(pathlib.Path(sys.argv[1]).rglob('*.parquet')); O=[]
    with ProcessPoolExecutor(10) as ex:
        for o in ex.map(work,P): O+=o
    json.dump(O,open(sys.argv[2],'w',encoding='utf-8'))
    A=[(t,x) for t in O for x in t['runs']]; C=collections.Counter
    print('agent runs',len(O),'with a test command',sum(bool(t['runs']) for t in O),'test commands',len(A))
    print('scaffold x status',C((t['scaf'],x['status']) for t,x in A))
    print('kind',C(x['kind'] for _,x in A)); print('runner',C(x['runner'] for _,x in A).most_common(12))
    print('last filter',C(x['filt'][-1] for _,x in A if x['kind']=='pipe').most_common(12))
    for s in sorted({t['scaf'] for t in O}):
        Z=[x for t,x in A if t['scaf']==s and x['runner']=='pytest' and x['strict']]
        print(s,'pytest red by summary line:',{k:dict(C(x['status'] for x in Z if x['kind']==k)) for k in('plain','and','pipe','seq','or','guarded')})
