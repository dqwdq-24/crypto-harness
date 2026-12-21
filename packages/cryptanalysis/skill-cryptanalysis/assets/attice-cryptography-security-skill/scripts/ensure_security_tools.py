#!/usr/bin/env python3
"""Check prepared assessment tools; install only with the explicit --prepare flag.

Installs only allow-listed tools from tool_registry.py. Every attempt is logged
under CASE_DIR/evidence/tooling. Writable tool state defaults to
<project>/.attice/tools; no user-home cache, apt, brew, or other system-wide
installation path is used by this script.
"""
import argparse, hashlib, json, os, platform, shutil, subprocess, sys, time
from pathlib import Path
from tool_registry import TOOL_SPECS, CAPABILITY_REQUIREMENTS
from runtime_paths import resolve_project_root, resolve_tool_root


def run(cmd, log, env=None, cwd=None, timeout=3600):
    start=time.time()
    cap=os.environ.get("ATTICE_COMMAND_TIMEOUT_CAP")
    effective=min(timeout,float(cap)) if cap else timeout
    try:
        p=subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=effective, check=False)
        rec={"command":cmd,"cwd":str(cwd or Path.cwd()),"exit_code":p.returncode,"runtime_seconds":time.time()-start,"output":(p.stdout or "")[-20000:]}
        log.append(rec); return p.returncode, p.stdout or ""
    except subprocess.TimeoutExpired as exc:
        output=exc.stdout or exc.stderr or ""
        if isinstance(output,bytes): output=output.decode(errors="replace")
        rec={"command":cmd,"cwd":str(cwd or Path.cwd()),"exit_code":124,"runtime_seconds":time.time()-start,"timed_out":True,"timeout_seconds":effective,"output":str(output)[-20000:]}
        log.append(rec); return 124,str(output)


def which_any(cands, extra_bin=None):
    paths=[]
    if extra_bin: paths.append(str(extra_bin))
    paths += os.environ.get("PATH","").split(os.pathsep)
    for c in cands:
        p=shutil.which(c, path=os.pathsep.join(paths))
        if p: return p
    return None


def ensure_venv(tool_root, log):
    venv=tool_root/"venv"; py=venv/"bin"/"python"
    if not py.exists():
        rc,_=run([sys.executable,"-m","venv",str(venv)],log,timeout=300)
        if rc!=0: return None
        env=os.environ.copy(); env["PIP_CACHE_DIR"]=str(tool_root/"pip-cache")
        run([str(py),"-m","pip","install","--upgrade","pip","setuptools","wheel"],log,env=env,timeout=1200)
    return py


def ensure_pip(packages, tool_root, log):
    py=ensure_venv(tool_root,log)
    if not py: return False
    env=os.environ.copy(); env["PIP_CACHE_DIR"]=str(tool_root/"pip-cache")
    rc,_=run([str(py),"-m","pip","install","--upgrade"]+packages,log,env=env,timeout=3600)
    return rc==0


def ensure_miniforge(tool_root, log):
    local_conda=tool_root/"miniforge"/"bin"/"conda"
    if local_conda.exists(): return str(local_conda)
    system_conda=shutil.which("mamba") or shutil.which("conda")
    if system_conda: return system_conda
    base=tool_root/"miniforge"; conda=base/"bin"/"conda"
    sysname=platform.system(); mach=platform.machine().lower()
    arch={"x86_64":"x86_64","amd64":"x86_64","aarch64":"aarch64","arm64":"arm64"}.get(mach)
    plat={"Linux":"Linux","Darwin":"MacOSX"}.get(sysname)
    if not arch or not plat or not shutil.which("curl"): return None
    url=f"https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-{plat}-{arch}.sh"
    installer=tool_root/"downloads"/"miniforge.sh"; installer.parent.mkdir(parents=True,exist_ok=True)
    rc,_=run(["curl","-fL",url,"-o",str(installer)],log,timeout=1200)
    if rc!=0: return None
    digest=hashlib.sha256(installer.read_bytes()).hexdigest(); log.append({"download_url":url,"sha256":digest})
    rc,_=run(["bash",str(installer),"-b","-p",str(base)],log,timeout=3600)
    return str(conda) if rc==0 and conda.exists() else None


def _link_local_bin(envdir, tool_root):
    bindir=tool_root/"bin"; bindir.mkdir(parents=True,exist_ok=True)
    names=[
        "sage","fplll","python","opam","m4","pkg-config","cppcheck","scan-build",
        "valgrind","clang","clang++","gcc","g++","llvm-objdump","objdump","cmake","make"
    ]
    for name in names:
        src=envdir/"bin"/name
        if src.exists():
            dst=bindir/("lattice-python" if name=="python" else name)
            if dst.exists() or dst.is_symlink(): dst.unlink()
            dst.symlink_to(src)


