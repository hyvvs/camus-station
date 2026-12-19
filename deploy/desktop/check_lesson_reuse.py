"""Exercise only generated recovery fixtures in check_fresh_runtime's temporary stack."""
import json
from pathlib import Path
import re


def check_lesson(request, csrf, fixture):
    # Rebind just the stage ID to the fresh stack. Preserve the original
    # generated scene ids, order and text. No external provider is contacted.
    if not re.fullmatch(r"generated-lesson-[a-f0-9]{10}", fixture):
        raise ValueError("Use the name emitted by --lesson-snapshots")
    root = Path(__file__).resolve().parents[2] / ".phase0-artifacts"
    folder = (root / fixture).resolve(strict=True)
    assert folder.parent == root.resolve()
    partial, complete = [json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
                         for name in ("partial", "complete")]
    assert not partial["outline"]["generationComplete"] and complete["outline"]["generationComplete"]
    assert partial["scenes"] == complete["scenes"][:1]
    assert [scene["id"] for scene in complete["scenes"]] == ["scene-o1", "scene-o2", "scene-o3"]
    assert all(scene["actions"][0]["text"] == "Say "+scene["title"] for scene in complete["scenes"])

    def call(method, path, body=None, expected=200):
        status, data = request(method, path, json.dumps(body).encode() if body is not None else None,
                               {"X-CSRF-Token": csrf})
        assert status == expected, (method, path, status)
        if expected != 200 and expected != 201:
            assert b"quote" not in data and b"Say Intro" not in data
        return json.loads(data)

    base = "/gateway/study-context"
    library = base + "/materials/library/"
    saved = call("GET", base+"/materials")
    revision = call("GET", base)["revision"]
    context = dict(reference=dict(engine="tutor", kind="workspace", id=""), workspace=None)

    def new_stage():
        result = call("POST", "/api/stages", {"name":"Learning optics"}, 201)
        return result["stage"]["id"]

    def save_snapshot(key, snapshot):
        path = "/api/stages/"+key
        original = call("GET", path)
        stage = {**original["stage"], "agentIds":[]}
        scenes = [{**scene, "stageId":key} for scene in snapshot["scenes"]]
        call("PUT", path, {**original, "stage":stage, "scenes":scenes, "outline":snapshot["outline"]})
        assert call("GET", path)["scenes"] == scenes

    def capture(key):
        pointer = dict(reference=dict(engine="classroom",kind="stage",id=key), workspace=None)
        intent = dict(context=context, revision=revision, selection=dict(mode="selected", references=[pointer]))
        source = call("POST", library+"capture", intent)["sources"][0]

        def operate(action, expected=200, **options):
            doc = dict(sourceId=source["sourceId"], versionId=source["versionId"], options=options)
            return call("POST", library+"documents/"+action, dict(intent, document=doc), expected)
        return source, operate

    def citation(run, sha, query):
        hit, = run("search", sha256=sha, query=query)["hits"]
        assert hit["location"]["sceneId"] == "scene-o"+str(hit["page"])
        args = {k:hit[k] for k in ("first","last","page","start","quote","citationId")}
        assert run("verify", sha256=sha, **args)["text"] == "Say "+query
        return args

    key = new_stage()
    save_snapshot(key, partial)
    old, early = capture(key)
    sha = early("prepare")["sha256"]
    assert early("step", sha256=sha, cursor=0)["searchable"] == 1
    old_proof = citation(early, sha, "Intro")
    save_snapshot(key, complete)
    early("verify", 409, sha256=sha, **old_proof)
    current, run = capture(key)
    assert old["sourceId"] == current["sourceId"] and old["versionId"] != current["versionId"]
    assert run("status")["state"] == "unprepared"
    job = run("prepare")
    digest = job["sha256"]
    run("step", 409, sha256=sha, cursor=0)
    saved_step = run("step", sha256=digest, cursor=0, first=2, last=2)
    assert saved_step["searchable"] == 1 and saved_step["pending"] == 2
    body = citation(run, digest, "Body")
    assert not run("search", sha256=digest, query="Intro")["hits"]

    def after_restart():
        assert capture(key)[0] == current
        assert run("status") == saved_step
        assert citation(run, digest, "Body") == body
        assert run("step", sha256=digest, cursor=0) == saved_step
        final = run("step", sha256=digest, cursor=saved_step["cursor"])
        assert final["state"] == "ready" and final["searchable"] == 3
        first = citation(run, digest, "Intro")
        assert first["citationId"] != old_proof["citationId"]
        run("verify", 409, sha256=digest, **old_proof)
        assert citation(run, digest, "End")["page"] == 3
        assert not run("search", sha256=digest, query="End", first=1, last=2)["hits"]
        other = new_stage()
        # Two identically named lessons must never share a derivative.
        save_snapshot(other, {**complete, "scenes":[{**s, "id":"other-"+s["id"]} for s in complete["scenes"]]})
        same_name, second = capture(other)
        assert same_name["sourceId"] != current["sourceId"]
        assert second("status")["state"] == "unprepared"
        other_sha = second("prepare")["sha256"]
        second("step", sha256=other_sha, cursor=0)
        second("verify", 409, sha256=other_sha, **first)
        assert call("GET",base+"/materials") == saved
    return after_restart
