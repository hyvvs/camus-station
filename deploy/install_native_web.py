"""Build and install the original nonempty packaged-Web module offline."""
from pathlib import Path
from importlib import metadata
import hashlib
import json
import re
import subprocess
import sys

SOURCE = Path("/native-web-source")

def external():
    return {re.sub(r"[-_.]+","-",d.metadata["Name"]).lower():d.version for d in metadata.distributions() if not d.metadata["Name"].lower().startswith("deeptutor")}

def main():
    # Inspect the installed runtime, not the staged source checkout beside this script.
    sys.path[:] = [p for p in sys.path if Path(p).resolve() != SOURCE]
    from deeptutor.modules.catalog import installed, manifests, module_statuses, source_checkout
    base = {n for n in manifests() if installed(n)}
    if source_checkout() or len(base)!=20 or "parser-liteparse" not in base or "web" in base:
        raise RuntimeError("Expected the approved twenty-module native runtime")
    inputs=json.loads((SOURCE/"source-inputs.json").read_text(encoding="utf-8"))
    if inputs["modules"]!=["web"] or not inputs.get("localPersonalUseOnly"):
        raise RuntimeError("Explicit original personal Web profile required")
    for name,digest in {**inputs["files"],**inputs["buildInputs"]}.items():
        if hashlib.sha256((SOURCE/name).read_bytes()).hexdigest()!=digest:
            raise RuntimeError("Reviewed native Web input changed: "+name)
    before=external()
    subprocess.run([sys.executable,str(SOURCE/"scripts/prepare_web_package.py"),"--skip-build"],cwd=SOURCE,check=True)
    package=SOURCE/"deeptutor_web"
    if not (package/"server.js").is_file() or not (package/".next/static").is_dir() or not (package/"public").is_dir() or not (package/"node_modules").is_dir():
        raise RuntimeError("Actual original standalone application/assets are required")
    original_assets={p.relative_to(package).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in package.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    output=Path("/tmp/native-web-wheels")
    subprocess.run([sys.executable,str(SOURCE/"scripts/build_modules.py"),"--output",str(output),"--module","web"],cwd=SOURCE,check=True)
    wheels=list(output.glob("deeptutor_web-*-py3-none-any.whl"))
    if len(wheels)!=1:raise RuntimeError("Expected one original Web wheel")
    subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps",str(wheels[0])],check=True)
    subprocess.run([sys.executable,"-m","pip","check"],check=True)
    if external()!=before:raise RuntimeError("Existing external Python versions changed")
    if {r["id"] for r in module_statuses() if r["installed"]}!=base|{"web"}:raise RuntimeError("Native module set changed unexpectedly")
    import deeptutor_web
    installed_root=Path(deeptutor_web.__file__).parent
    assets={p.relative_to(installed_root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in installed_root.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    if "server.js" not in assets or not any(p.startswith('.next/static/') for p in assets):raise RuntimeError("Installed module lost application assets")
    if assets!=original_assets:raise RuntimeError("The original wheel must preserve every standalone asset byte")
    Path("/usr/share/camus/native-web-build.json").write_text(json.dumps({"sourceCommit":inputs["sourceCommit"],"sourceHashes":inputs["files"],"buildInputs":inputs["buildInputs"],"assets":assets,"allOriginalStandaloneAssetBytesPreserved":True,"existingPythonVersionsUnchanged":True,"localPersonalUseOnly":True,"catalogueModules":len(base)+1,"actualCliAcceptance":"required separately"},indent=2)+"\n",encoding="utf-8")
    print("PASS original nonempty Web module packaged offline; 21 catalogue modules; actual CLI launch verification follows")

if __name__=="__main__":main()