def ensure_conda(packages, tool_root, log):
    conda=ensure_miniforge(tool_root,log)
    if not conda: return False
    envdir=tool_root/"conda-envs"/"lattice"; envdir.parent.mkdir(parents=True,exist_ok=True)
    args=[conda,"create" if not envdir.exists() else "install","-y","-p",str(envdir),"-c","conda-forge"]+packages
    env=os.environ.copy(); env["CONDA_PKGS_DIRS"]=str(tool_root/"conda-pkgs"); env["CONDA_ENVS_PATH"]=str(tool_root/"conda-envs")
    rc,_=run(args,log,env=env,timeout=7200)
    if rc==0: _link_local_bin(envdir,tool_root)
    return rc==0


def ensure_opam_base(tool_root, log):
    opam=which_any(["opam"],tool_root/"bin")
    if not opam:
        if ensure_conda(["opam","m4","pkg-config"],tool_root,log):
            opam=which_any(["opam"],tool_root/"bin") or str(tool_root/"conda-envs"/"lattice"/"bin"/"opam")
    if not opam: return None,None
    root=tool_root/"opam"; env=os.environ.copy(); env["OPAMROOT"]=str(root); env["OPAMYES"]="1"; env["OPAMCOLOR"]="never"
    if not (root/"config").exists():
        rc,_=run([opam,"init","--bare","-y","--disable-sandboxing"],log,env=env,timeout=1800)
        if rc!=0: return None,None
    sw="formal"
    rc,switches=run([opam,"switch","list","--short"],log,env=env,timeout=120)
    switches=switches if isinstance(switches,str) else ""
    if sw not in switches.split():
        rc,_=run([opam,"switch","create",sw,"ocaml-base-compiler.4.14.2","-y"],log,env=env,timeout=7200)
        if rc!=0: return None,None
    return opam,env


def ensure_opam(tool_id, spec, tool_root, log):
    opam,env=ensure_opam_base(tool_root,log)
    if not opam: return False
    ins=spec["install"]; sw=ins.get("switch","formal")
    if ins.get("repo"):
        name,url=ins["repo"]; run([opam,"repository","add",name,url,"--switch",sw,"-y"],log,env=env,timeout=1200)
    if ins.get("pin"):
        run([opam,"pin","add","-y","--no-action",ins["package"].split(".")[0],ins["pin"],"--switch",sw],log,env=env,timeout=1200)
    packages=[]
    if tool_id=="easycrypt": packages.append("alt-ergo.2.6.0")
    packages.append(ins["package"])
    rc,_=run([opam,"install","-y","--switch",sw]+packages,log,env=env,timeout=10800)
    if rc!=0: return False
    rc,out=run([opam,"var","bin","--switch",sw],log,env=env,timeout=120)
    if rc==0:
        opam_bin=Path(out.strip().splitlines()[-1]); bindir=tool_root/"bin"; bindir.mkdir(parents=True,exist_ok=True)
        for cand in spec.get("candidates",[]):
            src=opam_bin/cand
            if src.exists():
                dst=bindir/cand
                if dst.exists() or dst.is_symlink(): dst.unlink()
                dst.symlink_to(src)
    for post in ins.get("post",[]):
        exe=which_any([post[0]],tool_root/"bin")
        if exe: run([exe]+post[1:],log,env=env,timeout=1200)
    return True


def ensure_git_sage_wrapper(spec, tool_root, log):
    if not which_any(["sage"],tool_root/"bin"):
        if not ensure_conda(["sage"],tool_root,log): return False
    repo=spec["install"]["repo"]; ref=spec["install"].get("ref","main")
    src=tool_root/"src"/"lattice-estimator"; src.parent.mkdir(parents=True,exist_ok=True)
    if not src.exists():
        rc,_=run(["git","clone","--depth","1","--branch",ref,repo,str(src)],log,timeout=1800)
        if rc!=0: return False
    else:
        run(["git","-C",str(src),"fetch","--depth","1","origin",ref],log,timeout=1200)
        run(["git","-C",str(src),"reset","--hard","FETCH_HEAD"],log,timeout=120)
    rc,commit=run(["git","-C",str(src),"rev-parse","HEAD"],log,timeout=120)
    if rc!=0: return False
    bindir=tool_root/"bin"; bindir.mkdir(parents=True,exist_ok=True); wrapper=bindir/"lattice-estimator"
    sage=which_any(["sage"],tool_root/"bin")
    conda_python=tool_root/"conda-envs"/"lattice"/"bin"/"python"
    runner=f'"{conda_python}"' if conda_python.is_file() else f'"{sage}" -python'
    wrapper.write_text(f'''#!/bin/sh\nif [ "$1" = "--version" ]; then echo "malb/lattice-estimator {commit.strip()}"; exit 0; fi\nexport PYTHONPATH="{src}:$PYTHONPATH"\nexec {runner} "$@"\n''',encoding="utf-8"); wrapper.chmod(0o755)
    return True


