"""Actual isolated original renderer and hostile-scene boundary acceptance.

Uses only synthetic data and a new disposable Docker network/container. It does
not change the owner stack. No external provider/model request is made.
"""
import asyncio
import base64
import json
from pathlib import Path
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[2] if len(Path(__file__).resolve().parents)>2 else Path("/")
sys.path.insert(0, str(ROOT/"services/native-engine"))
from manim_transport import ContainedRenderError, RenderTransport


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, encoding="utf-8").strip()


async def checks(endpoint, name):
    import httpx
    transport = RenderTransport(endpoint)
    code = ('from manim import *\nclass OriginalEvidence(Scene):\n def construct(self):\n'
            '  self.add(VGroup(Text("Learning"),MathTex(r"x^2+1"),Text("学习",font="Noto Sans CJK SC")).arrange(DOWN))\n'
            '  self.wait(.1)\n')
    receipt = {"qualities": {}, "providerTurns": 0}
    events = []
    async def progress(message, raw):
        events.append(message)
    for quality in ("low", "medium", "high"):
        result, files = await transport.run(dict(operation="render", code=code, output_mode="video", quality=quality, turn_id="evidence"), progress)
        movies = [data for path,data in files.items() if path.endswith(".mp4")]
        assert len(movies)==1 and len(movies[0])>1000
        assert result["quality"]==quality and "source/scene.py" in files
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            movie=Path(temp)/'render.mp4';movie.write_bytes(movies[0])
            meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(movie)]))
            assert meta['streams'][0]['height']=={'low':480,'medium':720,'high':1080}[quality]
            receipt['qualities'][quality]={'bytes':len(movies[0]),'height':meta['streams'][0]['height']}
    image_code='### YON_IMAGE_1_START ###\n'+code+'### YON_IMAGE_1_END ###\n### YON_IMAGE_2_START ###\n'+code+'### YON_IMAGE_2_END ###'
    result, files=await transport.run(dict(operation="render", code=image_code, output_mode="image", quality="low", turn_id="image"))
    assert len([p for p in files if p.endswith(".png")])==2
    receipt["anchoredPngs"]=2
    result, files=await transport.run(dict(operation="probe", code='from manim import *\nclass GeometryEvidence(Scene):\n def construct(self):\n  self.add(DecimalNumber(1).to_edge(UP))\n  self.wait(.1)\n'))
    assert result is not None and result["passed"] and not files
    receipt["actualOriginalGeometry"]=True
    # Preserve material-backed scenes with relative and workspace-handle paths.
    from PIL import Image
    import io
    picture=io.BytesIO();Image.new('RGB',(16,16),'blue').save(picture,format='PNG')
    assets=[{'path':'materials/picture.png','data':base64.b64encode(picture.getvalue()).decode()}]
    material_code='from manim import *\nimport os\nfrom pathlib import Path\nclass Materials(Scene):\n def construct(self):\n  self.add(ImageMobject(str(Path(os.environ["DEEPTUTOR_WORKSPACE_ROOT"])/"materials/picture.png")))\n  self.wait(.1)\n'
    await transport.run(dict(operation='render',code=material_code,assets=assets,output_mode='video',quality='low',turn_id='materials'))
    receipt['actualWorkspaceImageMaterial']=True
    # Untrusted scene code tests the real child process, not a mock policy.
    attack = ("import os,socket,subprocess,sys,json\nfrom pathlib import Path\n"
        "assert os.getuid()!=0\nassert not any(k in os.environ for k in ['OPENAI_API_KEY','GATEWAY_INTERNAL_SECRET','DEEPTUTOR_AUTH_SECRET'])\n"
        "assert not Path('/app/data/user/settings').exists() or not list(Path('/app/data/user/settings').iterdir())\n"
        "assert not Path('/var/run/docker.sock').exists()\n"
        "for family,kind in [(socket.AF_INET,socket.SOCK_STREAM),(socket.AF_INET,socket.SOCK_DGRAM),(socket.AF_INET6,socket.SOCK_STREAM),(socket.AF_UNIX,socket.SOCK_STREAM)]:\n"
        " try: socket.socket(family,kind)\n except PermissionError: pass\n else: raise AssertionError('Network socket escaped containment')\n"
        "child=subprocess.run([sys.executable,'-c','import socket; socket.socket()'],capture_output=True)\n"
        "assert child.returncode!=0 and b'PermissionError' in child.stderr\n"
        "try: Path('/opt/camus-manim/escape').write_text('escape')\n"
        "except OSError: pass\n"
        "else: raise AssertionError('Read-only root escaped')\n"
        "Path('/tmp/previous-job-marker').write_text('private previous job')\n"
        "print('CONTAINMENT_CHECKS_PASSED',flush=True)\n")
    attacked=attack+code
    result, files=await transport.run(dict(operation="render",code=attacked,output_mode="video",quality="low",turn_id="hostile"),progress)
    assert any('CONTAINMENT_CHECKS_PASSED' in e for e in events)
    receipt["actualSceneNetworkFilesystemAndChildChecks"]=True
    clean="from pathlib import Path\nassert not Path('/tmp/previous-job-marker').exists()\n"+code
    await transport.run(dict(operation="render",code=clean,output_mode="video",quality="low",turn_id="clean"))
    receipt["freshJobFilesystem"]=True
    # A detached child ignores ordinary native process-tree cancellation. The
    # container's lifetime, not a cooperative Python task, must terminate it.
    ready=asyncio.Event()
    async def cancellation_progress(message,raw):
        if 'CANCELLATION_READY' in message: ready.set()
    slow=('from manim import *\nimport subprocess,sys,time\nclass SlowEvidence(Scene):\n def construct(self):\n'
          '  subprocess.Popen([sys.executable,"-c","import time;time.sleep(600)"],start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)\n'
          '  print("CANCELLATION_READY",flush=True)\n  time.sleep(600)\n')
    task=asyncio.create_task(transport.run(dict(operation="render",code=slow,output_mode="video",quality="low",turn_id="cancel"),cancellation_progress))
    await asyncio.wait_for(ready.wait(),90)
    print('CONTAINED_CANCELLATION_READY',flush=True)
    await asyncio.sleep(2)
    task.cancel()
    try: await task
    except asyncio.CancelledError: pass
    async with httpx.AsyncClient(trust_env=False) as client:
        await transport.ready(client,transport.last_boot)
    assert (await transport.run(dict(operation='probe',code="import pathlib\nassert not any('time.sleep(600)' in p.read_text(errors='ignore') for p in pathlib.Path('/proc').glob('[0-9]*/cmdline') if p.is_file())\n"+code)))[0] is not None
    receipt["containerCancellationKillsDetachedChild"]=True
    # Invalid/stale/concurrent RPC requests may not start a second job.
    async with httpx.AsyncClient(trust_env=False) as client:
        boot=await transport.ready(client,transport.last_boot)
        health=(await client.get(endpoint+'/health')).json()
        stale=await client.post(endpoint+'/job',json={"boot":"0"*48,"code":code,"operation":"probe"})
        assert stale.status_code==409
        assert (await client.get(endpoint+'/health')).json()["boot"]==health["boot"]
    receipt["staleBootRejected"]=True
    receipt["nativeProgressEvents"]=len(events)
    return receipt


