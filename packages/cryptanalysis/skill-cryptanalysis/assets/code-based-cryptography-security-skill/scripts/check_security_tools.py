#!/usr/bin/env python3
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path
from tool_registry import TOOL_SPECS
from ensure_security_tools import ESTIMATOR_VERSION
from runtime_paths import resolve_project_root, resolve_tool_root


def run(argv, timeout):
    try:
        p=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=timeout,check=False)
        return p.returncode,(p.stdout or "").strip()
    except Exception as e: return None,f"{type(e).__name__}: {e}"


def find_exe(candidates, roots):
    for root in roots:
        for c in candidates:
            p=root/c
            if p.is_file() and os.access(p,os.X_OK): return str(p.resolve()),str(root)
    for c in candidates:
        p=shutil.which(c)
        if p: return p,"SANDBOX_PATH"
    return None,None


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--output")
    ap.add_argument("--timeout",type=float,default=15.0)
    ap.add_argument("--root",action="append",default=[])
    ap.add_argument("--project-root")
    ap.add_argument("--ensure",action="store_true")
    ap.add_argument("--case-dir")
    ap.add_argument("--proof-claimed",action="store_true")
    ap.add_argument("--code",action="store_true")
    args=ap.parse_args()
    project=resolve_project_root(args.project_root)
    tool_root=resolve_tool_root(project)
    if args.ensure:
        if not args.case_dir: raise SystemExit("--ensure requires --case-dir")
        installer=Path(__file__).with_name("ensure_security_tools.py")
        cmd=[sys.executable,str(installer),"--case-dir",args.case_dir,"--project-root",str(project),"--no-install"]
        if args.proof_claimed: cmd.append("--proof-claimed")
        if args.code: cmd.append("--code")
        p=subprocess.run(cmd,check=False)
        if p.returncode not in (0,2): raise SystemExit(p.returncode)
    roots=[]
    for x in args.root:
        r=Path(x).expanduser().resolve(); roots += [r/"bin"] if r.name!="bin" else [r]
    roots.append(tool_root/"bin")
    out={"project_root":str(project),"tool_root":str(tool_root),"search_roots":[str(r) for r in roots],"tools":{}}
    for tid,spec in TOOL_SPECS.items():
        if spec.get("python_module"):
            shared_roots=[Path(x).expanduser().resolve() for x in args.root]
            pys=[*(r/"venv"/"bin"/"python" for r in shared_roots),tool_root/"venv"/"bin"/"python",Path(sys.executable)]
            rec={"group":spec["group"],"capabilities":spec.get("capabilities",[]),"installed":False,"runnable":False,"executable":None,"version":None,"diagnostic":None}
            for py in pys:
                if not py.exists(): continue
                rc,text=run([str(py),"-c",f"import {spec['python_module']}; import importlib.metadata as md; print(md.version('{spec.get('distribution', spec['python_module'])}'))"],args.timeout)
                if rc==0:
                    version = text.splitlines()[0] if text else "unknown"
                    rec.update({"installed":True,"runnable":tid!="cryptographic-estimators" or version==ESTIMATOR_VERSION,"executable":str(py),"version":version})
                    if not rec["runnable"]: rec["diagnostic"]=f"expected pinned version {ESTIMATOR_VERSION}"
                    break
                rec["diagnostic"]=(text.splitlines()[-1] if text else "import failed")[:300]
            out["tools"][tid]=rec; continue
        exe,source=find_exe(spec.get("candidates",[]),roots)
        rec={"group":spec["group"],"capabilities":spec.get("capabilities",[]),"installed":bool(exe),"runnable":False,"executable":exe,"discovery_source":source,"version":None,"diagnostic":None}
        if exe:
            rc,text=run([exe]+spec.get("version_args",[]),args.timeout); rec["runnable"]=rc==0 or tid=="afl-fuzz"; rec["version"]=(text.splitlines()[0] if text else "")[:300] or None
            if not rec["runnable"]: rec["diagnostic"]=(text.splitlines()[-1] if text else "nonzero exit")[:300]
        out["tools"][tid]=rec
    text=json.dumps(out,indent=2,ensure_ascii=False)+"\n"; Path(args.output).write_text(text,encoding="utf-8") if args.output else print(text,end="")
if __name__=="__main__": main()
