"""Combined production browser SSO acceptance, using existing locally built images.

Run from the repository with .venv-deeptutor/Scripts/python.exe (Windows)
or a Python 3.11 environment with the gateway dependencies installed.
Only a random test project, test-only state and port 18105 are touched.
"""
from __future__ import annotations

from http.client import HTTPConnection
import os
import re
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
import check_openmaic_owner_sso as owner_smoke

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / ".phase0-artifacts"
COMPOSE = ROOT / "deploy" / "compose.combined-native-smoke.yaml"
PORT = 18105


def free_port() -> None:
    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", PORT)) == 0:
            raise RuntimeError("Dedicated loopback test port 18105 already occupied")


def request_status(host: str, path: str) -> int:
    conn = HTTPConnection("127.0.0.1", PORT, timeout=3)
    try:
        conn.request("GET", path, headers={"Host": f"{host}.localhost:{PORT}"})
        response = conn.getresponse()
        response.read()
        return response.status
    finally:
        conn.close()


def run(project: str, env: dict[str, str], env_file: Path, out: Path) -> None:
    desktop = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / (
        "Docker/Docker/resources/cli-plugins/docker-compose.exe"
    )
    cli = [str(desktop)] if os.name == "nt" and desktop.is_file() else ["docker", "compose"]

    def compose(*args: str, timeout: int = 90, check: bool = True):
        files = ["-f", str(COMPOSE)]
        if env.get("CAMUS_UI_CONTAINED") == "1":
            files.extend(["-f", str(env_file.parent / "isolated-ui.json")])
        if env.get("NATIVE_MODULE_CHECKS") == "1":
            files.extend(["-f", str(ROOT / "deploy/compose.native-module-smoke.yaml")])
        if env.get("NATIVE_MANIM_WORKER_CHECKS") == "1":
            files.extend(["-f", str(ROOT / "deploy/compose.manim-smoke.yaml")])
        if env.get("PORTABLE_RUNTIME_CHECKS") == "1":
            files.extend(["-f", str(ROOT / "deploy/compose.desktop-runtime-smoke.yaml")])
        result = subprocess.run(
            [*cli, "--env-file", str(env_file), *files, "-p", project, *args],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout,
        )
        if check and result.returncode:
            raise RuntimeError(
                f"Compose {args[0]} exit {result.returncode}: "
                + sanitize(result.stdout + result.stderr)
            )
        return result

    def sanitize(message: str) -> str:
        for name in ("OWNER_SMOKE_PG_PASSWORD", "OWNER_SMOKE_SESSION_SECRET",
                     "OWNER_SMOKE_INTERNAL_SECRET", "OWNER_SMOKE_VERIFIER",
                     "OWNER_SMOKE_RSA_FILE", "NATIVE_TEST_PASSWORD"):
            message = message.replace(env[name], "<redacted-synthetic-secret>")
        message = re.sub(r"synthetic-(fixture|alternate)-key", "<redacted-synthetic-key>", message)
        message = re.sub(r"fixture-private-[a-z]+-detail", "<redacted-provider-error>", message)
        return message[-3500:]

    def docker(*args: str) -> str:
        result = subprocess.run(
            ["docker", *args], cwd=ROOT, env=env,
            capture_output=True, text=True, timeout=25, check=True,
        )
        return result.stdout.strip()

    # Snapshot container identity, not env/config, so no ambient credentials
    # appear in evidence. Existing named dev volumes are never referenced.
    existing = set(docker("ps", "-aq").splitlines())
    existing_volumes = set(docker("volume", "ls", "-q").splitlines())
    started = False
    try:
        compose("config", "--quiet")
        if env.get("CAMUS_UI_CONTAINED") == "1":
            import json
            cfg = json.loads(compose("config", "--format", "json").stdout)
            for service, spec in cfg["services"].items():
                networks = set(spec["networks"])
                if service == "caddy":
                    networks.remove("test-ingress")
                if not networks or not all(cfg["networks"][n].get("internal") for n in networks):
                    raise RuntimeError("UI fixture network must be isolated")
        print("PASS combined Compose schema; explicit empty env-file and allowlisted process environment", flush=True)
        started = True
        compose("up", "-d", "--no-build", "--pull", "never", timeout=150)
        for service in ("shell", "caddy", "gateway", "tutor-core-web", "tutor", "classroom", "postgres"):
            container_id = compose("ps", "-q", service).stdout.strip()
            if not container_id:
                raise RuntimeError(f"Missing combined service {service}")
            print(f"IMAGE {service}: " + docker("inspect", "--format", "{{.Image}}", container_id), flush=True)
            if env.get("PORTABLE_RUNTIME_CHECKS") == "1" and service in {"caddy","tutor"}:
                import json
                mounts=json.loads(docker("inspect","--format","{{json .Mounts}}",container_id))
                binds=[m["Destination"] for m in mounts if m["Type"]=="bind"]
                if (service=="caddy" and binds) or (service=="tutor" and binds!=["/tests"]):
                    raise RuntimeError("The packaged application still depends on a checkout bind mount")
                if service=="caddy":
                    import hashlib
                    actual=docker("exec",container_id,"sha256sum","/etc/caddy/Caddyfile").split()[0]
                    if actual!=env["PACKAGED_PROXY_SHA256"]:
                        raise RuntimeError("Packaged proxy configuration bytes differ")
                print(f"PASS packaged {service}: actual container has no application-source/config bind mounts",flush=True)

        # Readiness uses real services, private-network requests and the
        # public shell/gateway. It does not mint sessions or invoke models.
        deadline = time.monotonic() + 150
        while time.monotonic() < deadline:
            try:
                if request_status("shell", "/gateway/health") == 200 and request_status("shell", "/") == 200:
                    probe = compose(
                        "exec", "-T", "gateway", "python", "-c",
                        "import urllib.request as u; "
                        "assert u.urlopen('http://tutor:8001/api/auth/status',timeout=3).status==200; "
                        "assert u.urlopen('http://classroom:3000/api/health',timeout=3).status==200",
                        check=False, timeout=12,
                    )
                    if probe.returncode == 0:
                        break
            except (OSError, TimeoutError, subprocess.TimeoutExpired):
                pass
            time.sleep(1)
        else:
            raise RuntimeError("Combined production upstream readiness timed out")
        print("PASS actual shell, FastAPI gateway, native tutor auth endpoint and OpenMAIC health ready", flush=True)
        if env.get("NATIVE_SYSTEM_COPY_CHECKS") == "1":
            # Actual served native metadata and a rejected local callback only;
            # no login, account credential, model or external request.
            probe = """import http.client,json
c=http.client.HTTPConnection('tutor',8001,timeout=5)
def get(path):
 c.request('GET',path);r=c.getresponse();data=r.read().decode();return r.status,dict(r.getheaders()),data
status,headers,body=get('/');assert status==200;assert json.loads(body)['message']=='Welcome to Camus Station tutoring API'
status,headers,body=get('/openapi.json');assert status==200;info=json.loads(body)['info'];assert info['title']=='Camus Station tutoring API' and info['version']=='1.0.0'
schema=json.loads(body)
if __import__('os').environ.get('NATIVE_RUNTIME_COPY_CHECKS')=='1':
 descriptions=[op.get('description','') for methods in schema['paths'].values() for op in methods.values() if isinstance(op,dict)]
 assert not any('DeepTutor' in value or 'Dito' in value for value in descriptions)
 print(json.dumps({'actualOperationDescriptions':len(descriptions),'systemBrandingRetained':True,'nativeVersion':info['version']}))
status,headers,body=get('/api/auth/openai-codex/callback?code=synthetic-code-not-real&state=synthetic-state-not-real');assert status==409;assert headers.get('cache-control')=='no-store';assert 'Camus Station AI connection' in body and 'Return to Camus Station' in body;assert 'DeepTutor' not in body and 'synthetic-code-not-real' not in body and 'synthetic-state-not-real' not in body
print(json.dumps({'actualApiTitle':info['title'],'originalApiVersionRetained':info['version'],'callbackStatus':status,'callbackNoStoreAndNoSecretEcho':True,'realModelOrLoginRequest':False}))
"""
            if env.get("NATIVE_RUNTIME_COPY_CHECKS")=="1": probe="import os;os.environ['NATIVE_RUNTIME_COPY_CHECKS']='1'\n"+probe
            actual = compose("exec", "-T", "gateway", "python", "-c", probe)
            (out / "native-system-copy-http.private.json").write_text(actual.stdout, encoding="utf-8")
            print("PASS actual native API metadata and rejected callback: Camus copy, original version/status/no-store and no secret echo", flush=True)

        if env.get("CHATGPT_RECOVERY_UI_CHECKS") == "1":
            seed = "from identity import GatewayConfig;from credential_vault import CredentialVault;c=GatewayConfig.from_env();v=CredentialVault(c.state_dir,c.session_secret);o=c.local_subject;v.put(o,'chatgpt','synthetic-reconnect-account',{'label':'Synthetic ChatGPT','access_token':None,'scopes':['chatgpt.tokens.use.direct']},0);v.put(o,'preferences','learning',{'kind':'chatgpt','connection':'synthetic-reconnect-account','model':'synthetic-model'},0)"
            compose("exec", "-T", "gateway", "python", "-c", seed)


        if env.get("CLASSROOM_IDENTITY_CHECKS")=="1":
            probe = "const f=require('fs'),p=require('path'),m=JSON.parse(f.readFileSync('/usr/share/camus/classroom-identity.json','utf8'));let text='';function visit(dir){for(const x of f.readdirSync(dir,{withFileTypes:true})){const n=p.join(dir,x.name);if(x.isDirectory())visit(n);else if(x.name.endsWith('.js'))text+=f.readFileSync(n,'utf8')+'\\n';}}visit('/app/.next/server');const expected=['Camus Station connector','A project scene within a Camus Station course; other scenes and the learner screen are unobserved.','DATABASE_URL is not set. Camus Station stores courses in PostgreSQL and cannot start without a database.'];for(const value of expected)if(!text.includes(value))throw Error('Missing compiled stock identity');for(const value of ['OpenMAIC connector','A project scene within an OpenMAIC course','DATABASE_URL is not set. OpenMAIC stores courses'])if(text.includes(value))throw Error('Stale compiled stock identity');if(m.stockFiles!==12||m.name!=='Camus Station')throw Error('Unexpected identity receipt');console.log(JSON.stringify({stockFiles:m.stockFiles,originalNativeRuntime:true,compiledSystemCopyVerified:true,modelOrLoginRequest:false}));"
            actual = compose("exec", "-T", "classroom", "node", "-e", probe)
            (out / "classroom-system-copy-runtime.private.json").write_text(actual.stdout, encoding="utf-8")
            print("PASS actual compiled Classroom system messages and exact identity receipt; no model request", flush=True)

        if env.get("UI_TOOL_PERMISSION_CHECKS"):
            seed = "from pathlib import Path;import json;from deeptutor.services.workspace import get_content_workspace_service;s=get_content_workspace_service();b=s.general_binding();p=b.root/'outputs/camus-permission-source.txt';p.parent.mkdir(parents=True,exist_ok=True);p.write_text('CAMUS_PERMISSION_SOURCE_CONTENT',encoding='utf-8');d=b.root/'lesson/camus-permission-overwrite.txt';d.parent.mkdir(parents=True,exist_ok=True);d.write_text('PREVIOUS_PERMISSION_CONTENT',encoding='utf-8');print(json.dumps({'workspaceId':b.workspace_id,'root':str(b.root)}))"
            actual = compose("exec", "-T", "tutor", "python", "-c", seed)
            (out / "native-tool-permission-seed.private.json").write_text(actual.stdout, encoding="utf-8")

        if env.get("MATERIAL_CATALOG_CHECKS") == "1":
            # Original storage in this disposable fixture only. Do not call
            # create_book: it runs ideation/model work rather than metadata.
            seed = "from deeptutor.book.models import Book;from deeptutor.book.storage import get_book_storage;s=get_book_storage();s.save_book(Book(id='bk_00000000000000000000000000000001',title='Synthetic metadata book'))"
            compose("exec", "-T", "tutor", "python", "-c", seed)

        if env.get("SAVED_MASTERY_UI_CHECKS")=="1":
            seed=(ROOT/"deploy/tests/seed_saved_mastery_ui.py").read_text(encoding="utf-8-sig")
            actual=compose("exec","-T","-e","CAMUS_SAVED_MASTERY_FIXTURE=isolated-native-ui","tutor","python","-c",seed)
            (out/"saved-mastery-fixture.private.json").write_text(actual.stdout,encoding="utf-8")

        if env.get("SAVED_VIDEO_UI_CHECKS")=="1":
            seed=(ROOT/"deploy/tests/seed_saved_video_ui.py").read_text(encoding="utf-8-sig")
            actual=compose("exec","-T","-e","CAMUS_SAVED_VIDEO_FIXTURE=isolated-native-ui","tutor","python","-c",seed)
            (out/"saved-video-fixture.private.json").write_text(actual.stdout,encoding="utf-8")

        if env.get("SAVED_BOOK_UI_CHECKS")=="1" or env.get("STUDY_HOME_CHECKS")=="1":
            seed=(ROOT/"deploy/tests/seed_saved_book_ui.py").read_text(encoding="utf-8-sig")
            actual=compose("exec","-T","-e","CAMUS_SAVED_BOOK_FIXTURE=isolated-native-ui","tutor","python","-c",seed)
            (out/"saved-book-fixture.private.json").write_text(actual.stdout,encoding="utf-8")

        if env.get("UI_COHERENCE_CHECKS") == "acceptance":
            # Exact owner-reviewed immutable starter bytes, cached by the host;
            # the disposable runtime has no egress. Original checks stay intact.
            import base64, hashlib, io, zipfile
            cache = ARTIFACTS / "ui-reviewed-socratic"
            if not (cache / "SKILL.md").is_file():
                raise RuntimeError("Run deploy/tests/cache_reviewed_ui_skill.py to cache the already-reviewed immutable starter")
            source, notice = (cache / "SKILL.md").read_bytes(), (cache / "LICENSE.md").read_bytes()
            blob = lambda value: hashlib.sha1(b"blob " + str(len(value)).encode() + b"\0" + value).hexdigest()
            assert blob(source) == "93bb7befeb73c41b4354175f9ef765547d4f3506"
            assert blob(notice) == "cb7afe58fa6a98b61f7a572e3318b98c28f91955"
            archive = io.BytesIO()
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("socratic-tutor/SKILL.md", source)
                z.writestr("LICENSE.md", notice)
            payload = archive.getvalue()
            seed = "import base64;from identity import GatewayConfig;from skill_registry import SkillRegistry,ReviewedImport;c=GatewayConfig.from_env();p=base64.b64decode(" + repr(base64.b64encode(payload).decode()) + ");r=ReviewedImport(archive_sha256='" + hashlib.sha256(payload).hexdigest() + "',selected_skill_file='socratic-tutor/SKILL.md',skill_id='socratic-tutor',display_name='Socratic tutor',license_ids=('MIT',),reviewed_license_files=('LICENSE.md',),reviewed_by='owner-vertical-slice',decision_ref='OWNER-2026-11-29-SOCRATIC',approved=True);SkillRegistry(c.state_dir/'skills').install(c.local_subject,p,r)"
            compose("exec", "-T", "gateway", "python", "-c", seed)
            print("PASS exact reviewed starter installed only in the isolated registry; original checks retained", flush=True)

        if env.get("LITEPARSE_MODULE_CHECKS") == "1":
            actual = compose("exec", "-T", "tutor", "python", "-B", "/tests/check_native_liteparse.py", timeout=60)
            (out / "native-liteparse-before-restart.log").write_bytes(actual.stdout.encode("utf-8"))
            print("PASS original LiteParse actual PDF/Office/OCR/link/image adapter in the disposable running API image", flush=True)

        if env.get("NATIVE_FINAL_ENGINES_CHECKS") == "1":
            for mode in ("parsers", "video"):
                actual = compose("exec", "-T", "tutor", "python", "-B", "/tests/check_native_final_engines.py", mode, timeout=180)
                (out / ("native-final-"+mode+"-before-restart.log")).write_bytes(actual.stdout.encode("utf-8"))
            print("PASS original Docling/MarkItDown/PyMuPDF4LLM and Video Lesson in isolated running API", flush=True)

        if env.get("NATIVE_MANIM_WORKER_CHECKS") == "1":
            actual = compose("exec", "-T", "tutor", "python", "-B", "/tests/check_manim_worker.py", "--inside", "http://manim-worker:8086", "--adapter", timeout=180)
            (out / "native-contained-manim-before-restart.log").write_bytes(actual.stdout.encode("utf-8"))
            print("PASS original geometry/repair/render/review through the secret-free contained worker in the running API", flush=True)

        if env.get("BRANDING_UI_CHECKS")=="1":
            for asset in ("/desktop/brand/icon.svg","/desktop/brand/favicon.ico","/desktop/brand/apple-touch-icon.png"):
                assert request_status("shell",asset)==200
                print("PASS brand asset exact HTTP route: "+asset,flush=True)

        browser_check = ROOT / "deploy/tests/check_combined_native_sso.cjs"
        if env.get("NATIVE_DESKTOP_UI_ONLY") == "1":
            browser_check = ROOT / "apps/desktop/scripts/check-native.cjs"
        result = subprocess.run(
            ["node", str(browser_check)],
            cwd=ROOT, env={**env, "COMBINED_ARTIFACTS": str(out)},
            text=True, capture_output=True, timeout=1800 if env.get("UI_BRANDING_AUDIT")=="acceptance" else 600,
        )
        print(sanitize(result.stdout + result.stderr), flush=True)
        if env.get("SOURCE_PROVIDER_CHECKS") == "1" and (out / "source-provider-acceptance.json").is_file():
            assert env.get("CAMUS_UI_CONTAINED") == "1"
            receipt = json.loads((out / "source-provider-acceptance.json").read_text(encoding="utf-8"))
            probe = compose("exec", "-T", "tutor", "python", "-B", "/tests/check_source_services.py",
                            receipt["digest"], receipt["edition"], json.dumps(receipt["keys"]), timeout=120)
            print(sanitize(probe.stdout), flush=True)
            recovery = compose("exec", "-T", "-e", "CAMUS_DISPOSABLE_INDEX=source-provider",
                               "tutor", "python", "-B", "/tests/check_index_recovery.py",
                               receipt["digest"], timeout=400)
            print(sanitize(recovery.stdout), flush=True)
            # Inspect only this disposable project's logs. Report categories
            # and counts, never copy service logs or credentials to a receipt.
            for service in ("gateway", "tutor", "classroom", "caddy"):
                logs = compose("logs", "--no-color", service)
                output = logs.stdout + logs.stderr
                keys = sum(output.count(key) for key in ("synthetic-fixture-key", "synthetic-alternate-key"))
                details = sorted(set(re.findall(r"fixture-private-([a-z]+)-detail", output)))
                print(f"Diagnostics {service} · key matches {keys}, provider detail categories {details}", flush=True)
                if keys or (details and env.get("CAMUS_MEDIA_SWITCH")):
                    raise RuntimeError(f"Sensitive provider diagnostics in {service}")
        if result.returncode:
            raise RuntimeError(f"Real Chromium acceptance exit {result.returncode}")
        if env.get("SOURCE_PROVIDER_CHECKS") == "1" and not (out / "source-provider-acceptance.json").is_file():
            raise RuntimeError("The source and provider checks did not finish")
        if env.get("PROVIDER_LIFECYCLE_CHECKS") == "1" and not (out / "provider-lifecycle.json").is_file():
            raise RuntimeError("Missing provider lifecycle evidence")
        if env.get("PROVIDER_LIFECYCLE_CHECKS") == "1":
            assert env.get("CAMUS_UI_CONTAINED") == "1"
            probe = compose("exec", "-T", "-e", "CAMUS_DISPOSABLE_CHANNEL=provider-lifecycle",
                            "tutor", "python", "-B", "/tests/check_provider_channel.py", timeout=115)
            print(sanitize(probe.stdout), flush=True)
        if env.get("STUDY_HOME_CHECKS") == "1" and not (out / "study-home-acceptance.json").is_file():
            raise RuntimeError("The study home checks did not finish")
        if env.get("CAMUS_UI_CONTAINED") == "1" and env.get("SETTINGS_SYNC_CHECKS") == "1":
            proof = json.loads((out / "routing-acceptance.json").read_text(encoding="utf-8"))
            if proof.get("classroomReply") is not True:
                raise RuntimeError("Missing native Classroom reply through the selected test provider")
        if env.get("UI_TOOL_PERMISSION_CHECKS"):
            probe = "import json;from deeptutor.services.workspace import get_content_workspace_service;s=get_content_workspace_service();b=s.general_binding();r={n:(b.root/('lesson/camus-permission-'+n+'.txt')).read_text(encoding='utf-8') if (b.root/('lesson/camus-permission-'+n+'.txt')).exists() else None for n in ['deny','allow','overwrite','skip']};assert r=={'deny':None,'allow':'CAMUS_PERMISSION_SOURCE_CONTENT','overwrite':'CAMUS_PERMISSION_SOURCE_CONTENT','skip':None},r;print(json.dumps({'actualFileEffects':r}))"
            actual = compose("exec", "-T", "tutor", "python", "-c", probe)
            (out / "native-tool-permission-effects.private.json").write_text(actual.stdout, encoding="utf-8")
            print("PASS actual native permission effects: Deny/Skip never write; Allow copies once; explicit Overwrite replaces only its destination", flush=True)
        for sample in sorted(out.glob("*-contrast-runs.json")):
            prefix=sample.name.removesuffix("-contrast-runs.json")
            measured=subprocess.run([sys.executable,"-B",str(ROOT/"apps/shell/scripts/measure-contrast.py"),str(out),prefix],cwd=ROOT,capture_output=True,text=True,timeout=30)
            print("CONTRAST "+prefix+": "+sanitize(measured.stdout),flush=True)
            if measured.returncode: raise RuntimeError("Text contrast failed in "+prefix)
        print(f"PASS Chromium acceptance exit 0; unique screenshots: {out.relative_to(ROOT)}", flush=True)
    except Exception:
        if started:
            # Edge transport diagnostics without request headers/URLs/content.
            import json
            edge = compose("logs", "--no-color", "--tail", "35", "caddy", check=False, timeout=20)
            for line in (edge.stdout + edge.stderr).splitlines():
                try:
                    event = json.loads(line[line.index("{"):])
                except (ValueError, json.JSONDecodeError):
                    continue
                message = str(event.get("error", ""))
                for category in ("connection reset by peer", "connection refused", "EOF", "context canceled", "i/o timeout", "no such host"):
                    if category in message:
                        print("EDGE transport category: " + category, flush=True)
                        break
            # Only test project logs; filter to startup/error keywords and
            # redact synthetic credentials. Never print cookie/header data.
            logs = compose("logs", "--no-color", "--tail", "15", "gateway", "tutor", "classroom",
                           check=False, timeout=20)
            safe = [line for line in (logs.stdout + logs.stderr).splitlines()
                    if any(term in line.lower() for term in (
                        "error", "exception", "ready", "started", "listening", "traceback", "failed"
                    )) and not any(term in line.lower() for term in ("cookie", "authorization", "bearer", "token"))]
            print(sanitize("\n".join(safe)), flush=True)
        raise
    finally:
        if started:
            compose("down", "--volumes", "--remove-orphans", timeout=90)
        assert not docker("ps", "-aq", "--filter", f"label=com.docker.compose.project={project}")
        assert not docker("volume", "ls", "-q", "--filter", f"label=com.docker.compose.project={project}")
        assert not docker("network", "ls", "-q", "--filter", f"label=com.docker.compose.project={project}")
        assert existing <= set(docker("ps", "-aq").splitlines()), "Existing container disappeared"
        assert existing_volumes <= set(docker("volume", "ls", "-q").splitlines()), "Existing volume disappeared"
        free_port()
        print("PASS test-only containers, network and volume removed; all pre-existing container IDs and volume names retained; port closed", flush=True)


