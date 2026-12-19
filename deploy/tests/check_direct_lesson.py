"""Run a generated course against one isolated original Classroom store on G:."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from check_classroom_job_recovery import ROOT, SUITE, MARKER, isolated_environment


def main(app, collections=False, *, connected=None, source_course=False):
    app = app.resolve(strict=True)
    tests = (app / "tests").resolve(strict=True)
    if not app.is_relative_to((ROOT / ".phase0-artifacts").resolve(strict=True)) or not tests.is_relative_to(app):
        raise ValueError("Use a private Classroom test copy")
    template = (ROOT / "upstream/openmaic" / SUITE).read_text(encoding="utf-8")
    if template.count(MARKER) != 1 or (app / SUITE).read_text(encoding="utf-8") != template:
        raise RuntimeError("Review updated native generation fixtures")
    for module in ("lib/server/generation/run/engine.ts", "lib/server/generation/run/document.ts",
                   "lib/persistence/owner-bound-document-store.ts", "lib/persistence/server-provider.ts",
                   "packages/@openmaic/storage/src/document/pg.ts"):
        if (app / module).read_text(encoding="utf-8") != (ROOT / "upstream/openmaic" / module).read_text(encoding="utf-8"):
            raise RuntimeError(f"Refresh the private Classroom copy before testing {module}")
    fixture = template.split(MARKER)[0]
    with tempfile.TemporaryDirectory(dir=tests, prefix="camus-direct-") as suite:
        directory = Path(suite)
        config = directory / "vitest.config.ts"
        config.write_text("import config from '../../vitest.config';\n"
                          "export default { ...config, envDir: false };\n", encoding="utf-8")
        case = directory / "direct.test.ts"
        name = "classroom_connected_lesson.ts" if connected else "classroom_direct_lesson.ts"
        if source_course:
            import json
            from source_course import course_plan
            name = "classroom_source_course.ts"
            for module in ("lib/server/generation/run/runner.ts","lib/server/generation/run/services.ts",
                           "lib/server/generation-run-hooks/registry.ts", "lib/chat/pi/tools/native-spotlight.ts"):
                if (app/module).read_text(encoding="utf-8") != (ROOT/"upstream/openmaic"/module).read_text(encoding="utf-8"):
                    raise RuntimeError(f"Refresh Classroom test copy for {module}")
            for module in ("source-course.ts","source-course-route.ts","source-course-admission.ts"):
                shutil.copyfile(ROOT / "apps/shell/continuous" / module, directory / module)
            # Exercise the actual assembled endpoints, with imports redirected
            # to their temporary copies. No compiled or upstream files are changed.
            build = directory / "camus-classroom-identity-admission"
            subprocess.run([shutil.which("node"), "-e",
                "const {prepare}=require('./apps/shell/scripts/prepare-classroom-identity.cjs');"
                "prepare(process.argv[1],{...require('./apps/shell/lib/native-branding.json'),assets:[]},true)",
                str(build)], env={**os.environ, "TEMP":str(directory), "TMP":str(directory),
                                 "TMPDIR":str(directory)}, check=True, cwd=ROOT, timeout=30)
            routes = {"pi":"app/api/chat/pi/route.ts", "start":"app/api/agent/sessions/route.ts",
                      "send":"app/api/agent/sessions/[id]/messages/route.ts",
                      "probe":"lib/server/agent-runtime/curriculum-tools.ts"}
            for short, relative in routes.items():
                target = directory / ("source-course-" + short + ".ts")
                source = (build / "overlay" / relative).read_text(encoding="utf-8").replace(
                    "@/lib/camus-source-course-admission", "./source-course-admission")
                if short == "probe":
                    source = source.replace("from './", "from '@/lib/server/agent-runtime/").replace(
                        "@/lib/server/agent-runtime/source-course-admission", "./source-course-admission")
                target.write_text(source, encoding="utf-8")
            # The isolated copy has source packages, not prebuilt dist declarations.
            tsconfig = {"extends":"../../tsconfig.json","compilerOptions":{"incremental":False,"paths":{
                "@/*":["../../*"],"@openmaic/editor/ui":["../../packages/@openmaic/editor/src/ui/index.ts"],
                "@openmaic/importer":["../../packages/@openmaic/importer/src/index.ts"]}},
                "include":["source-course*.ts","../../next-env.d.ts","../../types/*.d.ts",
                           "../../lib/export/*.d.ts","../../packages/@openmaic/importer/src/types/*.d.ts"]}
            (directory/"tsconfig.json").write_text(json.dumps(tsconfig),encoding="utf-8")
            plan = course_plan([dict(excerpt="Light travels through a lens.", gap="lens", start=4)],
                               dict(sha256="c"*64), dict(page=8,citationId="f"*64))
            (directory / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        case.write_text(fixture + Path(__file__).with_name(name).read_text(
            encoding="utf-8"), encoding="utf-8")
        env = isolated_environment(directory, "postgres://localhost:1/camus_offline")
        env.pop("PG_CONTRACT_URL", None)
        env.update(CAMUS_TEST_PYTHON=sys.executable, CAMUS_TEST_READER=str(Path(__file__).resolve()),
                   PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
                   PYTHONPATH=os.pathsep.join(str(ROOT / p) for p in [
                       "services/gateway", "services/gateway/tests", "packages/contracts/python",
                       "services/native-engine", "upstream/deeptutor", "deploy/tests"]))
        if source_course:
            subprocess.run([shutil.which("node"), "node_modules/typescript/bin/tsc", "--pretty", "false",
                            "-p", str(directory)],env=env,cwd=app,timeout=140,check=True)
            env["CAMUS_TEST_PLAN"] = str(directory / "plan.json")
        files = [case.relative_to(app).as_posix()]
        if source_course:
            linked = directory / "linked.test.ts"
            linked.write_text(fixture + Path(__file__).with_name("classroom_source_gateway.ts").read_text(
                encoding="utf-8"),encoding="utf-8")
            env["CAMUS_TEST_COURSE"] = str(Path(__file__).resolve().with_name("course_gateway.py"))
            files.append(linked.relative_to(app).as_posix())
        if connected:
            container, subject, password = connected
            stage = directory / "stage.txt"
            env.update(CAMUS_TEST_CONTAINER=container, CAMUS_TEST_OWNER="user:"+subject,
                       CAMUS_TEST_PASSWORD=password, CAMUS_TEST_STAGE=str(stage))
            test = subprocess.run([shutil.which("node"), "node_modules/vitest/vitest.mjs", "run",
                                   "--config", config.relative_to(app).as_posix(), "--maxWorkers=1", *files],
                                  env=env, cwd=app, timeout=115, capture_output=True)
            if test.returncode:
                error = (test.stdout+test.stderr).decode(errors="replace")
                raise RuntimeError(error.replace(password, "<password>").replace(subject, "<subject>")[-2000:])
            return stage.read_text(encoding="utf-8")
        if collections:
            for name in ("material-library", "material-library-schema-upgrade", "stage-access-fidelity",
                         "stage-meta-tenancy"):
                path = f"tests/persistence/{name}.test.ts"
                if (app / path).read_text(encoding="utf-8") != (ROOT / "upstream/openmaic" / path).read_text(encoding="utf-8"):
                    raise RuntimeError(f"Refresh the private Classroom copy before testing {name}")
                files.append(path)
        subprocess.run([shutil.which("node"), "node_modules/vitest/vitest.mjs", "run", "--config",
                        config.relative_to(app).as_posix(), "--maxWorkers=1", *files],
                       env=env, cwd=app, timeout=360 if collections else 115, check=True)
        if source_course:
            # One durable off-installation store, three independent worker processes.
            recovery = directory / "recovery.test.ts"
            recovery.write_text(fixture + Path(__file__).with_name("classroom_source_recovery.ts")
                                .read_text(encoding="utf-8"), encoding="utf-8")
            env["CAMUS_RECOVERY_DB"] = str(directory / "recovery-db")
            for phase in ("start", "resume", "reopen"):
                subprocess.run([shutil.which("node"), "node_modules/vitest/vitest.mjs", "run",
                                "--config", config.relative_to(app).as_posix(), "--maxWorkers=1",
                                recovery.relative_to(app).as_posix()], cwd=app, timeout=100, check=True,
                               env={**env, "CAMUS_RECOVERY_PHASE": phase})


def read_generated(key):
    """Use the gateway test principal with two in-process test transports."""
    import json
    import httpx
    from test_document_jobs import DocumentJobs
    from check_native_collections import single_writer
    from document_routes import validate
    from document_units import operate_units

    fixture = DocumentJobs()
    try:
        fixture.setUp()
        with tempfile.TemporaryDirectory() as scratch, single_writer():
            root = Path(scratch)

            deliveries = []

            def handle(request):
                path = request.url.path
                if path.startswith("/api/stages/"):
                    assert path in (f"/api/stages/{key}/manifest", f"/api/stages/{key}/scenes")
                    print("READ " + json.dumps([path.split("/")[-1], request.url.params.get("ids")]), flush=True)
                    data = json.loads(input())
                    return httpx.Response(200, json=data) if data else httpx.Response(404)
                if path.startswith("/internal/camus/documents/"):
                    assert request.headers["x-document-kind"] == "stage"
                    payload = json.loads(request.content)
                    if "scenes" in payload:
                        deliveries.append(path.split("/")[-1])
                    result = operate_units(root, request.headers, path.split("/")[-1], payload, validate)
                    return httpx.Response(200, json=result)
                return fixture.handle(request)

            fixture.service.transport = httpx.MockTransport(handle)
            pointer = fixture.pointer("classroom", "stage", key, None)
            body = dict(revision=fixture.revision, context=fixture.context,
                        selection=dict(mode="selected", references=[pointer]))
            base = "/gateway/study-context/materials/library/"
            before = fixture.record()

            def post(action, code=200):
                r = fixture.client.post(base+action, json=body, headers=fixture.headers)
                assert r.status_code == code, (action, r.status_code)
                if code != 200:
                    assert b"quote" not in r.content and b"Say Body" not in r.content
                return r.json()

            source, = post("capture")["sources"]
            assert source["reference"]["id"] == key
            def run(action, code=200, **options):
                body["document"] = dict(sourceId=source["sourceId"], versionId=source["versionId"], options=options)
                return post("documents/"+action, code)

            def signal(name):
                print("READ " + json.dumps([name, None]), flush=True)
                assert json.loads(input()) is True

            job = run("prepare")
            sha = job["sha256"]
            signal("switch-after-read")
            run("step", 404, sha256=sha, cursor=job["cursor"])
            assert not deliveries
            signal("restore")
            status = run("status", sha256=sha)
            assert status["cursor"] == job["cursor"] and status["searchable"] == 0
            assert run("step", sha256=sha, cursor=job["cursor"])["searchable"] == 3
            assert deliveries == ["step"]
            hit, = run("search", sha256=sha, query="Body", first=2, last=2)["hits"]
            assert hit["location"]["sceneId"] == "scene-o2"
            proof = {k: hit[k] for k in ("citationId", "first", "last", "page", "start", "quote")}
            assert run("verify", sha256=sha, **proof)["text"] == "Say Body"
            assert not run("search", sha256=sha, query="Intro", first=2, last=2)["hits"]
            signal("other-owner")
            run("verify", 404, sha256=sha, **proof)
            assert before == fixture.record()
            print("VERIFIED", flush=True)
    finally:
        fixture.doCleanups()


if __name__ == "__main__" and sys.argv[1:2] == ["--reader"]:
    read_generated(sys.argv[2])
elif __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("--collections", action="store_true", help="Include native in-memory folder and access checks")
    parser.add_argument("--source-course", action="store_true")
    args = parser.parse_args()
    main(args.app, args.collections, source_course=args.source_course)
