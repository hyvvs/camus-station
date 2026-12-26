"""Fresh private runtime bootstrap/restart acceptance, with synthetic data only.

Uses the recorded approved local image recipe on an isolated project and port.
No external network, real provider/login, copied account or owner volume.
"""
from pathlib import Path
from contextlib import ExitStack
import argparse
import ast
import hashlib
from http.client import HTTPConnection
from http.cookies import SimpleCookie
import json
import os
import secrets
import socket
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'deploy'))
from prepare_continuous_context import guard_local_desktop_storage
sys.path.insert(0,str(ROOT/'deploy/desktop'))
from prepare_runtime import inventory
PORT=18107


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', choices=['windows','macos'],
                        help='Generate and check a private candidate without replacing desktop setup receipts')
    parser.add_argument('--packaged-classroom', help='Use the pinned desktop images in place of mounted test sites')
    parser.add_argument('--tutor', help='Local candidate Chat API ID for isolated deployment checks')
    parser.add_argument('--shell', help='Local candidate shell ID for isolated deployment checks')
    parser.add_argument('--gateway', help='Local candidate gateway ID, only for isolated deployment checks')
    parser.add_argument('--providers', help='Full private API image ID for optional provider checks')
    parser.add_argument('--upgrade', action='store_true',
                        help='Rehearse a four-service rollback and forward upgrade in a synthetic workspace')
    parser.add_argument('--chat-controls', action='store_true', help='Check the synthetic Chat with headless Playwright')
    parser.add_argument('--source-capture',action='store_true',help='Test original material grants in a fresh project')
    parser.add_argument('--documents', action='store_true', help='Exercise resumable cross-engine PDF evidence')
    parser.add_argument('--document-ui', action='store_true', help='Exercise PDF search from the existing library')
    parser.add_argument('--lesson-snapshots', help='Synthetic fixture directory name from check_classroom_job_recovery')
    parser.add_argument('--collections', action='store_true', help='Check native folders and recording seek across restart')
    parser.add_argument('--direct-lesson', type=Path, help='Private Classroom test copy for offline generation')
    parser.add_argument('--interrupt-guided', action='store_true',
                        help='Stop two disposable services mid-lesson, then verify permission renewal')
    parser.add_argument('--guided-restore', action='store_true',
                        help='Cold-copy synthetic volumes and recheck guided courses, discussions and permission removal')
    parser.add_argument('--private-sites', nargs=2, metavar=('SHELL', 'CLASSROOM'),
                        help='Offline site build directories for private recovery tests only')
    parser.add_argument('--method-recovery', action='store_true',
                        help='Check synthetic path feedback before and after a full cold restore')
    parser.add_argument('--paired-skills', action='store_true', help='Enable Classroom skills only in the private Skills restore fixture')
    parser.add_argument('--upgrade-skills', action='store_true', help='Restore a pre-reader personal installation with its original identity')
    args=parser.parse_args()
    if args.upgrade_skills and (not args.paired_skills or os.environ.get("CAMUS_CHECK_SKILL_PACKAGES")!="1"):
        parser.error('Skill upgrade needs the paired Skills package rehearsal')
    if args.paired_skills and not (args.method_recovery and args.chat_controls):
        parser.error('Paired Skills require the isolated method restore and browser checks')
    packaged_upgrade = args.upgrade and args.providers and args.gateway
    if args.packaged_classroom and (args.private_sites or not args.shell or not (args.method_recovery or packaged_upgrade)):
        parser.error('Packaged rehearsal needs a pinned shell and method recovery or a provider upgrade without mounted sites')
    if args.method_recovery and (not (args.candidate and (args.private_sites or args.packaged_classroom) and args.gateway and args.tutor)
            or args.guided_restore or args.providers or args.upgrade or args.documents or args.source_capture):
        parser.error('Method recovery requires its own private site candidate and synthetic storage')
    cold_restore=args.guided_restore or args.method_recovery
    if args.interrupt_guided and not (args.guided_restore and args.private_sites):
        parser.error('Planner interruption requires the private guided restore')
    if args.private_sites and not cold_restore:
        parser.error('Private test builds require --guided-restore or --method-recovery')
    if args.guided_restore and not (args.direct_lesson and args.gateway and args.documents
                                    and args.candidate and not args.providers and not args.upgrade):
        parser.error('Guided restore requires a private documents and direct lesson candidate')
    if args.direct_lesson and not args.collections:
        parser.error('Direct generation requires --collections')
    if args.collections and not (args.candidate and args.document_ui):
        parser.error('Collection checks require a private --candidate and --document-ui')
    lesson_snapshots=args.lesson_snapshots
    if lesson_snapshots and not (args.candidate and (args.source_capture or args.documents)):
        parser.error('Lesson verification requires a private candidate and source capture')
    document_ui=args.document_ui
    documents=args.documents
    source_capture=args.source_capture or documents
    chat_controls=args.chat_controls
    upgrade=args.upgrade
    if upgrade and not args.providers:
        parser.error('--upgrade requires the optional provider candidate')
    if upgrade:
        previous={
            'gateway':'sha256:a726e45f5a99c6df9635368a9a535fc62d9bb9d0dc9a73ca3a9db1b78694f840',
            'shell':'sha256:7611226c9437a6b0fdc4736786c144efc4532d6b6e7b3bd370370f1194fca4ce',
            'classroom':'sha256:2f6a2a4ca9592512ffe5b5bdcf7d9accbbb71f603d23098cc52b0bae51f79543',
        }
        subprocess.run(['docker','image','inspect',*previous.values()],check=True,capture_output=True,timeout=25)
    if args.providers and not args.candidate:
        parser.error('--providers requires --candidate')
    if args.tutor and (not args.candidate or args.providers):
        parser.error('--tutor requires an isolated candidate without an optional provider override')
    if args.shell and not args.candidate:
        parser.error('--shell requires --candidate')
    if args.gateway and not args.candidate:
        parser.error('--gateway requires --candidate')
    verify_message=bool(args.gateway)
    candidate=args.candidate
    guard_local_desktop_storage()
    if candidate:
        from generate_recipe import generate
        pointer=generate(candidate,gateway_image=args.gateway,provider_image=args.providers,shell_image=args.shell,tutor_image=args.tutor,classroom_image=args.packaged_classroom)
    else:
        pointer=json.loads((ROOT/'.phase0-artifacts/desktop-runtime-recipe.private.json').read_text(encoding='utf-8'))
    assert pointer['scope']=='private-local-personal-only' and pointer['publicRedistributionCleared'] is False
    folder=Path(pointer['folder']).resolve()
    assert folder.is_relative_to((ROOT/'.phase0-artifacts').resolve())
    runtime_host=pointer['runtimeHostname'];assert runtime_host in {'localhost','shell.localhost'}
    original=folder/'compose.runtime.json'
    assert hashlib.sha256(original.read_bytes()).hexdigest()==pointer['composeSha256']
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',PORT))
    owner=inventory()
    project='camus-runtime-smoke-'+secrets.token_hex(5)
    out=ROOT/'.phase0-artifacts'/project;out.mkdir(parents=True)
    config=json.loads(original.read_text(encoding='utf-8'))
    assert len(config['services'])==10
    if documents or args.paired_skills:
        # Only the temporary fixture. The native original-byte reader requires
        # the configured Classroom runtime, even for an idle source.
        config['services']['classroom']['environment']['OPENMAIC_AGENT_RUNTIME_ENABLED']='true'
    for network in config['networks'].values():network['internal']=True
    # Docker Desktop's published loopback port needs an ingress interface.
    # Only the fixed reverse proxy joins it; all engines remain no-egress.
    config['networks']['test-ingress']={}
    config['services']['caddy']['networks']['test-ingress']=None
    compose_file=out/'compose.private.json';compose_file.write_text(json.dumps(config),encoding='utf-8')
    password=secrets.token_urlsafe(32)
    values={name:secrets.token_hex(24) for name in ['GATEWAY_LOCAL_SUBJECT','GATEWAY_SESSION_SECRET','GATEWAY_INTERNAL_SECRET','CAMUS_CLASSROOM_SKILLS_KEY','PERSISTENCE_POSTGRES_PASSWORD']}
    if args.upgrade_skills:
        # Simulate the original Compose overlay and untouched pre-upgrade dotenv.
        reader_key = "CAMUS_CLASSROOM_SKILLS_KEY"
        values.pop(reader_key)
        readers = {name: service["environment"].pop(reader_key)
                   for name, service in config["services"].items() if reader_key in service.get("environment", {})}
        assert set(readers) == {"gateway", "classroom"}
    values['MERGE_PROXY_PORT']=str(PORT)
    def command(args,*,input=None,timeout=120,check=True):
        result=subprocess.run([str(x) for x in args],cwd=ROOT,input=input,capture_output=True,timeout=timeout)
        if check and result.returncode:
            text=(result.stdout+result.stderr).decode('utf-8',errors='replace')
            for value in [password,*values.values()]:text=text.replace(value,'<synthetic-secret>')
            (out/'failure.private.log').write_text(text[-8000:],encoding='utf-8')
            raise RuntimeError(f'Isolated fresh-runtime command failed (exit {result.returncode})')
        return result
    gateway_image=config['services']['gateway']['image']
    verifier=command(['docker','run','--rm','--pull','never','-i','--network','none','--read-only','--tmpfs','/tmp','--entrypoint','python',gateway_image,'-c','from identity import hash_password; import sys; print(hash_password(sys.stdin.read()))'],input=password.encode()).stdout.decode().strip()
    assert verifier.startswith('scrypt$16384$8$1$')
    values['GATEWAY_LOCAL_PASSWORD_SCRYPT']=verifier
    env_file=out/'synthetic.env';env_file.write_text(''.join(f'{key}=\'{value}\'\n' for key,value in values.items()),encoding='utf-8')
    compose_args=['docker','compose','--env-file',str(env_file),'-f',str(compose_file),'-p',project]
    for profile in ['local','identity','tutor-core','classroom']:compose_args+=['--profile',profile]
    def compose(*parts,**kwargs):
        if args.packaged_classroom and parts[:4] == ('exec','-T','-w','/tmp/gateway'):
            parts = (*parts[:3], '/gateway', *parts[4:])
        return command([*compose_args,*parts],**kwargs)
    def health():
        end=time.monotonic()+150
        while time.monotonic()<end:
            try:
                c=HTTPConnection('127.0.0.1',PORT,timeout=3)
                c.request('GET','/gateway/health',headers={'Host':f'shell.localhost:{PORT}'})
                r=c.getresponse();body=r.read();c.close()
                if r.status==200 and json.loads(body).get('identityMode')=='explicit-single-local-owner':
                    result=compose('exec','-T','gateway','python','-c',"import urllib.request as u; assert u.urlopen('http://tutor-core-api:8001/api/auth/status',timeout=3).status==200; assert u.urlopen('http://classroom:3000/api/health',timeout=3).status==200",check=False,timeout=12)
                    if result.returncode==0:return
            except (OSError,ValueError,subprocess.TimeoutExpired):pass
            time.sleep(1)
        raise RuntimeError('Fresh full-runtime readiness timed out')
    checks=[]
    started=False
    stack=ExitStack()
    try:
        site_hashes={}
        if cold_restore:
            from guided_restore import storage, private_sites, cold_copy
            pending=storage(stack,config)
            site_hashes=private_sites(stack,config,args.private_sites) if args.private_sites else {}
            compose_file.write_text(json.dumps(config),encoding='utf-8')
            print("Isolated course rehearsal prepared",flush=True)
        compose('config','--quiet')
        tree=ast.parse((ROOT/'deploy/provision_local_owner.py').read_text(encoding='utf-8'))
        key_bootstrap=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='KEY_BOOTSTRAP' for t in n.targets))
        started=True
        compose('run','--rm','--no-deps','--pull','never','-T','--entrypoint','python','gateway','-c',key_bootstrap)
        auth_bootstrap="""import bcrypt,json,os,sys
from pathlib import Path
p=Path('/app/data/user/settings/auth.json');p.parent.mkdir(parents=True,exist_ok=True)
auth={'version':1,'enabled':True,'username':'workspace-owner','password_hash':bcrypt.hashpw(sys.stdin.buffer.read(),bcrypt.gensalt()).decode(),'token_expire_hours':24,'cookie_secure':False,'private_login_hosts':[]}
with os.fdopen(os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:json.dump(auth,f)
"""
        compose('run','--rm','--no-deps','--pull','never','-T','--entrypoint','python','tutor-core-api','-c',auth_bootstrap,input=password.encode())
        checks.append('Fresh gateway signing key and internal native authentication bootstrap')
        guard_local_desktop_storage()
        compose('up','-d','--no-build','--pull','never',timeout=180)
        health();checks.append('Actual shell/gateway/both native engines are ready on the isolated loopback port')
        if cold_restore:
            status=HTTPConnection('127.0.0.1',PORT,timeout=15)
            status.request("GET","/chat",headers={"Host":f"{runtime_host}:{PORT}"})
            result=status.getresponse()
            assert result.status==200 and result.read(), f"Shell returned HTTP {result.status}"
            status.close()
        packages = args.method_recovery and chat_controls and os.environ.get("CAMUS_CHECK_SKILL_PACKAGES")=="1"
        if packages:
            assert project.startswith('camus-runtime-smoke-')
            compose('exec','-T','-w','/tmp/gateway','gateway','python','-B','-',input=b"""
import io,zipfile
from identity import GatewayConfig
from skill_registry import SkillRegistry,ReviewedImport
from skill_archives import inspect_zip

config = GatewayConfig.from_env()
owner = config.local_subject
registry = SkillRegistry(config.state_dir / 'skills')
assert config.local_workspace and not registry.list(owner)
def edition(text):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        archive.writestr('SKILL.md', text)
        archive.writestr('LICENSE', 'Synthetic test notice')
    raw = stream.getvalue()
    return raw, ReviewedImport(inspect_zip(raw).sha256, 'SKILL.md', 'study-package',
        'Study package', ('MIT',), ('LICENSE',), 'synthetic', 'TEST-RESTORE', True)
row = registry.install(owner, *edition('An exercise'))
registry.stage_update(owner,'study-package', *edition('A revised exercise'),
    expected_revision=row['revision'],installation_id=row['installationId'])
""")
        if chat_controls:
            history_scope = ""
            if os.environ.get("CAMUS_CHECK_SKILL_BUILDER")=="1":
                assert packages and project.startswith("camus-runtime-smoke-")
                fixture = compose('exec','-T','tutor-core-api','python','-B','-',input=b"""
import asyncio
from deeptutor.services.session import get_session_store

async def seed():
    store=get_session_store()
    sid="synthetic-draft"
    assert await store.get_session(sid) is None
    await store.create_session(title="Draft example",session_id=sid)
    await store.add_message(sid,"user","Private example")
    await store.add_message(sid,"assistant","Ask for a counterexample.",metadata={"note":"Hidden trace"})
    await store.add_message(sid,"user","Give a hint.")
    await store.add_message(sid,"assistant","Try this later.")
    from deeptutor.services.path_service import get_path_service
    paths=get_path_service()
    root=paths.get_public_outputs_root().resolve()
    relative="workspace/chat/chat/sample/exec/notes.md"
    file=(root / relative).resolve()
    assert file.is_relative_to(root) and not file.exists()
    file.parent.mkdir(parents=True,exist_ok=True)
    with file.open("x", encoding="utf-8") as stream:
        stream.write("Ice expands.")
    assert paths.resolve_public_output_path(relative)==file
    sid="synthetic-artifacts"
    assert await store.get_session(sid) is None
    await store.create_session(title="Generated example",session_id=sid)
    await store.add_message(sid,"user","Explain floating ice.")
    page='<h2>Floating ice</h2><p>Density matters.</p><label><input type="radio" name="state" value="Solid">Ice</label><button data-camus-copy="Density">Copy term</button><script>window.injected=1</script><img src="/unrequested-pixel">'
    await store.add_message(sid,"assistant",chr(10).join(("```html", page, "```")),
        attachments=[{"type":"document","filename":"notes.md","mime_type":"text/markdown",
                      "url":"/files/outputs/"+relative,"generated":True}])

    from pathlib import Path
    from types import SimpleNamespace
    from deeptutor.services.workspace import get_content_workspace_service
    from deeptutor.services.workspace.context import workspace_context
    from deeptutor.services.notebook.service import NotebookManager
    from deeptutor.services.session.artifact_attachments import artifact_attachments, StreamEventType
    service = get_content_workspace_service()
    wid = service.create_workspace("Output history")["workspace_id"]
    with workspace_context(wid):
        sid = "synthetic-published"
        scoped = get_session_store()
        assert await scoped.get_session(sid) is None
        await scoped.create_session(title="Seminar results",session_id=sid)
        parent = await scoped.add_message(sid,"user","Create an exercise.")
        ctx = service.create_runtime_context(capability="chat",session_id=sid,turn_id="example",workspace_id=wid)
        with Path(ctx.output_dir,"Exercise.md").open("x", encoding="utf-8") as file:
            file.write("Published exercise")
        item, = service.publish(service.binding_by_id(wid), [{"path":ctx.logical_output_dir+"/Exercise.md"}])
        assert item.generated and item.data_workspace_id == wid
        event = SimpleNamespace(type=StreamEventType.TOOL_RESULT,metadata={"tool_metadata":{"workspace_items":[item.to_dict()]}})
        published = await scoped.add_message(sid,"assistant","Exercise ready",attachments=artifact_attachments(event))
        await scoped.add_message(sid,"assistant","Alternative exercise",parent_message_id=parent)
        await scoped.update_session_preferences(sid,{"selected_branches":{str(parent):published}})
        other = "synthetic-second"
        await scoped.create_session(title="Field observations",session_id=other)
        await scoped.add_message(other,"user","Recap the field trip.")
        await scoped.add_message(other,"assistant","Survey notes ready")
        NotebookManager().create_notebook("Seminar notes")
    print("SCOPE="+wid)

asyncio.run(seed())
""")
                history_scope = next(line[6:] for line in fixture.stdout.decode().splitlines() if line.startswith("SCOPE="))
            if os.environ.get("CAMUS_CHECK_RESEARCH_UI") == "1":
                subprocess.run(['node',str(ROOT/'deploy/tests/check_research_ui.cjs'),
                                f'http://{runtime_host}:{PORT}',str(out)],cwd=ROOT,timeout=140,check=True)
                checks.append('Research design, three Settings editors and device-local rollback')
            subprocess.run(['node',str(ROOT/'deploy/tests/check_chat_controls.cjs'),
                            f'http://{runtime_host}:{PORT}',str(out)],cwd=ROOT,timeout=185,check=True,
                            env={**os.environ,"CAMUS_OUTPUT_HISTORY_SCOPE": history_scope})
            checks.append('Chat controls on desktop and compact displays in a fresh browser')
            def check_classroom_receipts():
                if args.paired_skills and os.environ.get("CAMUS_CHECK_SKILL_PICKERS")=="1":
                    compose('exec','-T','classroom','node','-e',"""
const fs=require("node:fs"),root="data/.camus-skill-jobs";
const keys=fs.readdirSync(root);
if(keys.length<2)throw Error('Missing opening decisions');
for(const key of keys){
  const files=fs.readdirSync(root+"/"+key);
  if(!files.length || ![key,...files,...files.map(f=>fs.readFileSync(root+"/"+key+"/"+f,"utf8"))]
    .every(value=>/^[a-f0-9]{64}$/.test(value)))throw Error('Invalid decision');
}
""")
            check_classroom_receipts()
        jar=SimpleCookie()
        def browser_request(method,path,body=None,extra=None,host=runtime_host,*,jar=jar):
            headers={'Host':f'{host}:{PORT}','Origin':f'http://{host}:{PORT}'}
            if jar:headers['Cookie']='; '.join(f'{k}={v.value}' for k,v in jar.items())
            if extra:headers.update(extra)
            if body is not None:headers.setdefault('Content-Type','application/json')
            c=HTTPConnection('127.0.0.1',PORT,timeout=15);c.request(method,path,body=body,headers=headers)
            response=c.getresponse();data=response.read()
            for key,value in response.getheaders():
                if key.lower()=='set-cookie':jar.load(value)
            status=response.status;c.close();return status,data
        status,body=browser_request('GET','/')
        assert status==200 and b'Camus Station' in body
        checks.append('The configured loopback hostname serves the actual shared Camus workspace')
        status,body=browser_request('GET','/gateway/auth/csrf');assert status==200
        csrf=json.loads(body)['csrfToken']
        status,body=browser_request('POST','/gateway/workspace/open',b'{}',{'X-CSRF-Token':csrf})
        assert status==200 and json.loads(body)['authenticated'] is True
        # Opening the workspace issues a session-specific CSRF value.
        # Subsequent actions must use it, including the origin rejection check.
        status,body=browser_request('GET','/gateway/auth/csrf')
        assert status==200 and json.loads(body)['authenticated'] is True
        csrf=json.loads(body)['csrfToken']
        status,body=browser_request('GET','/gateway/auth/session');session=json.loads(body)
        assert status==200 and session['authenticated'] is True and session['nativeDeeptutorCredentialProvisioned'] is True
        status,body=browser_request('GET','/native/tutor/api/auth/status')
        assert status==200 and json.loads(body)['authenticated'] is True, f'Native loopback transport status {status}'
        status,body=browser_request('GET','/api/health');assert status==200
        checks.append('The configured loopback session reaches both real native transports without a separate sign-in')
        if packages:
            import re
            from check_skill_packages import verify_starter
            status,body=browser_request('GET','/gateway/skill-library/draft-context')
            tab_owner=json.loads(body)['draftContext']
            assert status==200 and re.fullmatch(r'[a-f0-9]{64}',tab_owner)
            def check_permissions(sid):
                import zipfile
                for name,prompt in (("sample","Ask for a worked example."),("change","Ask for a second example."),
                                    ("alternate-update","Use a contrasting example.")):
                    with zipfile.ZipFile(out/(name+".zip"),"w") as archive:
                        if name == "sample":
                            archive.writestr("other/run.py", "INACTIVE_FIXTURE_CONTENT")
                            archive.writestr("other/SKILL.md","---\nname: alternate\ndescription: Review vocabulary\n---\nDraft")
                        archive.writestr("demo/SKILL.md","---\nname: study-sample\n---\n"+prompt)
                        fields = [{"name":"chapter","label":"Chapter","type":"number","required":True},
                                  {"name":"focus","label":"Focus","type":"choice",
                                   "options":["Practice" if name == "sample" else "Discuss","Review"]}]
                        archive.writestr("demo/commands/contrast.md", "Contrast $1 with $2.")
                        archive.writestr("demo/commands/book/check_notes.md",
                                         "---\narguments: [topic, source_book]\n---\nRead $topic with $source_book.")
                        archive.writestr("demo/commands/connect.md", "---\narguments: [topic, source_book]\nargument-hint: '[topic] [book]'\n---\nStudy $topic.\nConnect $source_book with $0.")
                        archive.writestr("demo/skill.ui.json", json.dumps({"commands":[
                            {"name":"review","label":"Review chapter","fields":fields}]}))
                        archive.writestr("LICENSE","SPDX-License-Identifier: MIT\nSynthetic fixture.")
                import tarfile
                with zipfile.ZipFile(out/"sample.zip") as original, tarfile.open(out/"sample.tgz", "w:gz") as converted:
                    for member in original.infolist():
                        entry = tarfile.TarInfo("package/"+member.filename)
                        entry.size = member.file_size
                        with original.open(member) as file:
                            converted.addfile(entry, file)
                prior_fixture = os.environ.get("CAMUS_TRANSFER_FIXTURE")
                if prior_fixture:
                    import re
                    assert args.paired_skills and prior_fixture != project and re.fullmatch(r"camus-runtime-smoke-[0-9a-f]{10}",prior_fixture)
                    prior_dir = out.parent/prior_fixture
                    original_file = prior_dir/"study-sample.skill"
                    assert original_file.resolve().parent == prior_dir and prior_dir.resolve().parent == out.parent
                    record=json.loads((prior_dir/"report.private.json").read_text(encoding="utf-8"))
                    assert record["ok"] and record["cleanupVerified"]
                    assert original_file.stat().st_size < 16384
                    (out/"transferred.skill").write_bytes(original_file.read_bytes())
                    pack = prior_dir/"camus-skills.zip"
                    assert pack.resolve().parent == prior_dir and pack.stat().st_size < 32768
                    (out/"transferred.zip").write_bytes(pack.read_bytes())
                def verify_pack(filename):
                    with zipfile.ZipFile(out/"sample.zip") as source, zipfile.ZipFile(out/filename) as exported:
                        expected = {"pack-"+name+"/"+key:key for name,folder in (("study-sample","demo"),("alternate","other"))
                                    for key in source.namelist() if key.startswith(folder+"/") or key=="LICENSE"}
                        assert len(exported.infolist()) == len(expected) and set(exported.namelist()) == set(expected)
                        for key, original in expected.items():
                            assert exported.getinfo(key).file_size == source.getinfo(original).file_size
                            assert exported.read(key) == source.read(original)
                def verify_portable(filename):
                    with zipfile.ZipFile(out/"sample.zip") as source, zipfile.ZipFile(out/filename) as exported:
                        expected={p for p in source.namelist() if p.startswith("demo/") or p=="LICENSE"}
                        assert len(exported.infolist()) == len(expected) and set(exported.namelist()) == expected
                        for path in expected:
                            assert exported.getinfo(path).file_size == source.getinfo(path).file_size
                            assert exported.read(path)==source.read(path)
                if prior_fixture:
                    verify_portable("transferred.skill")
                    verify_pack("transferred.zip")
                subprocess.run(['node',str(ROOT/'deploy/tests/check_skill_permissions.cjs'),
                                f'http://{runtime_host}:{PORT}',str(out),sid],cwd=ROOT,timeout=235,check=True,
                                env=dict(os.environ, CAMUS_TEST_SEND_WORKSPACE=history_scope,
                                         CAMUS_TEST_PACKAGE_CLASSROOM="1" if args.paired_skills and not args.upgrade_skills else "0"))
                verify_portable("study-sample.skill")
                verify_pack("camus-skills.zip")
                print("Verified exported package files and notices without unselected siblings",flush=True)
            restored_starter=verify_starter(project,compose,browser_request,csrf,
                                            check_permissions if args.chat_controls else None,
                                            paired=args.paired_skills, upgrade=args.upgrade_skills)
            if args.chat_controls:
                checks.append('Skills, Settings and launch controls revoke permission without reviving an earlier job')
        def check_optional(expected=True):
            if 'optionalProviders' not in pointer:
                return
            profiles=pointer['optionalProviders']['profiles']
            def get(path):
                status,body=browser_request('GET','/native/tutor/api/'+path)
                assert status==200, (path,status)
                return json.loads(body)
            if 'matrix' in profiles:
                matrix=get('partners/channels/schema')['channels']['matrix']
                assert matrix['available'] is expected and not matrix['default_config']['enabled']
                if expected:
                    assert 'access_token' in matrix['secret_fields']
            providers={p['id']:p for p in get('knowledge-bases/rag-providers')['providers']}
            for profile,name in [('light','lightrag'),('graph','graphrag')]:
                if profile not in profiles:
                    continue
                assert providers[name]['configured'] is expected
                rows=get('knowledge-bases/rag-pipelines/'+name+'/preflight')['checks']
                assert any(row['key']=='package' and row['ok'] is expected for row in rows)
            checks.append(('Optional' if expected else 'Standard')+' provider inventory via the normal workspace')
        check_optional()
        status,body=browser_request('POST','/gateway/workspace/open',b'{}',{'X-CSRF-Token':csrf,'Origin':'https://example.test'})
        assert status==403
        checks.append('The added loopback route retains strict origin and CSRF rejection')
        def provider_state():
            status,body=browser_request('GET','/gateway/connections/readiness')
            assert status==200, f'Provider readback HTTP {status}'
            view=json.loads(body)
            assert view['modelRequestsMade'] is False
            assert len(view['engines'])==2
            result={}
            for engine in view['engines']:
                assert engine['status']=='available', (engine['engine'],engine['status'])
                rows=engine['rows']
                assert len(rows)==len({row['id'] for row in rows})
                result[engine['engine']]=sorted(rows,key=lambda row:row['id'])
            counts={name:len(rows) for name,rows in result.items()}
            assert counts=={'tutor':8,'classroom':21}, counts
            return result
        if candidate:
            # Exercise real default assignment and rollback on this fresh stack.
            # An isolated loopback catalogue will be started after the first rejection.
            def write_setting(action, payload, expected=200):
                status,body=browser_request('POST','/gateway/connections/'+action,
                                            json.dumps(payload).encode(),{'X-CSRF-Token':csrf})
                if status!=expected:
                    error=json.loads(body)
                    if error.get('code','').startswith('native_'):
                        print('Fixture', action, status, error['code'], str(error.get('detail',''))[:180],flush=True)
                    raise AssertionError((action,status))
                return json.loads(body)
            # Pre-existing embedding choice is part of the baseline for
            # chat activation, restart and rollback assertions.
            if document_ui and documents:
                # The disposable native container is the only process that
                # can reach this loopback server. Never set up a live model.
                offline = """
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_POST(self):
        value = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        assert self.path == '/v1/embeddings' and value['model'] == 'book-vector'
        rows = []
        for i, text in enumerate(value['input']):
            # Fail if the UI sent any excluded chapter.
            if text != 'stargazing':
                if 'Optical instruments' not in text and 'Modern observatories' not in text:
                    self.send_error(400)
                    return
            rows.append(dict(object='embedding',index=i,embedding=[1.0]+[0.0]*31))
        body=json.dumps(dict(object='list',data=rows,model='book-vector',
                             usage={'total_tokens':1,'prompt_tokens':1})).encode()
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
ThreadingHTTPServer(('127.0.0.1',18949),Handler).serve_forever()
"""
                compose('exec','-T','-d','tutor-core-api','python','-B','-c',offline)
                compose('exec','-T','tutor-core-api','python','-B','-',input=b"""
from deeptutor.services.config import get_model_catalog_service
import socket
service = get_model_catalog_service()
catalog = service.load()
bucket = catalog['services']['embedding']
with socket.create_connection(('127.0.0.1',18949),timeout=2):
    pass
bucket['profiles'].append(dict(id='test-embedding', name='Offline fixture',binding='openai',
    base_url='http://127.0.0.1:18949/v1/embeddings',api_key='synthetic-fixture-key',
    models=[dict(id='book-vector',name='book-vector',model='book-vector',dimension=32)]))
bucket.update(active_profile_id='test-embedding',active_model_id='book-vector')
service.save(catalog)
""")
            if args.interrupt_guided:
                # A registered base participates in native service readiness.
                # Establish it before either settings snapshot, just like embeddings.
                compose('exec','-T','tutor-core-api','python','-B','-',input=b"""
from deeptutor.api.routers.knowledge import get_kb_manager
manager = get_kb_manager()
name = "CamusOptics"
assert name not in manager.list_knowledge_bases()
folder = manager.base_dir / name / "raw" / "Lenses"
folder.mkdir(parents=True, exist_ok=False)
with (folder / "Bench notes.txt").open("x", encoding="utf-8") as file:
    file.write("The prism splits the beam. A glass lens refracts the light.")
manager.register_knowledge_base(name, "A synthetic optical bench")
vault = manager.base_dir.parent / "isolated-camus-notes"
vault.mkdir(exist_ok=False)
with (vault / "Observation.md").open("x", encoding="utf-8") as file:
    file.write("A violet beam leaves the prism.")
manager.register_obsidian_vault("CamusVault", str(vault))
""")
            original_settings=provider_state()
            provider=write_setting('providers', {
                'revision':0,'name':'Temporary study model','kind':'ollama',
                'endpoint':'http://127.0.0.1:18947/v1','models':['study-a'],'capabilities':['chat']
            })
            review=write_setting('preview', {
                'provider':provider['id'],'model':'study-a','targets':['tutor','classroom']
            })['review']
            assert provider_state()==original_settings, 'Preview modified native settings'
            error=write_setting('activate',{'review':review},502)
            assert error['code']=='native_rejected'
            if verify_message:
                assert 'model list' in error['detail'] and 'Connections & models' in error['detail']
                assert '127.0.0.1' not in error['detail']
            assert provider_state()==original_settings, 'Unavailable catalogue changed native defaults'
            # The private model server is inside the throwaway gateway. It cannot
            # reach the host and stops automatically with this container.
            catalogue='''from http.server import BaseHTTPRequestHandler, HTTPServer
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_POST(self):
        import json
        assert self.path == "/v1/chat/completions"
        request = json.loads(self.rfile.read(int(self.headers['content-length'])))
        assert set(request) == {"model","stream","messages"}
        assert request["model"] == "study-a" and request["stream"] is False
        system, user = request["messages"]
        assert system["role"] == "system" and user["role"] == "user"
        data = json.loads(user["content"])
        if "left" in data:
            assert set(data)=={"question","left","right"} and data["question"]=="Which telescope?"
            assert "paired reading lesson" in system["content"]
            assert "Optical instruments telescope" in data["left"]
            assert "Modern observatories telescope" in data["right"]
            assert "uncertain" in system["content"]
            return self.reply({"relation":"uncertain","left":{"excerpt":"Optical instruments telescope","gap":"instruments"},
                               "right":{"excerpt":"Modern observatories telescope","gap":"observatories"}})
        if "coverage" in data:
            assert set(data)=={"passages","question","coverage"} and data["question"]=="Lenswork"
            assert "every passage" in system["content"].lower()
            assert all(row["searchable"]==row["total"]==3 for row in data["coverage"])
            assert [p["source"] for p in data["passages"]]==[1,1,1,2,2]
            sections=[]
            for i, passage in enumerate(data["passages"]):
                assert set(passage)=={"index","source","unit","section","text"}
                assert passage["index"]==i and "Lenswork" in passage["text"]
                part={"index":i,"gap":"Lenswork"}
                if i:
                    part.update(link=0,relation="uncertain")
                sections.append(part)
            return self.reply({"sections":sections})
        if "passages" in data:
            assert set(data)=={"passages","question"}
            if data["question"] in ("Explain retrieval practice and memory in students",
                                    "Explica la recuperación activa y la memoria en estudiantes"):
                rows = data["passages"]
                assert [p["source"] for p in rows]==[1,1,2]
                assert [p["unit"] for p in rows]==[1,1,3]
                assert all(set(p)=={"index","text","source","unit"} for p in rows)
                assert "retrieval practice" in rows[0]["text"] and "Beginners were excluded" in rows[1]["text"]
                assert "Active recall" in rows[2]["text"] and "0 with 1" in system["content"]
                assert "0 and 2" in system["content"]
                return self.reply({"matches":[{"index":0,"excerpt":"Students retained more facts"}]})
            summary=data["question"]=="Summarize the telescope across sources"
            assert summary or data["question"]=="Which telescope?"
            chosen=data["passages"]
            assert len(chosen)==2
            matches=[]
            for i,term in enumerate(("Optical instruments telescope","Modern observatories telescope")):
                if summary:
                    assert set(chosen[i])=={"index","text","source","unit"}
                    assert chosen[i]["source"]==i+1 and chosen[i]["unit"]==[1,3][i]
                    assert "section summary" in system["content"]
                else:
                    assert set(chosen[i])=={"index","text"}
                assert chosen[i]["index"]==i
                assert term in chosen[i]["text"]
                matches.append(dict(index=i,excerpt=term))
            assert "contrasts" in system["content"]
            return self.reply({"matches":matches,"relations":[{"left":0,"right":1,"relation":"uncertain"}]})
        assert set(data) == {"question","passage"}
        passage = data["passage"]
        if data["question"] == "Which beam?":
            assert passage == "A violet beam leaves the prism."
            excerpt, gap = "A violet beam", "violet"
        elif data["question"] == "Which instrument?":
            excerpt, gap = "The crimson telescope.", "crimson"
            assert "Page 22" not in passage
        else:
            assert data["question"] == "What happens to the light?"
            excerpt, gap = "Refraction through a lens", "Refraction"
        assert excerpt in passage
        answer = {"excerpt":excerpt}
        if "recall exercise" in system["content"]:
            answer["gap"] = gap
        if "lesson sections" in system["content"]:
            answer = {"sections":[{"excerpt":excerpt,"gap":gap}]}
        if "optional extra" in system["content"]:
            answer["extra"] = "Separate background"
        self.reply(answer)
    def reply(self, answer):
        import json
        message = {"role":"assistant","content":json.dumps(answer)}
        body = json.dumps({"choices":[{"message":message,"finish_reason":"stop"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path != "/v1/models":
            self.send_error(404)
            return
        body=b'{"object":"list","data":[{"id":"study-a","object":"model","owned_by":"fixture"}]}'
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)
HTTPServer(("127.0.0.1",18947), Handler).serve_forever()
'''
            compose('exec','-T','-d','gateway','python','-B','-c',catalogue)
            ready="import http.client as h; c=h.HTTPConnection('127.0.0.1',18947,timeout=2); c.request('GET','/v1/models'); assert c.getresponse().status==200"
            for attempt in range(10):
                if not compose('exec','-T','gateway','python','-B','-c',ready,check=False).returncode:
                    break
                time.sleep(.25)
            else:
                raise RuntimeError('Temporary catalogue unavailable')
            write_setting('activate',{'review':review})
            initial=provider_state()
            for name,rows in initial.items():
                assert any(row['source']=='learning_default' for row in rows), name
            checks.append('Shared model preview stayed read-only, activation reached both native engines')
        container_ids=compose('ps','-q').stdout.decode().split()
        details=json.loads(command(['docker','inspect',*container_ids]).stdout)
        assert len(details)==10 and {v['Image'] for v in details}==set(pointer['images'].values())
        assert not any(m['Type']=='bind' for v in details for m in v['Mounts'])
        checks.append('All ten pinned services run with zero host bind mounts')
        module_probe="from deeptutor.modules.catalog import module_statuses; import json; r=module_statuses(); assert len(r)==25 and all(x['ready'] for x in r); print(json.dumps({'moduleCount':len(r),'catalogueReady':True}))"
        result=compose('exec','-T','tutor-core-api','python','-c',module_probe)
        assert json.loads(result.stdout)['moduleCount']==25
        checks.append('All 25 original native packages remain catalogue-ready in the fresh runtime')
        if document_ui:
            # Only seed the isolated Compose project. Never open generation
            # or send an authoring request to create test Books.
            seed = (ROOT/'deploy/tests/seed_saved_book_ui.py').read_text(encoding="utf-8")
            for number, name in (("4", "Optical instruments"), ("5", "Modern observatories")):
                script = (seed.replace("bk_"+"1"*32, "bk_"+number*32)
                         .replace("A saved study book with a long title for responsive navigation", name)
                         .replace("Compare an explanation", name+" telescope. Compare an explanation"))
                compose("exec","-T","-e","CAMUS_SAVED_BOOK_FIXTURE=isolated-native-ui","-e","CAMUS_SECTION_SAMPLE=1",
                        "tutor-core-api","python","-B","-",input=script.encode())
            from check_document_jobs import book
            # Distinct bytes from the API fixture, which deliberately starts
            # without a checkpoint in General. Native deduplication is by hash.
            (out/'synthetic.pdf').write_bytes(book(outline=bool(args.private_sites)).replace(b'celestial', b'planetary'))
            subprocess.run(['node',str(ROOT/'deploy/tests/check_document_ui.cjs'),
                            f'http://{runtime_host}:{PORT}',str(out),*(['--vectors'] if candidate and documents else []),
                            *(['--outline'] if args.private_sites else [])],
                           cwd=ROOT,timeout=180,check=True)
            if args.private_sites:
                checks.append('Heading lookup, section navigation and verified return in a clipped PDF range')
            checks.append('Library PDF and Markdown, two Book ranges, verified citations and comparisons at two widths')
        if source_capture:
            from check_source_capture import prepare
            verify_sources=prepare(browser_request,csrf,documents=documents,standard_documents=document_ui and not documents)
        if lesson_snapshots:
            from check_lesson_reuse import check_lesson
            verify_lesson=check_lesson(browser_request,csrf,lesson_snapshots)
        if args.collections:
            if args.direct_lesson:
                sys.path.insert(0,str(ROOT/'deploy/tests'))
                from check_direct_lesson import main as generate
                classroom = compose('ps','-q','classroom').stdout.decode().strip()
                info = json.loads(command(['docker','inspect',classroom]).stdout)[0]
                assert info['Config']['Labels']['com.docker.compose.project']==project
                assert info['Config']['Labels']['com.docker.compose.service']=='classroom'
                # The native runner also scans this PostgreSQL queue. Give the
                # fixture worker exclusive admission only while seeding its
                # synthetic stage, then exercise the live runner as usual.
                shell_id = compose('ps','-q','shell').stdout.decode().strip()
                relay = json.loads(command(['docker','inspect',shell_id]).stdout)[0]
                assert relay['Config']['Labels']['com.docker.compose.project']==project
                assert relay['Config']['Labels']['com.docker.compose.service']=='shell'
                assert info['Id'] in container_ids and relay['Id'] in container_ids
                assert not info['State']['Paused']
                command(['docker','pause',info['Id']])
                try:
                    key = generate(args.direct_lesson, connected=(relay['Id'], values['GATEWAY_LOCAL_SUBJECT'],
                                                                 values['PERSISTENCE_POSTGRES_PASSWORD']))
                finally:
                    command(['docker','unpause',info['Id']])
                health()
                (out/'stage.json').write_text(json.dumps(key), encoding='utf-8')
            seed = (ROOT / 'deploy/tests/seed_library_recording.py').read_bytes()
            result = compose('exec','-T','-e','CAMUS_RECORDING_FIXTURE=isolated-library',
                             'tutor-core-api','python','-B','-',input=seed)
            recording = json.loads(result.stdout.splitlines()[-1])
            (out/'recording.json').write_text(json.dumps(recording), encoding='utf-8')

            def collections(phase):
                subprocess.run(['node',str(ROOT/'deploy/tests/check_collection_runtime.cjs'),
                                f'http://{runtime_host}:{PORT}',str(out),phase,
                                'registered' if args.interrupt_guided else ''],
                               cwd=ROOT,timeout=100,check=True)
            collections('before')
            if args.direct_lesson and documents:
                from check_evidence import check_evidence
                verify_evidence=check_evidence(browser_request,csrf,recording['chat'],key)
        # Use the packaged native store on disposable volumes. A process-local
        # cache cannot satisfy this check after all containers are replaced.
        check_pins = args.method_recovery and args.chat_controls and os.environ.get("CAMUS_CHECK_SKILL_PICKERS") == "1"
        def skill_restart(phase):
            compose('exec','-T','tutor-core-api','python','-B','-',phase,input=b"""
import asyncio, sys
from deeptutor.multi_user.paths import SYSTEM_ROOT
from deeptutor.services import camus_skill_guard as guard
from deeptutor.services.session.sqlite_store import SQLiteSessionStore

async def verify():
    receipt = guard._digest("fixture", "redelivery")[7:]
    stamp = guard._digest("actor", "original")[7:].encode()
    file = SYSTEM_ROOT / "camus-skill-deliveries" / receipt
    database = SYSTEM_ROOT / "camus-fixture.sqlite3"
    session = SYSTEM_ROOT / "camus-fixture-session"
    first = sys.argv[1] == "before"
    assert file.exists() == database.exists() == session.exists() == (not first)
    guard._receipt(receipt, stamp)
    store = SQLiteSessionStore(database)
    skill = "my-study-check"
    snapshot = ("fixture", {skill:"original"})
    if first:
        sid = (await store.create_session(title="Synthetic study"))["id"]
        session.write_text(sid)
        previous = (await store.get_session(sid)).get("preferences") or {}
        update = {"skills":[skill], "unchanged":"retained"}
        versions = guard.reconcile_chat(snapshot, [skill], None, previous)
        await guard.retain_chat(store, sid, previous, update, versions)
        await store.update_session_preferences(sid, update)
    sid = session.read_text()
    prefs = (await store.get_session(sid))["preferences"]
    assert prefs["unchanged"] == "retained" and prefs["skills"] == [skill]
    assert guard.reconcile_chat(snapshot, [skill], None, prefs) == prefs["camus_skill_versions"]
    for attempt in (lambda: guard._receipt(receipt, guard._digest("actor","edited")[7:].encode()),
                    lambda: guard.reconcile_chat(("fixture",{skill:"edited"}), [skill], None, prefs)):
        try:
            attempt()
        except RuntimeError as err:
            assert "A selected skill changed" in str(err)
        else:
            raise AssertionError("A changed decision was accepted")
    assert file.read_bytes() == stamp and (await store.get_session(sid))["preferences"] == prefs
asyncio.run(verify())
""")
        if check_pins:
            skill_restart("before")
        marker=secrets.token_hex(32)
        compose('exec','-T','tutor-core-api','python','-c',"from pathlib import Path; import sys; Path('/app/data/.camus-packaging-marker').write_text(sys.stdin.read())",input=marker.encode())
        volumes={m['Name'] for v in details for m in v['Mounts'] if m['Type']=='volume'}
        compose('restart',timeout=120);health()
        recovered=json.loads(command(['docker','inspect',*container_ids]).stdout)
        assert {m['Name'] for v in recovered for m in v['Mounts'] if m['Type']=='volume'}==volumes
        result=compose('exec','-T','tutor-core-api','python','-c',"from pathlib import Path; print(Path('/app/data/.camus-packaging-marker').read_text())")
        assert result.stdout.decode().strip()==marker
        checks.append('Restart retains all persistent volume mappings and synthetic data bytes')

        def restore_volumes():
            if args.upgrade_skills:
                from provision_local_owner import classroom_reader_file
                before_upgrade = env_file.read_bytes()
                assert classroom_reader_file(env_file) is None
                extra = classroom_reader_file(env_file, upgrade=True)
                assert extra == out/'synthetic.skills.env'
                stack.callback(extra.unlink, missing_ok=True)
                overlay = extra.read_bytes()
                assert extra == classroom_reader_file(env_file, upgrade=True) == classroom_reader_file(env_file)
                assert extra.read_bytes() == overlay and env_file.read_bytes() == before_upgrade
                values[reader_key] = overlay.split(b"'")[1].decode("ascii")
                compose_args[4:4] = ['--env-file', str(extra)]
                for name, value in readers.items():
                    config['services'][name]['environment'][reader_key] = value
            restored=cold_copy(stack,out,config,pending,compose,compose_file)
            health()
            new_ids=compose('ps','-q').stdout.decode().split()
            assert len(new_ids)==10 and set(new_ids).isdisjoint(container_ids)
            recovered=json.loads(command(['docker','inspect',*new_ids]).stdout)
            mounts={m['Name'] for v in recovered for m in v['Mounts'] if m['Type']=='volume'}
            assert mounts.isdisjoint(pending.values()) and set(restored.values())<=mounts
            assert not any(m['Type']=='bind' for v in recovered for m in v['Mounts'])
            return new_ids

        if args.method_recovery:
            from check_method_recovery import prepare_review
            from functools import partial
            check_review=prepare_review(project,browser_request,compose,partial(browser_request,jar=SimpleCookie()))
            delivery_fixture=out/'delivery-fixture.private.json'
            def confirm_delivery():
                data=json.loads(delivery_fixture.read_text(encoding="utf-8"))
                assert len(set(data["attempts"]))==2
                for attempt in data["attempts"]:
                    status,body=browser_request('GET','/api/agent/sessions',extra={'X-Camus-Delivery':attempt})
                    assert status==200 and json.loads(body)=={"state":"accepted","id":data["id"]}, "Missing durable delivery"
                return data["id"]
            if delivery_fixture.exists():
                assert args.paired_skills and project.startswith("camus-runtime-smoke-")
                session_id=confirm_delivery()
                # Withhold only the two disposable final receipts, after native
                # commit and before the independent ten-service restore. Keep
                # the originals in the fixture under separate opaque names.
                compose('exec','-T','classroom','node','-e',"""
const fs=require("node:fs"),root="data/.camus-skill-jobs";
const hash=(...values)=>require("node:crypto").createHash("sha256").update(JSON.stringify(values)).digest("hex");
const selected=[];
for(const key of fs.readdirSync(root)){
  const dir=root+"/"+key+"/",file=dir+hash(key,"accepted");
  if(!fs.existsSync(file))continue;
  const request=fs.readFileSync(dir+hash(key,"claim"),"utf8");
  if(fs.readFileSync(file,"utf8")!==hash(key,request,process.argv[1]))continue;
  if(!fs.existsSync(dir+hash(key,request,"message")))throw Error("Missing native message witness");
  selected.push([file,dir+hash(key,"withheld")]);
}
if(selected.length!==2)throw Error("Expected a disposable launch and follow-up");
for(const [file,backup] of selected){
  if(fs.existsSync(backup))throw Error("Fixture already used");
  fs.renameSync(file,backup);
}
""",session_id)
                confirm_delivery()
                print("Verified both committed Classroom messages with the two final receipts withheld",flush=True)
            guard_local_desktop_storage()
            restore_volumes()
            if delivery_fixture.exists():
                confirm_delivery()
                print("Recovered native Classroom launch and follow-up after cold restore without replay",flush=True)
                checks.append("Two missing final receipts resolved from committed native Classroom message IDs")
            if check_pins:
                check_classroom_receipts()
                if args.paired_skills:
                    checks.append("Classroom decisions persisted before dispatch and survived independent withdrawal and restore")
                skill_restart("restored")
                checks.append("Saved Chat choices and channel receipts reject changed skills after cold restore")
            check_review()
            if args.chat_controls:
                status,body=browser_request('GET','/gateway/skill-library?dt_workspace=')
                assert status==200, status
                if args.paired_skills and os.environ.get("CAMUS_CHECK_SKILL_PICKERS")=="1":
                    copies=[r for r in json.loads(body)['skills'] if r['name'] in ('Compare two ideas','my-compare-method')]
                    assert len(copies)==2 and {r['origin'] for r in copies}=={'classroom','tutor'}
                    assert all(r['review']=='personal-instructions' for r in copies)
                    checks.append("Independent native copies and titles preserved across restore")
                personal=[r for r in json.loads(body)['skills'] if r['name']=='my-study-check']
                assert len(personal)==1 and personal[0]['review']=='personal-instructions'
                saved=personal[0]
                assert saved['versionRef']==(out/'skill-version.txt').read_text(encoding='ascii')
                assert saved['availability']==({'tutor':'available','classroom':'available'}
                    if args.paired_skills else {'tutor':'available'})
                if args.paired_skills:
                    status,body=browser_request('GET','/api/agent/skills')
                    assert status==200 and any(r['id']==saved['targets']['classroom']['id']
                        and r['name']=='my-study-check' for r in json.loads(body))
                checks.append('Personal skill identity, version and native availability survived cold restore')
                # Exercise a separate native editor only against this synthetic restored account.
                status,body=browser_request('GET','/gateway/auth/csrf')
                assert status==200
                headers={'X-CSRF-Token':json.loads(body)['csrfToken']}
                if packages:
                    status,body=browser_request('GET','/gateway/skill-library/draft-context')
                    assert status==200 and json.loads(body)['draftContext']==tab_owner
                    restored_starter(headers)
                    if args.upgrade_skills:
                        checks.append("Legacy owner configuration preserved, separate Classroom reader enabled on cold restore")
                    checks.append('Kept skill authorization across worker restart, pause, re-enable and removal')
                    def package():
                        status,body=browser_request('GET','/gateway/skill-library?dt_workspace=')
                        assert status==200 and 'installed' not in json.loads(body)['engines']
                        return [r for r in json.loads(body)['skills'] if r['id']=='installed:study-package']
                    row,=package()
                    previous,=row['package']['versions']
                    assert previous['kind']=='rollback' and not row['package']['enabled']
                    assert previous['versionRef']==(out/'first-version.txt').read_text(encoding='ascii')
                    def change(row, action, target=None, expected=200):
                        data={key:row['package'][key] for key in ('skillId','installationId','revision','scopeRevision')}
                        assert data['skillId']=='study-package'
                        if action == 'switch':
                            data['switchReview'] = next(v['switchReview'] for v in row['package']['versions']
                                                        if v['versionRef'] == target)
                        status,_=browser_request('POST','/gateway/skill-library/packages/manage',
                            json.dumps(dict(data,action=action,target=target)),headers)
                        assert status==expected, status
                    # Only the version references cross the service restart.
                    # Compare the restored files again before any switch.
                    comparison = {key:row['package'][key] for key in ('skillId','installationId','revision')}
                    comparison.update(versionRef=row['versionRef'], target=previous['versionRef'])
                    def compare_after_restart():
                        return browser_request('POST','/gateway/skill-library/packages/compare',
                            json.dumps(comparison),headers)
                    status,body=compare_after_restart()
                    assert status == 200 and 'A revised exercise' in json.loads(body)['current']
                    assert json.loads(body)['current'] != json.loads(body)['proposed']
                    assert package() == [row]
                    change(row,'switch',previous['versionRef'])
                    status,body=compare_after_restart()
                    assert status == 409 and 'A revised exercise' not in str(body)
                    change(row,'remove',expected=409)
                    old,=package()
                    assert old['versionRef']==previous['versionRef'] and not old['package']['enabled']
                    change(old,'enable')
                    installed,=package()
                    assert installed['package']['enabled']
                    change(installed,'remove')
                    assert not package()
                    checks.append('Reviewed package update, cold restore, rollback, stale removal, enable and removal')
                if check_pins:
                    from urllib.parse import quote
                    registrations = '/native/tutor/api/settings/workspace/registrations'
                    status, raw = browser_request('POST', registrations, json.dumps({'name':'Skills seminar'}))
                    assert status == 200, ('skills workspace', status)
                    wid = json.loads(raw)['workspace']['workspace_id']
                    segment = quote(wid, safe='')
                    handle = 'seminar-guide'
                    def pick(scope, layer, expected=200):
                        request = dict(engine='tutor', workspace=scope, id=handle, layer=layer, confirm=None)
                        code, raw = browser_request('POST','/gateway/skill-library/select',json.dumps(request),headers)
                        assert code == expected, ('review native skill', layer, code)
                        if code == 200:
                            data = json.loads(raw)
                            assert set(data) == {'id','versionRef','review'} and data['id'] == handle
                            assert data['review'] == 'native' and data['versionRef'].startswith('sha256:')
                            return data['versionRef']
                    def ceiling(skills):
                        # A concurrent native read may briefly hold the data lease.
                        # Retry only an explicit refusal before any write occurred.
                        for attempt in range(6):
                            code, raw = browser_request('PATCH', registrations+'/'+segment,
                                                        json.dumps({'resources':{'skills':skills}}))
                            if code != 400 or b'Workspace data is busy.' not in raw or attempt == 5:
                                break
                            time.sleep(.2)
                        assert code == 200, ('workspace selection', code, raw[:120])
                    for suffix in ('', segment):
                        query = '?dt_workspace='+suffix+'&skill_workspace='+suffix
                        status,_ = browser_request('POST','/native/tutor/api/skills/create'+query,
                            json.dumps(dict(name=handle, description='Seminar', content='Ask for one fact.', tags=[])))
                        assert status == 200, ('create native skill', status)
                        if not suffix:
                            original = pick('', 'account')
                            inherited = pick(wid, 'account')
                            assert original != inherited
                    pick(wid, 'account', 409)
                    scoped = pick(wid, 'workspace')
                    assert scoped not in (original, inherited)
                    status,_ = browser_request('PUT','/native/tutor/api/skills/'+handle+query,
                                               json.dumps({'description':'Changed here'}))
                    assert status == 200
                    edited = pick(wid, 'workspace')
                    assert edited != scoped and pick('', 'account') == original
                    ceiling([])
                    pick(wid, 'workspace', 409)
                    ceiling([handle])
                    assert pick(wid, 'workspace') == edited and pick('', 'account') == original
                    checks.append('Native inherited and workspace choices rechecked after shadow, edit and withdrawal')
                def select_personal(confirm=None):
                    data=dict(engine='tutor',workspace='',id='my-study-check',layer='account',confirm=confirm)
                    status,body=browser_request('POST','/gateway/skill-library/select',json.dumps(data),headers)
                    assert status==200, status
                    return json.loads(body)
                assert select_personal()['versionRef']==saved['versionRef']
                for label in ('First native edit','Latest native edit'):
                    status,_=browser_request('PUT','/native/tutor/api/skills/my-study-check?dt_workspace=',
                                             json.dumps({'description':label}))
                    assert status==200, status
                    if label=='First native edit':
                        first=select_personal()
                        assert first['review']=='changed' and first['versionRef']!=saved['versionRef']
                later=select_personal(first['confirm'])
                assert later['confirm']!=first['confirm'] and later['versionRef']!=first['versionRef']
                chosen=select_personal(later['confirm'])
                assert 'confirm' not in chosen and chosen['versionRef']==later['versionRef']
                status,body=browser_request('GET','/gateway/skill-library?dt_workspace=')
                assert status==200
                changed={r['origin']:r for r in json.loads(body)['skills'] if r['name']=='my-study-check'}
                assert changed['tutor']['review']=='changed' and changed['tutor']['description']=='Latest native edit'
                if args.paired_skills:
                    assert changed['classroom']['versionRef']==saved['versionRef']
                checks.append('Native edits require fresh selection and retain independent destination versions')
                prior = os.environ.get("CAMUS_TRANSFER_FIXTURE")
                if prior:
                    import re
                    assert args.paired_skills and prior != project and re.fullmatch(r"camus-runtime-smoke-[0-9a-f]{10}",prior)
                    transfer_folder = out.parent/prior
                    sample = transfer_folder/"transfer-fixture.md"
                    assert sample.resolve().parent == transfer_folder and transfer_folder.resolve().parent == out.parent
                    previous_report = json.loads((transfer_folder/"report.private.json").read_text(encoding="utf-8"))
                    assert previous_report["ok"] and previous_report["cleanupVerified"]
                    expected = ('---\nname: my-study-check\ndescription: "Compare observations and examples."\n---\n\n'
                                'First ask which example to study.\nThen request a contrast.\n')
                    assert sample.stat().st_size == len(expected)
                    exported = sample.read_bytes().decode("utf-8")
                    assert exported == expected
                    def transfer(action, payload, expected_status=200):
                        code, raw = browser_request('POST','/gateway/skill-library/'+action,json.dumps(payload),headers)
                        assert code == expected_status, (action,code)
                        return json.loads(raw)
                    key = {"handle":"my-study-check"}
                    before = transfer("compare-transfer", key)
                    assert before["tutor"]["description"] == "Latest native edit"
                    assert before["classroom"]["versionRef"] == saved["versionRef"]
                    draft = dict(key,description="Compare observations and examples.",destinations=["tutor","classroom"],
                                 instructions=exported.split("---\n\n")[1].strip().replace("Then request a contrast.",
                                     "Ask for two alternative explanations."))
                    transfer("review",draft,409)
                    draft["handle"] = "my-study-check-v2"
                    decision = transfer("review",draft)
                    assert set(decision["destinations"].values()) == {"new"}
                    transfer("install",dict(draft,review=decision["review"]))
                    assert transfer("compare-transfer",key) == before
                    copies = transfer("compare-transfer",{"handle":draft["handle"]})
                    assert all(copy["versionRef"] == decision["versionRef"] and
                               copy["instructions"] == draft["instructions"] for copy in copies.values())
                    assert set(copies) == {"tutor","classroom"}
                    checks.append("Synthetic export from another installation forked in both engines without changing either original")
                    print(checks[-1],flush=True)
            if os.environ.get("CAMUS_CHECK_TEACHING")=="1":
                subprocess.run(['node',str(ROOT/'deploy/tests/check_memory_editor.cjs'),
                                f'http://{runtime_host}:{PORT}',str(out)],cwd=ROOT,timeout=125,check=True)
                checks.append('Memory editor conflict, comparison, retry and cancel across separate browsers')
            checks.append('Independent Memory revisions, stale device edits, Mastery and opt-out across restore')
            checks.append('Native method feedback, conflicting evidence, exclusion across cold restore and correction')
        if args.collections:
            if args.direct_lesson and documents:
                compose('exec','-T','-d','gateway','python','-B','-c',catalogue)
            collections('after')
            if args.interrupt_guided:
                checks.append('Registered Knowledge original, indexed passage and exact download across restart')
                checks.append('Connected vault, reviewed Chat evidence and Classroom recall with access ended across restart')
            if args.direct_lesson and documents:
                verify_evidence()
                checks.append('Chat and Classroom destination, grant, edition, range and quotation checks')
            if args.direct_lesson:
                checks.append('Direct generation to native PostgreSQL, API and Library citations survive restart')
            checks.append('Reading and lesson folders, scoped recording seek and unchanged originals across restart')
        if lesson_snapshots:
            verify_lesson()
            checks.append('Generated scenes, revision change, same title isolation and exact resume after restart')
        if source_capture:
            verify_sources()
            if documents:
                checks.append('Resumable native PDF indexing, scoped retrieval and verified citations in both engines')
            checks.append('Independent file and Classroom sources survive restart and reject removed material')
        if candidate:
            after_restart=provider_state()
            assert after_restart==initial, ('Service choices drifted during restart', [
                (name,row['id'],[k for k in row if row[k]!=current.get(k)])
                for name,rows in initial.items() for row,current in zip(rows,after_restart[name])
                if row!=current])
            status,body=browser_request('GET','/gateway/connections')
            assert status==200 and json.loads(body)['learning']['model']=='study-a'
            checks.append('Same session, model, 8 Chat services and 21 Classroom roles after restart, zero external calls')
            if args.direct_lesson and documents:
                subprocess.run(['node',str(ROOT/'deploy/tests/check_passage_turn.cjs'),
                                f'http://{runtime_host}:{PORT}',str(out)],cwd=ROOT,timeout=140,check=True)
                memory_check = b"""
import sys, sqlite3
from contextlib import closing
from deeptutor.services.memory.snapshot import adapters
sid = sys.argv[1]
def transcript():
    for qualifier, path in adapters._iter_chat_dbs():
        if not path.exists():
            continue
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)) as db:
            rows = db.execute('SELECT content FROM messages WHERE session_id=? ORDER BY id',(sid,)).fetchall()
            if rows:
                return qualifier+sid, str(rows)
    raise AssertionError("Missing chat")
key, before = transcript()
assert 'What happens to the light?' in before and 'Refraction through a lens' in before
for entries in (adapters.read_chat_entities(), adapters.probe_chat_entities(),
                adapters.read_entities('chat'), adapters.read_stamps('chat')):
    assert all(row.id != key for row in entries)
assert (key, before) == transcript()
"""
                compose('exec','-T','tutor-core-api','python','-B','-',recording['chat'],input=memory_check)
                checks.append('Native chat, repeated turn, transcript preservation, Memory exclusion and lesson reopen')
            if args.guided_restore:
                def guided(phase):
                    subprocess.run(['node',str(ROOT/'deploy/tests/check_guided_restore.cjs'),
                                    f'http://{runtime_host}:{PORT}',str(out),phase,str(args.direct_lesson.resolve())],
                                   cwd=ROOT,timeout=210,check=True)
                guided('prepare')
                if args.interrupt_guided:
                    from check_course_interruption import interrupt
                    interrupt(project, compose, command, guided, health, catalogue)
                    checks.append('Service loss during scene two pauses until review and resumes the same draft')
                new_ids=restore_volumes()
                assert provider_state()==initial
                compose('exec','-T','-d','gateway','python','-B','-c',catalogue)
                guided('recover')
                compose('up','-d','--no-build','--pull','never','--no-deps','--force-recreate',
                        'gateway','classroom','tutor-core-api',timeout=150)
                health()
                replaced=set(compose('ps','-q').stdout.decode().split())
                assert len(replaced)==10 and len(replaced-set(new_ids))==3
                compose('exec','-T','-d','gateway','python','-B','-c',catalogue)
                guided('revoked')
                if args.interrupt_guided:
                    guided('collect')
                    compose('restart','gateway',timeout=90)
                    health()
                    compose('exec','-T','-d','gateway','python','-B','-c',catalogue)
                    guided('reopen')
                    checks.append('Section lesson from two entire Books, five original citations and quiz after restart')
                    checks.append('Print lesson and discussion sources as PDF after restart and omit edited passages')
                    checks.append('Restored citations in scripts, both decks, resource packs, Classroom ZIP, offline HTML and notebook Markdown')
                    checks.append('Paired guided course, two speakers, restored discussion and explicit revocation')
                    checks.append('Restored discussion references, exact export and saved native notebook without renewing AI')
                    checks.append('Paired Classroom lesson with two verified sources, slides and quiz reopened after restart')
                    checks.append('Two selected book ranges stayed with one native conversation across gateway restart')
                    checks.append('Spanish Chat and French Classroom questions preserve independent English originals and exceptions')
                    checks.append('Saved Chat citations reopen exact excerpts without affecting a draft or renewing AI access')
                    checks.append('Paired Classroom evidence, edited slide warning and original Book links survive restart')
                compose('exec','-T','tutor-core-api','python','-B','-',recording['chat'],input=memory_check)
                checks.append('Native chat, agent admission and course reference refused unrestricted passage access')
                checks.append('Independent Memory worker still excludes scoped content after restore and disconnect')
                checks.append('New workers and browser retain permission removal, saved scenes and cited messages')
                checks.append('New containers and eight independently restored RAM volumes, same native assignments')
                checks.append('Guided planner, classroom discussion and remembered Chat survive cold recovery')
                checks.append('Independent permission removal preserves the generated scenes and Chat transcript')
            if 'optionalProviders' in pointer:
                # Save once, first change just the API, then optionally change
                # all four versions together. Keep the same session through Undo.
                api=config['services']['tutor-core-api']
                selected={key:api[key] for key in ('command','image')}
                rows=recovered
                def identities(records):
                    return {v['Config']['Labels']['com.docker.compose.service']:v['Id'] for v in records}
                transitions=[(False,False),(False,True)]
                if upgrade:
                    transitions.extend([(True,False),(True,True)])
                for grouped,optional in transitions:
                    guard_local_desktop_storage()
                    group={'tutor-core-api'}
                    if grouped:
                        group.update(previous)
                        for name in previous:
                            config['services'][name]['image']=pointer['images'][name] if optional else previous[name]
                    settings=selected if optional else pointer['standardApi']
                    assert set(settings)=={'image','command'} and settings['image'].startswith('sha256:')
                    api.update(settings)
                    before_change=identities(rows)
                    compose_file.write_text(json.dumps(config),encoding='utf-8')
                    compose('up','-d','--no-deps','--no-build','--pull','never',*sorted(group),timeout=150)
                    health()
                    now=compose('ps','-q').stdout.decode().split()
                    rows=json.loads(command(['docker','inspect',*now]).stdout)
                    after_change=identities(rows)
                    assert len(rows)==10 and before_change.keys()==after_change.keys()
                    assert {k for k in before_change if before_change[k]!=after_change[k]}==group
                    actual={v['Config']['Labels']['com.docker.compose.service']:v['Image'] for v in rows}
                    assert actual=={k:v['image'] for k,v in config['services'].items()}
                    assert {m['Name'] for v in rows for m in v['Mounts'] if m['Type']=='volume'}==volumes
                    result=compose('exec','-T','tutor-core-api','python','-c',
                        "from pathlib import Path; print(Path('/app/data/.camus-packaging-marker').read_text())")
                    assert result.stdout.decode().strip()==marker
                    assert provider_state()==initial, 'Saved service assignments changed across versions'
                    for path in ('/', '/api/health', '/native/tutor/api/auth/status', '/gateway/connections'):
                        status,body=browser_request('GET',path)
                        assert status==200, (path,status)
                        if path=='/':
                            assert b'Camus Station' in body
                        elif path.endswith('status'):
                            assert json.loads(body)['authenticated'] is True
                        elif path.endswith('connections'):
                            assert json.loads(body)['learning']['model']=='study-a'
                    check_optional(optional)
                    checks.append(('Upgraded ' if optional else 'Rolled back ')+', '.join(sorted(group))+
                                  ' with the same session, saved provider, data and remaining containers')
            write_setting('restore',{'review':review})
            assert provider_state()==original_settings, 'Native settings failed to restore'
            checks.append('Explicit undo after restart returned both engines to their original service choices')
        check_optional()
        assert inventory()==owner
        checks.append('Existing owner containers, images and mounts are unchanged')
        report={'runtimeProfilePlatform':pointer['platform'],'testHostPlatform':sys.platform,'runtimeHostname':runtime_host,'ok':True,'checks':checks,'scope':'private-local-personal-only','freshComposeBootstrapVerified':True,'freshDesktopSetupVerified':False,'publicRedistributionCleared':False,'realModelOrLoginCalls':False,'ownerDesktopInput':False}
    finally:
        try:
            if started:
                compose('down','--volumes','--remove-orphans',timeout=120)
                assert not command(['docker','ps','-aq','--filter',f'label=com.docker.compose.project={project}']).stdout.strip()
                assert not command(['docker','volume','ls','-q','--filter',f'label=com.docker.compose.project={project}']).stdout.strip()
                assert inventory()==owner
        finally:
            try:
                stack.close()
            finally:
                env_file.unlink(missing_ok=True)
        print('Private fixture cleanup complete; original owner profile retained',flush=True)
    # Successful teardown and an unchanged owner profile are part of the proof.
    report.update(recipe=folder.name, composeSha256=pointer['composeSha256'],
                  images=pointer['images'], upgradeVerified=upgrade, cleanupVerified=True,
                  recipeSha256=hashlib.sha256((folder/'manifest.private.json').read_bytes()).hexdigest())
    if cold_restore:
        report.update(guidedColdRestore=args.guided_restore, privateSiteHashes=site_hashes)
    if args.method_recovery:
        report.update(methodColdRestore=True)
    if args.packaged_classroom:
        report.update(packagedSkills=True, pairedSkillsFixture=args.paired_skills, privateSiteHashes=site_hashes)
    (out/'report.private.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    if not candidate:
        (ROOT/'.phase0-artifacts/desktop-fresh-runtime-check.private.json').write_text(json.dumps({'folder':str(out),**report},indent=2),encoding='utf-8')
        (ROOT/f".phase0-artifacts/desktop-fresh-runtime-{pointer['platform']}-check.private.json").write_text(json.dumps({'folder':str(out),**report},indent=2),encoding='utf-8')
    print(json.dumps({'freshRuntimeChecks':len(checks),'services':10,'catalogueReadyPackages':25,'passed':True,'evidence':str(out.relative_to(ROOT))}),flush=True)



if __name__=='__main__':main()
