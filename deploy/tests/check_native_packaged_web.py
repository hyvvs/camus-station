"""Exercise the unmodified installed CLI packaged-Web launch/stop and cache."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import build_opener, ProxyHandler
import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import time

HTTP = build_opener(ProxyHandler({}))

def closed(port):
    with socket.socket() as sock:
        return sock.connect_ex(("127.0.0.1",port)) != 0

def wait_for(predicate, seconds=100):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        try:
            if predicate(): return
        except (OSError,ValueError): pass
        time.sleep(0.25)
    raise AssertionError("Original native CLI readiness/stop timed out")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-modules",type=int,choices=[21,25],default=21)
    expected=parser.parse_args().expected_modules
    from deeptutor.modules.catalog import source_checkout, module_statuses
    from deeptutor.runtime.launcher import _packaged_web_dir
    assert os.environ.get("NEXT_TELEMETRY_DISABLED") == "1", "Packaged profile must disable telemetry by default"
    assert not source_checkout()
    states=module_statuses();assert sum(r["installed"] for r in states)==expected
    package=_packaged_web_dir();assert package is not None
    assert (package/"server.js").is_file() and (package/".next/static").is_dir()
    before=hashlib.sha256((package/"server.js").read_bytes()).hexdigest()
    assert closed(8001) and closed(3782)
    with TemporaryDirectory(prefix="native-web-cli-") as temp:
        home=Path(temp)
        environment={**os.environ,"DEEPTUTOR_HOME":str(home)}
        def cli(*args):
            result=subprocess.run(["deeptutor",*args,"--home",str(home)],cwd=home,env=environment,capture_output=True,text=True,timeout=140)
            if result.returncode:
                (home/"failure.log").write_text(result.stdout+result.stderr,encoding="utf-8")
                raise AssertionError("Original CLI "+args[0]+" failed")
            return result
        cache=home/"data/user/runtime/web"
        stamps=[]
        for number in range(2):
            started=False
            try:
                cli("start","--detach","--no-browser");started=True
                # HTML declaration capitalization is independent of route behavior.
                def frontend_ready():
                    with HTTP.open("http://127.0.0.1:8001/api/auth/status",timeout=3) as r:assert r.status==200
                    with HTTP.open("http://127.0.0.1:3782/",timeout=5) as r:return r.status==200 and b"<!doctype html" in r.read(1000).lower()
                wait_for(frontend_ready)
                with HTTP.open("http://127.0.0.1:3782/api/auth/status",timeout=5) as response:
                    assert response.status==200 and isinstance(json.load(response),dict)
                with HTTP.open("http://127.0.0.1:3782/",timeout=5) as response:
                    html=response.read().decode("utf-8")
                references=re.findall(r'(?:src|href)="(/_next/static/[^"]+)"',html)
                assert references,"Original frontend must refer to its actual static assets"
                for reference in references[:3]:
                    with HTTP.open("http://127.0.0.1:3782"+reference,timeout=5) as response:
                        assert response.status==200 and response.read(100)
                        assert "text/html" not in response.headers.get("Content-Type","")

                marker=json.loads((cache/".deeptutor-web-runtime.json").read_text(encoding="utf-8"))
                assert marker["source"]==str(package)
                assert marker["api_base"]=="http://127.0.0.1:8001"
                stamps.append((cache/"server.js").stat().st_mtime_ns)
                for path in [cache/"server.js",*(cache/".next").rglob("*.js")]:
                    raw=path.read_bytes()
                    assert b"__NEXT_PUBLIC_API_BASE_PLACEHOLDER__" not in raw
                    assert b"__NEXT_PUBLIC_AUTH_ENABLED_PLACEHOLDER__" not in raw
            finally:
                if started:cli("stop")
                wait_for(lambda:closed(8001) and closed(3782),seconds=30)
        assert stamps[0]==stamps[1],"Original unchanged installed cache must be reused"
    assert hashlib.sha256((package/"server.js").read_bytes()).hexdigest()==before
    print(json.dumps({"originalInstalledModule":True,"catalogueModules":expected,"realCliDetachedStartStopTwice":True,"actualFrontendAndNativeApiHttp":True,"originalFrontendApiProxyAndStaticAssets":True,"telemetryDisabledByDefault":True,"originalReadOnlyPackageWritableRuntimeCache":True,"originalPlaceholdersResolved":True,"originalCacheReused":True,"originalPackageUnchanged":True,"portsClosedAfterStop":True,"network":"none; container loopback only","ownerAccess":False,"limit":"Original Linux packaged CLI/Web mode inside Windows Docker; native Windows/macOS packaging, dev mode, all advanced settings and complete feature/journey parity remain."}))

if __name__=="__main__":main()
