#!/usr/bin/env python3
"""Separate v2 worker. Uses existing authenticated gh CLI; never passes credentials to jobs."""
import base64, datetime, hashlib, json, os, pathlib, re, subprocess, tempfile, time
ROOT=pathlib.Path.home()/".local/state/github-agent-v2"
REPO="denis-linux/ai-research-lab"
HOST="denis-supercomp"
QUEUE=f"jobs-v2/{HOST}"
RESULT=f"results-v2/{HOST}"
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def gh(*args):
    return subprocess.check_output(["gh","api",*args],timeout=60)
def get(path):
    return json.loads(gh("--method","GET",f"repos/{REPO}/contents/{path}","-f","ref=main"))
def publish(jid, data):
    payload=base64.b64encode(data).decode()
    path=f"repos/{REPO}/contents/{RESULT}/{jid}.json"
    try:
        old=json.loads(gh("--method","GET",path,"-f",f"ref=results/{HOST}"))
    except subprocess.CalledProcessError:
        old=None
    args=["--method","PUT",path,"-f",f"branch=results/{HOST}","-f",f"message=Result {jid}","-f",f"content={payload}"]
    if old: args+=["-f","sha="+old["sha"]]
    gh(*args)
def run(jid, job):
    script=job["script"]
    if not isinstance(script,str) or len(script)>65536: raise ValueError("invalid script")
    timeout=max(1,min(3600,int(job.get("timeout",300))))
    started=now()
    with tempfile.TemporaryDirectory(dir=ROOT) as d:
        p=pathlib.Path(d)
        (p/"job.sh").write_text(script)
        cmd=["bwrap","--unshare-all","--die-with-parent","--new-session","--clearenv","--ro-bind","/usr","/usr","--ro-bind","/bin","/bin","--ro-bind","/lib","/lib","--proc","/proc","--dev","/dev","--tmpfs","/tmp","--bind",d,"/work","--chdir","/work","--setenv","PATH","/usr/bin:/bin","--setenv","HOME","/work"]
        if pathlib.Path("/lib64").exists(): cmd+=["--ro-bind","/lib64","/lib64"]
        cmd+=["/bin/bash","/work/job.sh"]
        with open(p/"out","wb") as out,open(p/"err","wb") as err:
            try: rc=subprocess.run(cmd,stdout=out,stderr=err,timeout=timeout).returncode
            except subprocess.TimeoutExpired: rc=124
        def tail(name):
            with open(p/name,"rb") as f: return f.read(65536).decode(errors="replace")
        return {"job_id":jid,"host":HOST,"started":started,"finished":now(),"exit_code":rc,"stdout":tail("out"),"stderr":tail("err")}
def tick():
    for item in get(QUEUE):
        name=item["name"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}\.json",name): continue
        jid=name[:-5]
        state=ROOT/(jid+".json")
        sent=ROOT/(jid+".sent")
        if sent.exists(): continue
        if not state.exists():
            job=json.loads(base64.b64decode(get(f"{QUEUE}/{name}")["content"]))
            if job.get("version")!=2: continue
            # Reserve ID before execution; interrupted jobs are not rerun automatically.
            with state.open("x") as f: json.dump({"job_id":jid,"host":HOST,"status":"interrupted_or_running"},f)
            try: result=run(jid,job)
            except Exception as e: result={"job_id":jid,"host":HOST,"exit_code":125,"stderr":str(e)}
            tmp=state.with_suffix(".tmp")
            tmp.write_text(json.dumps(result,ensure_ascii=False))
            os.replace(tmp,state)
        publish(jid,state.read_bytes())
        sent.touch()
if __name__=="__main__":
    os.umask(0o077)
    ROOT.mkdir(parents=True,exist_ok=True)
    import fcntl
    lock=open(ROOT/"lock","w")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    while True:
        try: tick()
        except Exception as e: print(type(e).__name__,str(e),flush=True)
        time.sleep(30)
