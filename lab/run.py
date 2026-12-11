#!/usr/bin/env python3
"""Bounded task dispatcher for existing agents; explicit opt-in for shell execution."""
import argparse,json,os,pathlib,subprocess,time,datetime,shutil
def main():
    p=argparse.ArgumentParser()
    p.add_argument("task")
    p.add_argument("--agent",choices=["ultra","local"],default="ultra")
    p.add_argument("--timeout",type=int,default=900)
    p.add_argument("--execute",action="store_true")
    a=p.parse_args()
    if not 1<=a.timeout<=3600:p.error("timeout must be 1..3600")
    if not a.execute:p.error("Use --execute to authorize the selected agent to run commands. Ultra sends task/context to cloud.")
    cmd={"ultra":"agent-ultra","local":"gpt-agent"}[a.agent]
    if not shutil.which(cmd):p.error("Missing "+cmd)
    root=pathlib.Path.home()/"lab-runs"/datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    root.mkdir(parents=True,mode=0o700)
    rules="Work only in the current experiment directory. Do not access credentials, unrelated files, or confidential projects. No sudo, deletion of existing data, or system configuration changes. Execute necessary commands, verify actual results, report failures and evidence. Stop when done."
    (root/"task.txt").write_text(a.task)
    print(f"Agent: {cmd}; workspace: {root}",flush=True)
    env=os.environ.copy()
    env["AGENT_TIMEOUT"]=str(a.timeout)
    try:
        with (root/"output.log").open("w") as log:
            proc=subprocess.Popen([cmd,rules+"\nTask:\n"+a.task],cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            deadline=time.monotonic()+a.timeout
            while proc.poll() is None and time.monotonic()<deadline:
                print(f"Running {cmd}; log: {root/'output.log'}",flush=True)
                time.sleep(5)
            if proc.poll() is None:
                import signal
                os.killpg(proc.pid,signal.SIGKILL)
                proc.wait()
                rc=124
            else:rc=proc.returncode
        print((root/"output.log").read_text(errors="replace")[-12000:])
        print(json.dumps({"agent":cmd,"exit_code":rc,"workspace":str(root),"verified":False}))
        return rc
    except KeyboardInterrupt:
        if 'proc' in locals() and proc.poll() is None:
            import signal
            os.killpg(proc.pid,signal.SIGKILL)
            proc.wait()
        return 130
if __name__=="__main__":raise SystemExit(main())
