#!/usr/bin/env python3
"""Bounded local kernel search. Generated C is never executed outside bwrap."""
import argparse, datetime, json, math, os, pathlib, re, secrets, shutil, statistics, subprocess, tempfile, time, threading, urllib.request, urllib.error
HERE=pathlib.Path(__file__).resolve().parent

def log(message):
    print(f"[{datetime.datetime.now():%H:%M:%S}] {message}",flush=True)

def run(args, timeout, **kw):
    started=time.monotonic()
    stop=threading.Event()
    def heartbeat():
        while not stop.wait(10):
            log(f"GPT request pending: {time.monotonic()-started:.0f}s / {timeout:.0f}s timeout")
    worker=threading.Thread(target=heartbeat,daemon=True)
    worker.start()
    try:
        # Keep stdout clean for C parsing; expose client status on stderr.
        return subprocess.run(args,text=True,stdout=subprocess.PIPE,stderr=None,timeout=timeout,**kw)
    finally:
        stop.set()
        worker.join()
        log(f"GPT request ended after {time.monotonic()-started:.1f}s")

def cloud(model,prompt,timeout):
    started=time.monotonic()
    stop=threading.Event()
    def heartbeat():
        while not stop.wait(10):
            log(f"{model}: waiting {time.monotonic()-started:.0f}s")
    worker=threading.Thread(target=heartbeat,daemon=True)
    worker.start()
    try:
        starter=pathlib.Path.home()/"bin/gigachat-start"
        subprocess.run([str(starter)],check=True,timeout=min(60,timeout),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        key=(pathlib.Path.home()/"gigachat-gateway/proxy.key").read_text().strip()
        payload={"model":model,"messages":[{"role":"system","content":"You are a C11 performance researcher. Return only a single fenced C code block. No tools."},{"role":"user","content":prompt}],"temperature":0.3,"stream":False,"max_tokens":4096}
        req=urllib.request.Request("http://127.0.0.1:8090/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=min(180,timeout)) as response:
            result=json.load(response)
        choice=result["choices"][0]
        if choice.get("finish_reason")=="length": raise ValueError("cloud token limit")
        return choice["message"]["content"]
    except (OSError,ValueError,KeyError,IndexError,TypeError,subprocess.SubprocessError) as e:
        raise ValueError(f"{model} request failed: {type(e).__name__} {getattr(e,'code','')}") from None
    finally:
        stop.set()
        worker.join()
        log(f"{model}: request ended after {time.monotonic()-started:.1f}s")

def extract(answer):
    if not isinstance(answer,str): raise ValueError("empty model response")
    m=re.fullmatch(r"\s*```(?:c|C|c11)?\s*\n(.*?)```\s*",answer,re.S)
    if not m: raise ValueError("expected single fenced C block")
    candidate=m.group(1)
    if len(candidate)>24000: raise ValueError("source too large")
    return candidate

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

def evaluate(source,seeds,label="benchmark"):
    log(f"{label}: compiling C11 (-O3 -march=broadwell)")
    with tempfile.TemporaryDirectory(prefix="ar-") as d:
        w=pathlib.Path(d)
        (w/"candidate.c").write_text(source)
        shutil.copyfile(HERE/"harness.c",w/"harness.c")
        rc,out,err=sandbox(w,["gcc","-O3","-std=c11","-march=broadwell","-Wall","-Wextra","-Werror=implicit-function-declaration","harness.c","candidate.c","-o","bench"],30)
        if rc: raise ValueError("compile: "+err[-2000:])
        log(f"{label}: compilation OK")
        rows=[]
        for index,seed in enumerate(seeds,1):
            log(f"{label}: correctness + timing {index}/{len(seeds)}")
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
        result=[statistics.median(col) for col in zip(*rows)]
        log(f"{label}: passed; median ns/call = {[round(t*1e9,1) for t in result]}")
        return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--hours",type=float,default=8)
    p.add_argument("--iterations",type=int,default=100)
    p.add_argument("--goal",default="Optimize ternary int8 dot product for Broadwell AVX2")
    p.add_argument("--out",type=pathlib.Path,default=pathlib.Path.home()/"autoresearch-runs")
    p.add_argument("--mode",choices=["hybrid","local"],default="hybrid")
    a=p.parse_args()
    if not 0<a.hours<=24 or not 1<=a.iterations<=1000: p.error("hours 0..24, iterations 1..1000")
    for tool in ("bwrap","gcc","prlimit","gpt"):
        if not shutil.which(tool): raise SystemExit("Missing "+tool)
    root=a.out.resolve()/datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    root.mkdir(parents=True)
    log(f"Run: {root}")
    log(f"Goal: {a.goal}")
    log(f"Budget: {a.hours} hours / {a.iterations} iterations")
    log(f"Mode: {a.mode}; hybrid sends experimental code, goal and timings to GigaChat")
    log("Starting baseline; sandbox enabled")
    best=(HERE/"baseline.c").read_text()
    seeds=[secrets.randbits(32) for _ in range(3)]
    baseline=evaluate(best,seeds,"baseline")
    (root/"baseline.c").write_text(best)
    (root/"best.c").write_text(best)
    (root/"metadata.json").write_text(json.dumps({"goal":a.goal,"baseline_seconds":baseline,"seeds":seeds,"sizes":[256,4096,65536],"flags":"-O3 -std=c11 -march=broadwell"},indent=2))
    deadline=time.monotonic()+a.hours*3600
    history=[]
    env=os.environ.copy()
    env.setdefault("GPT_PORT","8091");env.setdefault("CTX","32768");env.setdefault("CPU_MOE","14")
    env.setdefault("EFFORT","low");env.setdefault("TOKENS","2048");env.setdefault("THINK","0")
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
        log(f"Iteration {i}/{a.iterations}; remaining {remaining/60:.1f} min")
        log("Requesting candidate from "+("GigaChat-3-Ultra" if a.mode=="hybrid" else "local GPT"))
        row={"iteration":i}
        try:
            candidate=None
            if a.mode=="hybrid":
                try:
                    candidate=extract(cloud("GigaChat-3-Ultra",prompt,min(180,remaining-60)))
                    row["generator"]="GigaChat-3-Ultra"
                except ValueError as e:
                    log(str(e)+"; falling back to local GPT")
            if candidate is None:
                r=run(["gpt",prompt],min(900,max(1,deadline-time.monotonic()-60)),env=env)
                if r.returncode: raise ValueError(f"model failed: exit {r.returncode}")
                candidate=extract(r.stdout)
                row["generator"]="local GPT"
            (root/f"candidate-{i:04}.c").write_text(candidate)
            # Fresh seeds and paired incumbent measurement each round.
            seeds=[secrets.randbits(32) for _ in range(3)]
            log(f"Candidate saved: candidate-{i:04}.c")
            old=evaluate(best,seeds,"incumbent")
            try:
                new=evaluate(candidate,seeds,"candidate")
            except ValueError as e:
                if a.mode!="hybrid" or not str(e).startswith("compile:") or deadline-time.monotonic()<120: raise
                log("Compilation failed; requesting one Lightning repair")
                repaired=extract(cloud("GigaChat-3-Lightning",prompt+"\nRepair this candidate:\n"+candidate+"\nCompiler diagnostics:\n"+str(e),min(180,deadline-time.monotonic()-60)))
                (root/f"candidate-{i:04}-repair.c").write_text(repaired)
                row["repair"]="GigaChat-3-Lightning"
                new=evaluate(repaired,seeds,"repaired candidate")
                candidate=repaired
            speed=math.exp(statistics.mean(math.log(x/y) for x,y in zip(old,new)))
            accepted=speed>1.05 and all(y<=x*1.10 for x,y in zip(old,new))
            row.update(old=old,new=new,speedup=speed,accepted=accepted,seeds=seeds)
            if accepted:
                best=candidate
                (root/"best.c").write_text(best)
        except (ValueError,subprocess.TimeoutExpired,OSError) as e:
            row.update(accepted=False,error=str(e)[:2000])
        if "error" in row:
            log("REJECTED: "+row["error"])
        else:
            log(f"{'ACCEPTED' if row['accepted'] else 'REJECTED'}: speedup {row['speedup']:.3f}x")
        record(row)
    seeds=[secrets.randbits(32) for _ in range(5)]
    log("Final validation with fresh seeds")
    old=evaluate((HERE/"baseline.c").read_text(),seeds,"final baseline")
    new=evaluate(best,seeds,"final best")
    speed=math.exp(statistics.mean(math.log(x/y) for x,y in zip(old,new)))
    report={"baseline":old,"best":new,"geomean_speedup":speed,"iterations":len(history),"accepted":sum(x["accepted"] for x in history),"final_seeds":seeds}
    (root/"report.json").write_text(json.dumps(report,indent=2))
    log(f"Finished. Report: {root / 'report.json'}")
    print(json.dumps(report,indent=2),flush=True)
if __name__=="__main__":main()