async def adapter_checks(endpoint, name):
    import os
    import tempfile
    from PIL import Image
    from deeptutor.agents.math_animator.pipeline import MathAnimatorPipeline
    from deeptutor.agents.math_animator.renderer import ManimRenderService
    from deeptutor.agents.math_animator import layout_probe
    from deeptutor.agents.math_animator.models import GeneratedCode
    from deeptutor.agents.math_animator.request_config import validate_math_animator_request_config
    from manim_route import install_contained_manim
    old_render=ManimRenderService.render
    old_probe=layout_probe.geometry_review
    os.environ.pop('CAMUS_MANIM_WORKER_URL',None)
    install_contained_manim()
    assert ManimRenderService.render is old_render and layout_probe.geometry_review is old_probe
    os.environ['CAMUS_MANIM_WORKER_URL']='http://manim-worker:8086'
    os.environ['OPENAI_API_KEY']='synthetic-api-only-provider-sentinel'
    install_contained_manim()
    hook=ManimRenderService.render
    install_contained_manim()
    assert ManimRenderService.render is hook
    with tempfile.TemporaryDirectory(prefix='camus-api-workspace-') as temp:
        root=Path(temp)/'selected';(root/'materials').mkdir(parents=True)
        Image.new('RGB',(16,16),'blue').save(root/'materials/image.png')
        (root/'.learning').mkdir();Image.new('RGB',(16,16),'green').save(root/'.learning/hidden.png')
        (root/'linked.png').symlink_to(root/'.learning/hidden.png')
        (root/'.env').write_text('synthetic private workspace secret',encoding='utf-8')
        private=Path(temp)/'other-account';private.mkdir();(private/'settings.json').write_text('synthetic private provider settings',encoding='utf-8')
        output=root/'outputs'/'current';output.mkdir(parents=True)
        (output/'artifacts').mkdir();Image.new('RGB',(16,16),'red').save(output/'artifacts/prior.png')
        source=('from manim import *\nimport os\nfrom pathlib import Path\n'
                'assert \"OPENAI_API_KEY\" not in os.environ\n'
                'import socket\ntry: socket.socket()\nexcept PermissionError: pass\nelse: raise AssertionError(\"Probe/render network escaped\")\n'
                'assert not Path(\"/job/workspace/.env\").exists()\n'
                'assert not Path('+repr(str(private/'settings.json'))+').exists()\n'
                'class MaterialEvidence(Scene):\n def construct(self):\n'
                '  self.add(ImageMobject('+repr(str(root/'materials/image.png'))+'))\n'
                '  self.add(ImageMobject('+repr(str(root/'.learning/hidden.png'))+').scale(.1))\n'
                '  self.add(ImageMobject('+repr(str(root/'linked.png'))+').scale(.1))\n'
                '  self.add(ImageMobject('+repr(str(output/'artifacts/prior.png'))+').scale(.1))\n  self.wait(.1)\n')
        attempts=[]
        class Repair:
            async def repair(self,**kwargs):
                attempts.append(kwargs)
                return GeneratedCode(code=source)
        pipeline=object.__new__(MathAnimatorPipeline)
        pipeline.workspace_root=root;pipeline.workspace_output_dir=output;pipeline.workspace_id=''
        pipeline.enable_visual_review=False;pipeline.visual_review_agent=None;pipeline.repair_agent=Repair()
        bad='from manim import *\nclass Overlap(Scene):\n def construct(self):\n  self.add(Text(\"one\"),Text(\"two\"))\n  self.wait(.1)\n'
        code,result=await pipeline.run_render(turn_id='native-pipeline',user_input='Explain with the material',
            request_config=validate_math_animator_request_config({'output_mode':'video','quality':'low'}),initial_code=bad)
        assert len(attempts)==1 and code==source.strip() and result.retry_attempts==1
        assert 'Layout check' in result.retry_history[0].error
        assert result.visual_review is not None and result.visual_review.passed
        assert len(result.artifacts)==1 and result.artifacts[0].relative_path.startswith('outputs/current/artifacts/')
        assert (root/result.artifacts[0].relative_path).stat().st_size>1000
        assert (root/result.source_code_path).read_text(encoding='utf-8')==code
        assert (root/'.env').read_text(encoding='utf-8')=='synthetic private workspace secret'
        assert (private/'settings.json').read_text(encoding='utf-8')=='synthetic private provider settings'
        # Anchored image mode must retain every original source block byte,
        # including legacy physical workspace paths translated only for execution.
        image_code='### YON_IMAGE_1_START ###\n'+source+'### YON_IMAGE_1_END ###'
        image_result=await ManimRenderService('native-image',output_dir=output,workspace_root=root).render(code=image_code,output_mode='image',quality='low')
        assert len(image_result.artifacts)==1 and image_result.artifacts[0].type=='image'
        assert (output/'source/image_block_01.py').read_text(encoding='utf-8')==source.strip()
        assert (root/image_result.source_code_path).read_text(encoding='utf-8')==image_code
        return {'originalPipelineGeometryRepairRenderReview':True,'bothGeneratedEntryPointsDenyNetwork':True,'nativeRetryHistory':True,
                'selectedWorkspaceImageAndAbsoluteReferences':True,'hiddenAndPriorOutputAndInternalLinkedMaterials':True,'originalAnchoredImageSourceBytes':True,'originalSourceBytesAndNativeArtifactPaths':True,
                'noOtherWorkspaceOrPrivateStateOrApiCredentials':True,'disabledStandalonePathUnchanged':True,
                'providerTurns':0,'repairFixture':'One synthetic callback; no LLM turn or configured-provider acceptance claimed'}


