"""Do patterns mean the same to `journalctl -g` as to Python's `re`? Random ones, on random lines.

usage: check/patterns.py BSYS [HOW_MANY] [SEED]      half a minute for 600
"""
import concurrent.futures as cf, os, random, re, signal, subprocess, sys, tempfile
B=sys.argv[1]; N=int(sys.argv[2]) if len(sys.argv)>2 else 600; r=random.Random(int(sys.argv[3]) if len(sys.argv)>3 else 7)
A="abcx1 -"
def atom(d):
    k=r.random()
    if k<.45: return r.choice("abcx1")
    if k<.55: return "."
    if k<.67: return r.choice(["[ab]","[^a]","[a-c1]","[^b-x ]","\\d","\\w","\\s","\\W","\\D"])
    if k<.74: return r.choice(["^","$","\\b","\\B"])
    if k<.80 and d: return "(?"+r.choice("=!")+pat(d-1)+")"
    if d: return r.choice(["(","(?:"])+pat(d-1)+")"
    return "a"
def pat(d):
    out=[]
    for _ in range(r.randint(1,3)):
        s="".join((a:=atom(d))+(r.choice(["","","","*","+","?","{2}","{1,2}","{0,1}","*?","+?","{2,}"]) if a not in("^","$","\\b","\\B") and not a.startswith("(?=") and not a.startswith("(?!") else "") for _ in range(r.randint(1,3)))
        out.append(s)
        if r.random()<.7: break
    return "|".join(out)
lines=["".join(r.choice(A) for _ in range(r.randint(1,9))) for _ in range(300)]
lines=[l for l in dict.fromkeys(lines) if l.strip()]
d=tempfile.mkdtemp(); 
with open(d+"/0000000001.log","w") as f:
    for i,l in enumerate(lines): f.write(f"2026-12-23T10:00:00.{i:06d}Z 6 u.service t[1]: {l}\n")
env=dict(os.environ,BSYS_LOG=d)
class Late(Exception): pass
def late(*_): raise Late
def one(p,ic):
    q=subprocess.run([B,"journalctl","--no-pager","-q","-o","cat","--case-sensitive="+("no" if ic else "yes"),"--grep="+p],capture_output=True,text=True,env=env,timeout=20)
    # Python tries one way after the other, and with a repeat in a repeat that can take for ever.
    signal.signal(signal.SIGALRM,late); signal.alarm(2)
    try: want=[l for l in lines if re.search(p,l,re.I if ic else 0)]
    except Late: return p,ic,0,"",None,None
    finally: signal.alarm(0)
    return p,ic,q.returncode,q.stderr.strip()[:80],q.stdout.split("\n")[:-1],want
ps=set()
while len(ps)<N: ps.add(pat(2))
bad=refused=skipped=0
with cf.ProcessPoolExecutor(os.cpu_count()) as ex:
    for p,ic,rc,err,got,want in ex.map(one,sorted(ps),[len(p)%3==0 for p in sorted(ps)],chunksize=4):
        if rc and err: refused+=1; (refused<4) and print("refused",repr(p),err); continue
        if want is None: skipped+=1; continue
        if got!=want:
            bad+=1
            if bad<8: print("DIFFERENT",repr(p),ic,"extra",[x for x in got if x not in want][:3],"missing",[x for x in want if x not in got][:3])
print(f"{N} patterns, {len(lines)} lines: {bad} different, {refused} refused, {skipped} too much for Python")
sys.exit(bad > 0)