def ensure_source_tool(tool_id, spec, tool_root, log):
    ins=spec.get("install",{})
    repo=ins.get("repo") or ins.get("source")
    if not repo: return False
    name={"afl-fuzz":"AFLplusplus","tamarin":"tamarin-prover"}.get(tool_id,tool_id)
    src=tool_root/"src"/name; src.parent.mkdir(parents=True,exist_ok=True)
    if not src.exists():
        cmd=["git","clone","--depth","1"]
        ref=ins.get("ref")
        if ref: cmd += ["--branch",ref]
        cmd += [repo,str(src)]
        rc,_=run(cmd,log,timeout=1800)
        if rc!=0: return False
    if tool_id=="afl-fuzz":
        rc,_=run(["make","all"],log,cwd=src,timeout=7200)
        if rc!=0: return False
        bindir=tool_root/"bin"; bindir.mkdir(parents=True,exist_ok=True)
        for n in ["afl-fuzz","afl-clang-fast","afl-clang-fast++"]:
            s=src/n
            if s.exists():
                d=bindir/n
                if d.exists() or d.is_symlink(): d.unlink()
                d.symlink_to(s)
        return True
    return False


def discover(tool_id, tool_root):
    spec=TOOL_SPECS[tool_id]
    if spec.get("python_module"):
        candidates=[tool_root/"conda-envs"/"lattice"/"bin"/"python", tool_root/"venv"/"bin"/"python", Path(sys.executable)]
        for py in candidates:
            if py.exists():
                p=subprocess.run([str(py),"-c",f"import {spec['python_module']} as m; print(getattr(m,'__version__','import-ok'))"],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
                if p.returncode==0: return {"installed":True,"runnable":True,"executable":str(py),"version":p.stdout.strip().splitlines()[0] if p.stdout.strip() else "import-ok"}
        return {"installed":False,"runnable":False,"executable":None,"version":None}
    exe=which_any(spec.get("candidates",[]),tool_root/"bin")
    if not exe: return {"installed":False,"runnable":False,"executable":None,"version":None}
    p=subprocess.run([exe]+spec.get("version_args",[]),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=30)
    text=(p.stdout or "").strip(); runnable=(p.returncode==0 or tool_id=="afl-fuzz")
    return {"installed":True,"runnable":runnable,"executable":exe,"version":(text.splitlines()[0] if text else "unknown")[:300]}


def install_tool(tool_id, tool_root, log):
    spec=TOOL_SPECS[tool_id]; ins=spec.get("install")
    if not ins: return False
    kind=ins["kind"]
    if kind in {"conda","sandbox_conda"}: return ensure_conda(ins.get("packages",[]),tool_root,log)
    if kind=="pip": return ensure_pip(ins["packages"],tool_root,log)
    if kind=="opam": return ensure_opam(tool_id,spec,tool_root,log)
    if kind=="git_sage_wrapper": return ensure_git_sage_wrapper(spec,tool_root,log)
    if kind in {"source","sandbox_source"}: return ensure_source_tool(tool_id,spec,tool_root,log)
    return False


def required_tools(profile, proof_claimed, code):
    caps=CAPABILITY_REQUIREMENTS[profile]; selected={}
    for cap,req in caps.items():
        required=bool(req.get("required") or (proof_claimed and req.get("required_if_proof_claimed")) or (code and req.get("required_if_code")))
        if required: selected[cap]=req["one_of"]
    return selected


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--case-dir",required=True)
    ap.add_argument("--project-root")
    ap.add_argument("--profile",default="lattice-signature",choices=sorted(CAPABILITY_REQUIREMENTS))
    ap.add_argument("--proof-claimed",action="store_true")
    ap.add_argument("--code",action="store_true")
    ap.add_argument("--tools",nargs="*")
    ap.add_argument("--only-tools",nargs="*")
    ap.add_argument("--tool-root")
    ap.add_argument("--no-install",action="store_true",help="read-only check (the default)")
    ap.add_argument("--prepare",action="store_true",help="install missing tools before starting assessments")
    ap.add_argument("--output")
    ap.add_argument("--manifest")
    args=ap.parse_args()
    if args.prepare and (args.no_install or os.environ.get("ATTICE_TOOLS_PREPARED_ONLY") == "1" or os.environ.get("ATTICE_PREPARATION_STAGE") != "1"):
        ap.error("--prepare is allowed only in the separate preparation stage")
    project=resolve_project_root(args.project_root); case=Path(args.case_dir).resolve(); evidence=case/"evidence"/"tooling"; evidence.mkdir(parents=True,exist_ok=True)
    tool_root=resolve_tool_root(project,args.tool_root)
    if args.prepare: (tool_root/"bin").mkdir(parents=True,exist_ok=True)
    req={} if args.only_tools is not None else required_tools(args.profile,args.proof_claimed,args.code)
    explicit=args.only_tools if args.only_tools is not None else args.tools
    # Required capabilities use one-of alternatives. Do not install every
    # alternative after one runnable tool already satisfies the capability.
    wanted=list(dict.fromkeys(explicit)) if explicit is not None else []
    attempts=[]; tool_results={}
    for cap, choices in req.items():
        satisfied=None
        for tid in choices:
            state=discover(tid,tool_root)
            if not state["runnable"] and args.prepare:
                before=len(attempts); ok=install_tool(tid,tool_root,attempts); attempts.append({"tool":tid,"installation_result":"success" if ok else "failed","attempt_log_records":len(attempts)-before})
                state=discover(tid,tool_root)
            tool_results[tid]=state
            if state["runnable"]:
                satisfied=tid; break
        req[cap]={"required":True,"status":"AVAILABLE" if satisfied else "BLOCKED","satisfied_by":satisfied,"alternatives":choices}
    for tid in wanted:
        if tid not in TOOL_SPECS: continue
        state=discover(tid,tool_root)
        if not state["runnable"] and args.prepare:
            ok=install_tool(tid,tool_root,attempts); attempts.append({"tool":tid,"installation_result":"success" if ok else "failed"}); state=discover(tid,tool_root)
        tool_results[tid]=state
    # An explicit retry may have made a previously blocked capability runnable.
    # Reconcile against the final tool inventory before updating the manifest.
    for cap, record in req.items():
        choices=record["alternatives"]
        satisfied=next((tid for tid in choices if discover(tid,tool_root)["runnable"]),None)
        record["status"]="AVAILABLE" if satisfied else "BLOCKED"
        record["satisfied_by"]=satisfied
        for tid in choices:
            if tid not in tool_results and satisfied==tid:
                tool_results[tid]=discover(tid,tool_root)
    result={"policy":"PREPARED_TOOLS_REQUIRED","runtime_scope":"SHARED_PREPARED_ROOT" if tool_root != project/".attice"/"tools" else "SANDBOX_PROJECT_LOCAL","mode":"prepare" if args.prepare else "check","profile":args.profile,"project_root":str(project),"tool_root":str(tool_root),"capabilities":req,"tools":tool_results,"attempts":attempts,"environment":{"platform":platform.platform(),"python":sys.version}}
    out=Path(args.output) if args.output else evidence/"tool_installation.json"; out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    envfile=evidence/"tool_env.sh"; envfile.write_text(f'export ATTICE_PROJECT_ROOT="{project}"\nexport ATTICE_TOOL_ROOT="{tool_root}"\nexport PATH="{tool_root}/bin:$PATH"\n',encoding="utf-8")
    explicit_failed=any(tid in tool_results and not tool_results[tid].get("runnable") for tid in wanted)
    blocked=any(v.get("status")=="BLOCKED" for v in req.values()) or explicit_failed
    if args.manifest:
        mp=Path(args.manifest).resolve(); manifest=json.loads(mp.read_text(encoding="utf-8")); tx=manifest.setdefault("tool_execution",{}); tx["policy"]="PREPARED_TOOLS_REQUIRED"; tx["runtime_scope"]=result["runtime_scope"]
        try: rel=out.resolve().relative_to(case).as_posix()
        except Exception: rel=str(out.resolve())
        tx["installation"]={"status":"BLOCKED" if blocked else "CONFIRMED","evidence_files":[rel],"project_root":str(project),"tool_root":str(tool_root)}
        caps=tx.setdefault("capabilities",{})
        inferred={"lattice_estimation":True,"lattice_reduction":True,"formal_computational":bool(args.proof_claimed),"static_analysis":bool(args.code),"sanitizers":bool(args.code),"dynamic_analysis":bool(args.code),"fuzzing":bool(args.code)}
        for cap,required in inferred.items():
            rec=caps.setdefault(cap,{"runs":[]}); rec["required"]=required
            if cap in req:
                state=req[cap].get("status")
                if rec.get("status")!="CONFIRMED": rec["status"]="AVAILABLE" if state=="AVAILABLE" else "BLOCKED"
            elif not required and rec.get("status")!="CONFIRMED": rec["status"]="NOT_APPLICABLE"
        algo=manifest.setdefault("algorithm",{}); algo["proof_claimed"]=bool(args.proof_claimed); algo["has_implementation"]=bool(args.code)
        mp.write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(out)
    return 2 if blocked else 0
import sys as _deployment_sys
if '--prepare' in _deployment_sys.argv:
    raise SystemExit('OFFLINE_RUNTIME: image already prepared; do not install tools')

if __name__=="__main__": raise SystemExit(main())
