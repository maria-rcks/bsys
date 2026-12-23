import sys; sys.path.insert(0,'/home/user/bsys/bench'); case=sys.argv[1]; names=sys.argv[2:]; sys.argv=['x']
import inits, tempfile, subprocess
from concurrent.futures import ThreadPoolExecutor
def f(i):
    d=tempfile.mkdtemp()
    subprocess.run(["qemu-img","create","-q","-f","qcow2","-F","raw","-b","/tmp/bvm/disk.img",d+"/disk"],check=True)
    r,t=inits.boot("/tmp/bvm",d+"/disk",i,case,35)
    return i,r,t
with ThreadPoolExecutor(4) as p:
    for i,r,t in p.map(f,names or inits.INITS): print("=====",i,r,"\n",t[-1500:] if r.get("off",-1)<0 or r.get("boot_missing") else t[-120:])
