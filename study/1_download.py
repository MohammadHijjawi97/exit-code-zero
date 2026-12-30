import json,sys,urllib.request,pathlib,hashlib
from concurrent.futures import ThreadPoolExecutor
out=pathlib.Path(sys.argv[1]); R="nebius/SWE-rebench-leaderboard-trajectories"
T=json.load(urllib.request.urlopen(f"https://huggingface.co/api/datasets/{R}/tree/main?recursive=1"))
F=[t for t in T if t['path'].endswith('.parquet')]
def g(t):
    p=out/t['path']; p.parent.mkdir(parents=True,exist_ok=True)
    if not(p.exists() and p.stat().st_size==t['size']): urllib.request.urlretrieve(f"https://huggingface.co/datasets/{R}/resolve/main/{t['path']}",p)
    h=hashlib.sha256(p.read_bytes()).hexdigest(); return h==t['lfs']['oid'],p.stat().st_size
with ThreadPoolExecutor(6) as ex: r=list(ex.map(g,F))
print(len(r),'files',sum(s for _,s in r)/1e9,'GB; checksums ok:',all(o for o,_ in r))