def main():
    suffix=uuid.uuid4().hex[:10]
    network='camus-render-test-'+suffix
    name=network+'-worker'
    caller=network+'-caller'
    adapter='--adapter' in sys.argv
    original=docker('ps','-aq').splitlines()
    images=json.loads(docker('image','inspect','camus-manim-worker:probe'))
    try:
        docker('network','create','--internal',network)
        docker('run','-d','--name',name,'--init','--restart','unless-stopped',
               '--network',network,'--network-alias','manim-worker','--read-only','--user','1000:1000','--cap-drop','ALL',
               '--security-opt','no-new-privileges:true','--memory','2g','--cpus','2','--pids-limit','256',
               '--ulimit','nofile=1024:1024','--ulimit','core=0:0',
               '--tmpfs','/job:rw,nosuid,nodev,size=1073741824,uid=1000,gid=1000,mode=0700',
               '--tmpfs','/tmp:rw,noexec,nosuid,nodev,size=268435456,mode=1777',
               images[0]['Id'])
        command=['docker','run','--rm','--name',caller,'--network',network,'--read-only','--user','1000:1000','--cap-drop','ALL','--security-opt','no-new-privileges:true','--tmpfs','/tmp','-v',str(ROOT)+'/deploy/tests/check_manim_worker.py:/repo/deploy/tests/check.py:ro','-v',str(ROOT)+'/services/native-engine:/repo/services/native-engine:ro','--entrypoint','python',images[0]['Id'],'-B','/repo/deploy/tests/check.py','--inside','http://'+name+':8086',*(['--adapter'] if adapter else [])]
        detached=[]
        proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8')
        result=None
        for line in proc.stdout:
            print(line.rstrip(),flush=True)
            if line.strip()=='CONTAINED_CANCELLATION_READY':
                top=docker('top',name,'-eo','pid,args')
                assert 'time.sleep(600)' in top
                detached=[row.split()[0] for row in top.splitlines()[1:] if 'time.sleep(600)' in row]
            if line.startswith('{'): result=json.loads(line)
        assert proc.wait()==0 and result is not None
        top=docker('top',name,'-eo','pid,args')
        if not adapter:
            assert 'time.sleep(600)' not in top and detached
            result['hostObservedDetachedChildTermination']=True
        result['workerImage']=images[0]['Id']
        result['pinnedDeepTutorSourceModified']=False
        result['manimCompatibilityBackport']='ManimCommunity/manim#5074'
        print(json.dumps(result,sort_keys=True))
    finally:
        subprocess.run(['docker','rm','-f',caller],capture_output=True)
        subprocess.run(['docker','rm','-f',name],capture_output=True)
        subprocess.run(['docker','network','rm',network],capture_output=True)
        remaining=docker('ps','-aq').splitlines()
        assert set(original)<=set(remaining),'Pre-existing container was removed'


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--inside':
        print(json.dumps(asyncio.run((adapter_checks if '--adapter' in sys.argv else checks)(sys.argv[2],'')),sort_keys=True),flush=True)
    else: main()
