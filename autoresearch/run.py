#!/usr/bin/env python3
"""Bounded local kernel search. Generated C is never executed outside bwrap."""
import argparse, datetime, json, math, os, pathlib, re, secrets, shutil, statistics, subprocess, tempfile, time
HERE=pathlib.Path(__file__).resolve().parent

def run(args, timeout, **kw):
    return subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, **kw)

def sandbox(work, args, timeout):
    cmd=["bwrap","--unshare-all","--die-with-parent","--new-session","--clearenv",
         "--setenv","PATH","/usr/bin:/bin","--setenv","HOME","/tmp",
         "--ro-bind","/usr","/usr","--proc","/proc","--dev","/dev","--tmpfs","/tmp"]
    for p in ("/lib","/lib64","/bin","/etc/ld.so.cache"):
        if os.path.exists(p): cmd+=["--ro-bind",p,p]
    cmd+=["--bind",str(work),"/work","--chdir","/work","--"]
    # Bound address space, output file size, CPU time and process count.
    cmd+=["/usr/bin/prlimit","--as=1073741824","--fsize=8388608","--cpu=30","--nproc=64","--"]+args
    # Capture only bounded output, including malicious candidate output.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        p=subprocess.run(cmd,stdout=out,stderr=err,timeout=timeout)
        out.seek(0);err.seek(0)
        return p.returncode,out.read(65536).decode(errors="replace"),err.read(8192).decode(errors="replace")

def evaluate(source,seeds):
    with tempfile.TemporaryDirectory(prefix="ar-") as d:
        w=pathlib.Path(d)
        (w/"candidate.c").write_text(source)
        shutil.copyfile(HERE/"harness.c",w/"harness.c")
        rc,out,err=sandbox(w,["gcc","-O3","-std=c11","-march=broadwell","-Wall","-Wextra","-Werror=implicit-function-declaration","harness.c","candidate.c","-o","bench"],30)
        if rc: raise ValueError("compile: "+err[-2000:])
        rows=[]
        for seed in seeds:
            rc,out,err=sandbox(w,["./bench",str(seed)],30)
            if rc: raise ValueError("test: "+err[-1000:])
            lines=out.strip().splitlines()
            if len(lines)!=3: raise ValueError("unexpected benchmark output")
            values=[]
            for line,n in zip(lines,[256,4096,65536]):
                size,t=line.split()
                t=float(t)
                if int(size)!=n or not math.isfinite(t) or t<=0: raise ValueError("invalid timing")
                values.append(t)
            rows.append(values)
        return [statistics.median(col) for col in zip(*rows)]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--hours",type=float,default=8)
    p.add_argument("--iterations",type=int,default=100)
    p.add_argument("--goal",default="Optimize ternary int8 dot product for Broadwell AVX2")
    p.add_argument("--out",type=pathlib.Path,default=pathlib.Path.home()/"autoresearch-runs")
    a=p.parse_args()
    if not 0<a.hours<=24 or not 1<=a.iterations<=1000: p.error("hours 0..24, iterations 1..1000")
    for tool in ("bwrap","gcc","prlimit","gpt"):
        if not shutil.which(tool): raise SystemExit("Missing "+tool)
    root=a.out.resolve()/datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    root.mkdir(parents=True)
    print("Run:",root,flush=True)
    best=(HERE/"baseline.c").read_text()
    seeds=[secrets.randbits(32) for _ in range(3)]
    baseline=evaluate(best,seeds)
    (root/"baseline.c").write_text(best)
    (root/"best.c").write_text(best)
    (root/"metadata.json").write_text(json.dumps({"goal":a.goal,"baseline_seconds":baseline,"seeds":seeds,"sizes":[256,4096,65536],"flags":"-O3 -std=c11 -march=broadwell"},indent=2))
    deadline=time.monotonic()+a.hours*3600
    history=[]
    env=os.environ.copy()
    env.setdefault("GPT_PORT","8091");env.setdefault("CTX","32768");env.setdefault("CPU_MOE","14")
    env.setdefault("EFFORT","medium");env.setdefault("TOKENS","8192");env.setdefault("THINK","0")
    def record(row):
        history.append(row)
        with (root/"history.jsonl").open("a") as f:f.write(json.dumps(row)+"\n")
        print(json.dumps(row),flush=True)
    for i in range(1,a.iterations+1):
        remaining=deadline-time.monotonic()
        if remaining<120: break
        prompt=f"""Return only one C11 fenced code block implementing int32_t dot(const int8_t *w,const int8_t *x,size_t n).
Goal: {a.goal}. Weights -1,0,1; activations -128..127; n 0..65536; unaligned pointers. Exact result.
Optimize for Intel Broadwell AVX2. No main, I/O, globals with mutable state, threads, syscalls, inline assembly, external files or timing. Use standard C or AVX2 intrinsics. Current best:
{best}
Recent measurements (seconds per call): {json.dumps(history[-3:])[:2000]}
Try a materially different optimization. Handle tails and -128 correctly."""
        row={"iteration":i}
        try:
            r=run(["gpt",prompt],min(900,remaining-60),env=env)
            if r.returncode: raise ValueError("model failed: "+r.stderr[-500:])
            m=re.fullmatch(r"\s*```(?:c|C|c11)?\s*\n(.*?)```\s*",r.stdout,re.S)
            if not m: raise ValueError("expected single fenced C block")
            candidate=m.group(1)
            if len(candidate)>24000: raise ValueError("source too large")
            (root/f"candidate-{i:04}.c").write_text(candidate)
            # Fresh seeds and paired incumbent measurement each round.
            seeds=[secrets.randbits(32) for _ in range(3)]
            old=evaluate(best,seeds);new=evaluate(candidate,seeds)
            speed=math.exp(statistics.mean(math.log(x/y) for x,y in zip(old,new)))
            accepted=speed>1.05 and all(y<=x*1.10 for x,y in zip(old,new))
            row.update(old=old,new=new,speedup=speed,accepted=accepted,seeds=seeds)
            if accepted:
                best=candidate
                (root/"best.c").write_text(best)
        except (ValueError,subprocess.TimeoutExpired,OSError) as e:
            row.update(accepted=False,error=str(e)[:2000])
        record(row)
    seeds=[secrets.randbits(32) for _ in range(5)]
    old=evaluate((HERE/"baseline.c").read_text(),seeds)
    new=evaluate(best,seeds)
    speed=math.exp(statistics.mean(math.log(x/y) for x,y in zip(old,new)))
    report={"baseline":old,"best":new,"geomean_speedup":speed,"iterations":len(history),"accepted":sum(x["accepted"] for x in history),"final_seeds":seeds}
    (root/"report.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2),flush=True)
if __name__=="__main__":main()