def main(*, ui_images: dict[str, str] | None = None, settings_only: bool = False, home_only: bool = False, source_only: bool = False,
         provider_only: bool = False, packaged_provider: bool = False) -> None:
    if packaged_provider and (provider_only == source_only or settings_only or home_only):
        raise ValueError("Select exactly one isolated provider or source workflow for the packaged suite")
    if (settings_only or home_only or source_only or provider_only) and not ui_images:
        raise ValueError("The Settings suite requires the isolated five-image production profile")
    free_port()
    ARTIFACTS.mkdir(exist_ok=True)
    project = "merge-kit-combined-" + secrets.token_hex(5)
    out = ARTIFACTS / project
    out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="combined-secret-", dir=ARTIFACTS) as tmp:
        folder = Path(tmp)
        env, _, password = owner_smoke.synthetic_environment(folder)
        env["OWNER_SMOKE_USERNAME"] = "synthetic-combined-" + secrets.token_hex(6)
        env["NATIVE_TEST_PASSWORD"] = password
        # Explicit opt-in, fixed local image; never pass arbitrary ambient env.
        if os.environ.get("HOME_UI_CHECKS") == "1":
            env["HOME_UI_CHECKS"] = "1"
            env["COMBINED_SHELL_IMAGE"] = "merge-kit-glass-shell:local"
        if os.environ.get("DIRECT_WORKSPACE_UI_CHECKS") == "1":
            env["DIRECT_WORKSPACE_UI_CHECKS"] = "1"
            env["DIRECT_WORKSPACE"] = "1"
        if os.environ.get("SETTINGS_UI_CHECKS") == "1":
            env["SETTINGS_UI_CHECKS"] = "1"
            if os.environ.get("SETTINGS_THEME_ONLY")=="1": env["SETTINGS_THEME_ONLY"]="1"
            env["COMBINED_TUTOR_API_IMAGE"] = "merge-kit-desktop-tutor-api:local"
        if os.environ.get("CONNECTIONS_UI_CHECKS") == "1":
            env["CONNECTIONS_UI_CHECKS"] = "1"
            if os.environ.get("NATIVE_CHAT_UI_CHECKS")=="1": env["NATIVE_CHAT_UI_CHECKS"]="1"
            if os.environ.get("UNIFIED_CHAT_UI_CHECKS")=="1": env["UNIFIED_CHAT_UI_CHECKS"]="1"
        if os.environ.get("DESKTOP_UI_CHECKS") == "1" or os.environ.get("BRANDING_UI_CHECKS") == "1" or os.environ.get("CONNECTIONS_UI_CHECKS") == "1" or os.environ.get("DIRECT_WORKSPACE_UI_CHECKS") == "1":
            env["DESKTOP_UI_CHECKS"] = "1"
            if os.environ.get("BRANDING_UI_CHECKS") == "1": env["BRANDING_UI_CHECKS"] = "1"
            if os.environ.get("APPEARANCE_UI_ONLY") == "1": env["APPEARANCE_UI_ONLY"] = "1"
            env["COMBINED_SHELL_IMAGE"] = "merge-kit-glass-shell:local"
            env["COMBINED_GATEWAY_IMAGE"] = "merge-kit-desktop-gateway:local"
            env["COMBINED_TUTOR_WEB_IMAGE"] = "merge-kit-desktop-tutor-web:local"
            env["COMBINED_CLASSROOM_IMAGE"] = "merge-kit-desktop-classroom:local"
        if os.environ.get("CONTINUOUS_NATIVE_CHECKS") == "1":
            env["CONTINUOUS_NATIVE_CHECKS"] = "1"
            env["COMBINED_GATEWAY_IMAGE"] = "camus-continuous-gateway:probe"
            env["COMBINED_TUTOR_API_IMAGE"] = "merge-kit-desktop-tutor-api:local"
        if os.environ.get("CONTINUOUS_OWNER_ADMIN_CHECKS") == "1":
            if env.get("CONTINUOUS_NATIVE_CHECKS") != "1":
                raise RuntimeError("Owner profile checks require the isolated continuous transport fixture")
            env["CONTINUOUS_OWNER_ADMIN_CHECKS"] = "1"
            env["CONTINUOUS_INSTALLATION_OWNER_SUBJECT"] = "combined-synthetic-owner-01"
            env["COMBINED_CLASSROOM_IMAGE"] = "camus-continuous-classroom:probe"
        if os.environ.get("CONTINUOUS_FRONTEND_CHECKS") == "1":
            if env.get("CONTINUOUS_NATIVE_CHECKS") != "1" or env.get("DIRECT_WORKSPACE") != "1":
                raise RuntimeError("Continuous UI checks require isolated native transports and the direct workspace")
            import json
            if os.environ.get("NATIVE_MODULE_CHECKS")=="1":
                env["NATIVE_MODULE_CHECKS"]="1"
                env["COMBINED_TUTOR_API_IMAGE"]="camus-native-modules-api:probe"
                if os.environ.get("CALENDAR_MODULE_CHECKS")=="1":
                    env["CALENDAR_MODULE_CHECKS"]="1"
                    env["COMBINED_TUTOR_API_IMAGE"]="camus-native-calendar-api:probe"
                if os.environ.get("KNOWLEDGE_MODULE_CHECKS")=="1":
                    env["KNOWLEDGE_MODULE_CHECKS"]="1"
                    env["CALENDAR_MODULE_CHECKS"]="1"
                    env["COMBINED_TUTOR_API_IMAGE"]="camus-native-knowledge-personal-api:probe"
                if os.environ.get("SERVICE_MODULE_CHECKS")=="1":
                    env["SERVICE_MODULE_CHECKS"]="1"
                    env["KNOWLEDGE_MODULE_CHECKS"]="1"
                    env["CALENDAR_MODULE_CHECKS"]="1"
                    env["COMBINED_TUTOR_API_IMAGE"]="camus-native-services-personal-api:probe"
            if os.environ.get("LITEPARSE_MODULE_CHECKS")=="1":
                if env.get("SERVICE_MODULE_CHECKS") != "1":
                    raise RuntimeError("LiteParse checks require the complete approved service fixture")
                env["LITEPARSE_MODULE_CHECKS"]="1"
                env["COMBINED_TUTOR_API_IMAGE"]="camus-native-office-personal-api:probe"
            if os.environ.get("NATIVE_WEB_MODULE_CHECKS")=="1":
                if env.get("LITEPARSE_MODULE_CHECKS") != "1":
                    raise RuntimeError("Native Web checks require the complete approved parser/service fixture")
                env["NATIVE_WEB_MODULE_CHECKS"]="1"
                env["COMBINED_TUTOR_API_IMAGE"]="camus-native-web-personal-api:probe"
            if os.environ.get("NATIVE_FINAL_ENGINES_CHECKS")=="1":
                if env.get("NATIVE_WEB_MODULE_CHECKS") != "1":
                    raise RuntimeError("Final engines require the complete approved native Web/parser/service fixture")
                env["NATIVE_FINAL_ENGINES_CHECKS"]="1"
                env["COMBINED_TUTOR_API_IMAGE"]="camus-native-final-engines-personal-api:probe"
            if os.environ.get("NATIVE_MANIM_WORKER_CHECKS")=="1":
                if env.get("NATIVE_FINAL_ENGINES_CHECKS") != "1":
                    raise RuntimeError("Contained Manim checks require the complete approved engine fixture")
                env["NATIVE_MANIM_WORKER_CHECKS"]="1"
                env["COMBINED_TUTOR_API_IMAGE"]="camus-native-manim-compatible-api:probe"
                env["CAMUS_MANIM_WORKER_IMAGE"]=subprocess.check_output(["docker","image","inspect","--format","{{.Id}}","camus-manim-worker:probe"],cwd=ROOT,env=env,text=True,timeout=20).strip()
            if os.environ.get("CONTEXT_RESOLUTION_CHECKS")=="1":
                env["CONTEXT_RESOLUTION_CHECKS"]="1"
                if os.environ.get("SELECTED_CONTEXT_CHECKS")=="1":env["SELECTED_CONTEXT_CHECKS"]="1"
                env["COMBINED_GATEWAY_IMAGE"]="camus-context-gateway:probe"
            if os.environ.get("SKILL_LIBRARY_CHECKS")=="1":
                env["SKILL_LIBRARY_CHECKS"]="1"
                env["COMBINED_GATEWAY_IMAGE"]="camus-skill-library-gateway:probe"
                if os.environ.get("SKILL_LIBRARY_WORKBENCH_CHECKS")=="1":
                    env["SKILL_LIBRARY_WORKBENCH_CHECKS"]="1"
                    env["SKILL_LIBRARY_RUNTIME_ENABLED"]="true"
                if os.environ.get("SKILL_LIBRARY_API_ONLY")=="1":env["SKILL_LIBRARY_API_ONLY"]="1"
            env["COMBINED_SHELL_IMAGE"]="camus-continuous-frontend:probe"
            if os.environ.get("CHATGPT_RECOVERY_UI_CHECKS")=="1":
                env["CHATGPT_RECOVERY_UI_CHECKS"]="1"
                env["COMBINED_GATEWAY_IMAGE"]="camus-chat-recovery-gateway:probe"
                env["COMBINED_SHELL_IMAGE"]="camus-chat-recovery-frontend:probe"
            if os.environ.get("CAPABILITY_READINESS_CHECKS")=="1":
                env["CAPABILITY_READINESS_CHECKS"]="1"
                env["COMBINED_GATEWAY_IMAGE"]="camus-unified-readiness-gateway:probe"
                env["COMBINED_SHELL_IMAGE"]="camus-unified-readiness-frontend:probe"
            if os.environ.get("MATERIAL_RESOLUTION_CHECKS")=="1":
                env["MATERIAL_RESOLUTION_CHECKS"]="1"
                if os.environ.get("UI_COHERENCE_CHECKS") in {"baseline","acceptance","probe","classroom"}:env["UI_COHERENCE_CHECKS"]=os.environ["UI_COHERENCE_CHECKS"]
                if os.environ.get("MATERIAL_SELECTION_CHECKS")=="1":env["MATERIAL_SELECTION_CHECKS"]="1"
                if os.environ.get("CHAT_RECOVERY_CHECKS")=="1":env["CHAT_RECOVERY_CHECKS"]="1"
                env["COMBINED_GATEWAY_IMAGE"]="camus-material-context-gateway:probe"
                env["COMBINED_SHELL_IMAGE"]="camus-material-context-frontend:probe"
                if os.environ.get("UI_COHERENCE_CHECKS")=="acceptance":env["COMBINED_SHELL_IMAGE"]="camus-ui-coherence-frontend:probe"
                if os.environ.get("MATERIAL_CATALOG_CHECKS")=="1":
                    # Metadata/storage acceptance on exact full25 API; no render/model operation.
                    sys.path.insert(0,str(ROOT/"deploy"))
                    from native_rollout import API_IMAGE
                    env["MATERIAL_CATALOG_CHECKS"]="1"
                    env["COMBINED_TUTOR_API_IMAGE"]=API_IMAGE

            if os.environ.get("SETTINGS_SYNC_CHECKS")=="1":
                env["SETTINGS_SYNC_CHECKS"]="1"
                env["COMBINED_GATEWAY_IMAGE"]="camus-settings-sync-gateway:probe"
                env["COMBINED_SHELL_IMAGE"]="camus-settings-sync-frontend:probe"

            if os.environ.get("UI_BRANDING_AUDIT") in {"baseline","acceptance","probe","classroom","reading"}:
                env["UI_BRANDING_AUDIT"]=os.environ["UI_BRANDING_AUDIT"]
                if os.environ.get("UI_CLASSROOM_CHECKS")=="1":
                    assert env["UI_BRANDING_AUDIT"]=="acceptance", "Full saved-Classroom expansion requires default-route acceptance"
                    env["UI_CLASSROOM_CHECKS"]="1"
                if os.environ.get("UI_AUDIT_CONTRAST")=="1":env["UI_AUDIT_CONTRAST"]="1"
                env["COMBINED_GATEWAY_IMAGE"]="sha256:fd075e2ba0d92e181507979bc9369804dc58ffae750ca06230cbc16937c434f2"
                env["COMBINED_SHELL_IMAGE"]="sha256:8d12f00d5e4fa6c20af9c0078ccd037c0b0a7aefc878b6519eb71f10088c6da6" if env["UI_BRANDING_AUDIT"]=="baseline" else "camus-ui-full-frontend:probe"

            if os.environ.get("UI_TOOL_PERMISSION_CHECKS") in {"baseline", "acceptance"}:
                assert env.get("MATERIAL_CATALOG_CHECKS")=="1", "Permission UI checks require the isolated full native fixture"
                env["UI_TOOL_PERMISSION_CHECKS"]=os.environ["UI_TOOL_PERMISSION_CHECKS"]
                env["COMBINED_CLASSROOM_IMAGE"]="sha256:97809766f628e05dcca7bae3a4da4559b85fa269f508888d2ed46c9d75b60118"
                if os.environ.get("UI_TOOL_PERMISSION_ONLY")=="1":env["UI_TOOL_PERMISSION_ONLY"]="1"
                env["COMBINED_GATEWAY_IMAGE"]="sha256:fd075e2ba0d92e181507979bc9369804dc58ffae750ca06230cbc16937c434f2"
                env["COMBINED_SHELL_IMAGE"]="camus-ui-full-frontend:probe"

            if os.environ.get("NATIVE_IDENTITY_CHECKS")=="1":
                if env.get("MATERIAL_CATALOG_CHECKS")!="1":
                    raise RuntimeError("Stock identity acceptance requires the approved full25 native fixture")
                env["COMBINED_TUTOR_API_IMAGE"]="camus-native-identity:probe"
                if os.environ.get("NATIVE_SYSTEM_COPY_CHECKS")=="1":env["NATIVE_SYSTEM_COPY_CHECKS"]="1"
                if os.environ.get("NATIVE_RUNTIME_COPY_CHECKS")=="1":env["NATIVE_RUNTIME_COPY_CHECKS"]="1"

            if os.environ.get("CLASSROOM_EXPORT_CHECKS")=="1":
                if not (env.get("UI_BRANDING_AUDIT")=="classroom" or (env.get("UI_BRANDING_AUDIT")=="acceptance" and env.get("UI_CLASSROOM_CHECKS")=="1")):
                    raise RuntimeError("Course export acceptance requires the saved-Classroom UI fixture")
                env["CLASSROOM_EXPORT_CHECKS"]="1"
                if os.environ.get("CLASSROOM_EXPORT_FORMATS")=="1":env["CLASSROOM_EXPORT_FORMATS"]="1"
                if os.environ.get("CLASSROOM_EXPORT_FORMATS_ONLY")=="1":
                    assert env.get("CLASSROOM_EXPORT_FORMATS")=="1", "Bounded format checks require explicit format acceptance"
                    env["CLASSROOM_EXPORT_FORMATS_ONLY"]="1"

            if os.environ.get("CLASSROOM_IDENTITY_CHECKS")=="1":
                assert env.get("MATERIAL_CATALOG_CHECKS")=="1", "Classroom identity checks require the isolated full native fixture"
                env["CLASSROOM_IDENTITY_CHECKS"]="1"
                if os.environ.get("CLASSROOM_PANE_COHERENCE_CHECKS")=="1":env["CLASSROOM_PANE_COHERENCE_CHECKS"]="1"
                env["COMBINED_CLASSROOM_IMAGE"]="camus-classroom-identity:probe"
                env["COMBINED_SHELL_IMAGE"]="camus-ui-full-frontend:probe"

            if os.environ.get("SAVED_MASTERY_UI_CHECKS")=="1":
                env["SAVED_MASTERY_UI_CHECKS"]="1"
            if os.environ.get("SAVED_VIDEO_UI_CHECKS")=="1":
                env["SAVED_VIDEO_UI_CHECKS"]="1"
            if os.environ.get("KNOWLEDGE_UI_CHECKS")=="1":
                env["KNOWLEDGE_UI_CHECKS"]="1"
            if os.environ.get("SAVED_BOOK_UI_CHECKS")=="1":
                env["SAVED_BOOK_UI_CHECKS"]="1"
                if os.environ.get("SAVED_BOOK_UI_ONLY")=="1":env["SAVED_BOOK_UI_ONLY"]="1"
            if os.environ.get("CHAT_RECOVERY_CHECKS")=="1" or env.get("SAVED_BOOK_UI_CHECKS")=="1" or env.get("KNOWLEDGE_UI_CHECKS")=="1" or env.get("SAVED_VIDEO_UI_CHECKS")=="1" or env.get("SAVED_MASTERY_UI_CHECKS")=="1":
                assert env.get("MATERIAL_CATALOG_CHECKS")=="1" and env.get("CLASSROOM_IDENTITY_CHECKS")=="1", "Expanded native UI checks require the exact full native identity fixture"
                env["COMBINED_GATEWAY_IMAGE"]="sha256:fd075e2ba0d92e181507979bc9369804dc58ffae750ca06230cbc16937c434f2"

            if os.environ.get("BACKGROUND_LIMIT_CHECKS")=="1":
                assert env.get("MATERIAL_CATALOG_CHECKS")=="1" and env.get("CLASSROOM_IDENTITY_CHECKS")=="1", "Adaptive backgrounds require the exact full native identity fixture"
                env["COMBINED_GATEWAY_IMAGE"]="camus-background-limits-gateway:probe"
                env["COMBINED_SHELL_IMAGE"]="camus-ui-full-frontend:probe"
                env["BACKGROUND_LIMIT_CHECKS"]="1"

            if packaged_provider or os.environ.get("PORTABLE_RUNTIME_CHECKS") == "1":
                if not packaged_provider and (os.environ.get("NATIVE_DESKTOP_UI_ONLY") != "1" or env.get("BACKGROUND_LIMIT_CHECKS") != "1"):
                    raise RuntimeError("Portable runtime acceptance requires the full isolated native desktop profile")
                import hashlib
                receipt=json.loads((ARTIFACTS/"desktop-runtime-candidate.private.json").read_text(encoding="utf-8"))
                if receipt["scope"] != "private-local-personal-only" or receipt["publicRedistributionCleared"] is not False:
                    raise RuntimeError("This fixture accepts only the recorded private local packaging candidate")
                for name,expected in receipt["firstPartyInputs"].items():
                    if name != "deploy/Caddyfile" and not (name.startswith("services/native-engine/") and Path(name).suffix==".py" and len(Path(name).parts)==3):
                        raise RuntimeError("Unexpected packaged application source")
                    if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:
                        raise RuntimeError("Packaged first-party source differs from the acceptance input")
                for role,key in [("tutor","COMBINED_TUTOR_API_IMAGE"),("proxy","COMBINED_PROXY_IMAGE")]:
                    image=receipt["images"][role]["image"]
                    if not image.startswith("sha256:") or len(image)!=71:
                        raise RuntimeError("An immutable packaged runtime image is required")
                    env[key]=subprocess.check_output(["docker","image","inspect","--format","{{.Id}}",image],cwd=ROOT,env=env,text=True,timeout=20).strip()
                proxy_hash=receipt["packagedProxySha256"]
                if len(proxy_hash)!=64 or any(c not in "0123456789abcdef" for c in proxy_hash) or receipt["loopbackHosts"]!=["shell.localhost","localhost"]:
                    raise RuntimeError("Unexpected packaged loopback configuration")
                env["PACKAGED_PROXY_SHA256"]=proxy_hash
                env["PORTABLE_RUNTIME_CHECKS"]="1"

            if ui_images is not None:
                expected = {"COMBINED_" + key + "_IMAGE" for key in
                            ("SHELL", "CLASSROOM", "GATEWAY", "TUTOR_API", "TUTOR_WEB")}
                if (env.get("UI_BRANDING_AUDIT") != "acceptance" or set(ui_images) != expected
                        or not all(re.fullmatch(r"sha256:[0-9a-f]{64}", v) for v in ui_images.values())):
                    raise ValueError("Full UI acceptance requires five immutable local image IDs")
                if packaged_provider and env["COMBINED_TUTOR_API_IMAGE"] != ui_images["COMBINED_TUTOR_API_IMAGE"]:
                    raise ValueError("Pass the exact packaged Tutor image from the private runtime receipt")
                env.update(ui_images)
                env["CAMUS_UI_CONTAINED"] = "1"
                if provider_only:
                    env.pop("UI_BRANDING_AUDIT")
                    env["PROVIDER_LIFECYCLE_CHECKS"] = "1"
                if source_only:
                    env.pop("UI_BRANDING_AUDIT")
                    env["SOURCE_PROVIDER_CHECKS"] = "1"
                if home_only:
                    env.pop("UI_BRANDING_AUDIT")
                    env["STUDY_HOME_CHECKS"] = "1"
                if settings_only:
                    if not all(env.get(key) == "1" for key in ("SETTINGS_SYNC_CHECKS", "CHAT_RECOVERY_CHECKS")):
                        raise ValueError("The Settings suite requires assignment and chat recovery checks")
                    env.pop("UI_BRANDING_AUDIT")  # Dedicated workflow run, no route inventory.
                # Only Caddy needs loopback ingress. Keep the two application networks internal.
                overrides = {"caddy": {"networks": ["test-ingress"]}}
                if source_only:
                    # Native media presets support operator-defined endpoints.
                    # Never relax workspace URL validation or change owner settings.
                    media = {}
                    for prefix in ("TTS_OPENAI", "ASR_OPENAI", "IMAGE_OPENAI", "VIDEO_SEEDANCE", "SEARXNG"):
                        media[prefix + "_BASE_URL"] = "http://model-fixture:9001" + (
                            "" if prefix in ("VIDEO_SEEDANCE", "SEARXNG") else "/v1"
                        )
                        if prefix != "SEARXNG":
                            media[prefix + "_API_KEY"] = "synthetic-fixture-key"
                    overrides["classroom"] = {"environment": media}
                    if os.environ.get("CAMUS_MEDIA_SWITCH") in ("1", "queued"):
                        # Only deployment-owned test URLs can address the private fixture.
                        # Exercise the actual slot resolver without loosening URL validation.
                        providers = {}
                        for label, key in (("primary", "synthetic-fixture-key"), ("alternate", "synthetic-alternate-key")):
                            for preset, model in (("openai-tts", "gpt-4o-mini-tts"),
                                                  ("openai-whisper", "gpt-4o-mini-transcribe"),
                                                  ("openai-image", "gpt-image-2"),
                                                  ("seedance", "doubao-seedance-2-0-260128")):
                                url = "http://model-fixture:9001" + ("" if preset == "seedance" else "/v1")
                                providers[label + "-" + preset] = {
                                    "preset":preset, "apiKey":key, "baseUrl":url, "models":[model],
                                }
                        providers["local-search"] = {"preset":"searxng","baseUrl":"http://model-fixture:9001"}
                        config_file = folder / "media-test.yml"
                        config_file.write_text(json.dumps({"providers":providers, "slots":{}}), encoding="utf-8")
                        overrides["classroom"] = {
                            "environment":{"OPENMAIC_CONFIG":"/tmp/media-test.yml"},
                            "volumes":[{"type":"bind", "source":str(config_file.resolve()),
                                        "target":"/tmp/media-test.yml", "read_only":True}],
                        }
                        env["CAMUS_MEDIA_SWITCH"] = os.environ["CAMUS_MEDIA_SWITCH"]
                (folder / "isolated-ui.json").write_text(json.dumps({
                    "networks": {"edge": {"internal": True}, "test-ingress": {}},
                    "services": overrides,
                }), encoding="utf-8")
                (out / "ui-images.json").write_text(json.dumps(ui_images, indent=2), encoding="utf-8")
            # Freeze every mutable fixture tag before metadata probes and up.
            # Another build cannot change the image under a running acceptance.
            for image_key in ["COMBINED_SHELL_IMAGE","COMBINED_CLASSROOM_IMAGE","COMBINED_GATEWAY_IMAGE","COMBINED_TUTOR_API_IMAGE","COMBINED_TUTOR_WEB_IMAGE"]:
                env[image_key]=subprocess.check_output(["docker","image","inspect","--format","{{.Id}}",env[image_key]],cwd=ROOT,env=env,text=True,timeout=20).strip()
            command=["docker","run","--rm","--network","none","--read-only","--cap-drop","ALL","--security-opt","no-new-privileges:true","--entrypoint","node"]
            if env.get("UI_BRANDING_AUDIT"):
                routes_read="const f=require('fs');process.stdout.write(f.readFileSync('/repo/.phase0-artifacts/continuous-app/routes.json','utf8'))"
                env["UI_AUDIT_ROUTES"]=json.dumps(json.loads(subprocess.check_output([*command,env["COMBINED_SHELL_IMAGE"],"-e",routes_read],cwd=ROOT,env=env,text=True,timeout=30))["owners"])
                if env["UI_BRANDING_AUDIT"] in {"acceptance","probe","classroom","reading"}:
                    asset_read="const f=require('fs');process.stdout.write(f.readFileSync('/repo/.phase0-artifacts/continuous-app/brand-assets.json','utf8'))"
                    env["UI_AUDIT_ASSETS"]=subprocess.check_output([*command,env["COMBINED_SHELL_IMAGE"],"-e",asset_read],cwd=ROOT,env=env,text=True,timeout=30)

            if env.get("UI_TOOL_PERMISSION_CHECKS"):
                rich_read="const f=require('fs'),m=JSON.parse(f.readFileSync('/repo/.phase0-artifacts/continuous-app/.next/react-loadable-manifest.json','utf8'));process.stdout.write(JSON.stringify(Object.entries(m).filter(([k])=>k.includes('InlineMarkdown.tsx -> ./RichInlineMarkdown')).flatMap(([,v])=>v.files.filter(f=>f.endsWith('.js')))))"
                files=json.loads(subprocess.check_output([*command,env["COMBINED_SHELL_IMAGE"],"-e",rich_read],cwd=ROOT,env=env,text=True,timeout=30))
                assert files and all(f.startswith('static/chunks/') and f.endswith('.js') for f in files)
                env["UI_TOOL_RICH_CHUNKS"]=json.dumps(files)
            action_read="const f=require('fs');process.stdout.write(f.readFileSync('/repo/.phase0-artifacts/continuous-app/native-actions.json','utf8'))"
            actions=json.loads(subprocess.check_output([*command,env["COMBINED_SHELL_IMAGE"],"-e",action_read],cwd=ROOT,env=env,text=True,timeout=30))
            native_read="const f=require('fs'),m=JSON.parse(f.readFileSync('/app/.next/server/server-reference-manifest.json','utf8'));process.stdout.write(JSON.stringify(Object.fromEntries(Object.entries(m.node).map(([id,v])=>[id,{filename:v.filename,exportedName:v.exportedName}]))))"
            native_actions=json.loads(subprocess.check_output([*command,env["COMBINED_CLASSROOM_IMAGE"],"-e",native_read],cwd=ROOT,env=env,text=True,timeout=30))
            if actions!=native_actions:raise RuntimeError("Frontend and native Server Action builds do not match")
            if len(actions)!=1 or next(iter(actions.values()))!={"filename":"lib/workbench/workspace-actions.ts","exportedName":"deleteWorkspaceSession"}:
                raise RuntimeError("Native action inventory changed")
            env["CLASSROOM_DELETE_WORKSPACE_ACTION"]=next(iter(actions))
            env["CONTINUOUS_FRONTEND_CHECKS"]="1"
            if os.environ.get("UI_COHERENCE_MOBILE_CHECKS")=="1":env["UI_COHERENCE_MOBILE_CHECKS"]="1"
            if os.environ.get("UI_COHERENCE_RETRY_CHECKS")=="1":env["UI_COHERENCE_RETRY_CHECKS"]="1"
            if os.environ.get("CONTINUOUS_STATE_CHECKS")=="1":env["CONTINUOUS_STATE_CHECKS"]="1"
            if os.environ.get("CONTINUOUS_APPEARANCE_CHECKS")=="1":env["CONTINUOUS_APPEARANCE_CHECKS"]="1"
            if os.environ.get("COMPOSER_BACKGROUND_UI_ONLY")=="1":env["COMPOSER_BACKGROUND_UI_ONLY"]="1"
            if os.environ.get("NATIVE_DESKTOP_UI_ONLY")=="1":
                assert env.get("BACKGROUND_LIMIT_CHECKS")=="1" and env.get("DIRECT_WORKSPACE_UI_CHECKS")=="1", "Native desktop checks require the isolated full native fixture"
                binary=(ARTIFACTS/"desktop-target/release/camus-station.exe").resolve()
                assert binary.is_relative_to(ARTIFACTS.resolve()) and binary.is_file(), "Build the exact private desktop candidate first"
                env["CAMUS_DESKTOP_BINARY"]=str(binary)
                env["NATIVE_DESKTOP_UI_ONLY"]="1"
            if os.environ.get("ADAPTIVE_BACKGROUND_UI_ONLY")=="1":
                assert env.get("BACKGROUND_LIMIT_CHECKS")=="1", "Adaptive wallpaper UI requires the original-image gateway"
                env["ADAPTIVE_BACKGROUND_UI_ONLY"]="1"
                supplied=os.environ.get("CAMUS_WALLPAPER_CASES_FILE")
                if supplied:
                    cases_path=Path(supplied).resolve()
                    assert cases_path.is_relative_to(ARTIFACTS.resolve()) and cases_path.is_file(), "Use a private local wallpaper case list"
                    env["CAMUS_WALLPAPER_FILES"]=json.dumps(json.loads(cases_path.read_text(encoding="utf-8")))

            if os.environ.get("CONTINUOUS_WORK_CHECKS")=="1":env["CONTINUOUS_WORK_CHECKS"]="1"
            if os.environ.get("CONTINUOUS_LIGHT_CHECKS")=="1":env["CONTINUOUS_LIGHT_CHECKS"]="1"
            if os.environ.get("CONTINUOUS_EXPIRY_CHECKS")=="1":env["CONTINUOUS_EXPIRY_CHECKS"]="1"
            if os.environ.get("CONTINUOUS_ASSET_FAILURE_CHECKS")=="1":env["CONTINUOUS_ASSET_FAILURE_CHECKS"]="1"
            if os.environ.get("CONTINUOUS_SCROLL_CHECKS")=="1":env["CONTINUOUS_SCROLL_CHECKS"]="1"
        empty = folder / "empty.env"
        empty.write_text("", encoding="utf-8")
        run(project, env, empty, out)
    print("NOT CLAIMED: native token invalidation outside Caddy, TLS, multi-user identity migration, model calls or full upstream parity", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Only known sanitized RuntimeError text; other exception types can
        # contain request or environment details, so print their type alone.
        print("FAIL combined native SSO: " + type(exc).__name__, file=sys.stderr)
        if isinstance(exc, RuntimeError):
            print(str(exc), file=sys.stderr)
        raise SystemExit(1)
