"""Validate the exact personal native-engine rollout before touching services.

This module performs no Docker actions and reads no credentials. Native volumes,
settings, identity and unrelated services must survive the compiled plan intact.
"""
from copy import deepcopy

API_IMAGE = "sha256:b17fc6852e7e3dfba46f59076616865dbd4ca51e9a3e771f05f47ffbb433e234"
WORKER_IMAGE = "sha256:1fd68c6b684ad2bb5ef365395b63d49cb1eeba5b496a0a2d5f42d8a22c7079c8"

class RolloutRejected(ValueError):
    pass

def require(value, message):
    if not value:
        raise RolloutRejected(message)

def validate_plan(before, after):
    """Accept only the tested API image plus its secret-free private worker."""
    old, new = before["services"], after["services"]
    require("manim-worker" not in old, "Worker already exists; review its current state first")
    require(set(new) == set(old) | {"manim-worker"}, "Unexpected service change")
    for name in old:
        if name != "tutor-core-api":
            require(new[name] == old[name], "An unrelated service would change: " + name)
    api = deepcopy(new["tutor-core-api"])
    require(api.get("image") == API_IMAGE and "build" not in api, "Use the exact tested native image without rebuilding")
    require(api.pop("init", None) is True, "Native process reaping is required")
    require(api.get("environment", {}).pop("CAMUS_MANIM_WORKER_URL", None) == "http://manim-worker:8086", "Invalid contained-worker endpoint")
    require(api.get("networks", {}).pop("manim-private", "missing") != "missing", "Private worker network is missing")
    deps = api.get("depends_on", {})
    require("manim-worker" in deps, "Worker startup dependency is missing")
    deps.pop("manim-worker")
    original = deepcopy(old["tutor-core-api"])
    for value in (api, original):
        value.pop("image", None); value.pop("build", None); value.pop("init", None)
    require(api == original, "Native settings, mounts, command, identity or permissions would change")
    worker = new["manim-worker"]
    allowed = {"image", "init", "restart", "user", "read_only", "tmpfs", "mem_limit", "cpus", "pids_limit", "ulimits", "cap_drop", "security_opt", "networks", "command", "entrypoint"}
    require(set(worker) <= allowed, "Worker exposes an unreviewed host, credential or execution setting")
    require(worker.get("command") is None and worker.get("entrypoint") is None, "Worker must retain its tested entrypoint and command")
    require(worker.get("restart") == "unless-stopped", "Worker restart policy changed")
    require(worker.get("ulimits") in ({"core": {}, "nofile": {"soft": 1024, "hard": 1024}}, {"core": {"soft": 0, "hard": 0}, "nofile": {"soft": 1024, "hard": 1024}}), "Worker file/core limits changed")
    require(worker.get("image") == WORKER_IMAGE, "Use the exact tested worker image")
    require(worker.get("init") is True and worker.get("read_only") is True and worker.get("user") == "1000:1000", "Worker must remain non-root, read-only and reaped")
    require(worker.get("cap_drop") == ["ALL"] and worker.get("security_opt") == ["no-new-privileges:true"], "Worker security boundary changed")
    require(set(worker.get("networks", {})) == {"manim-private"}, "Worker may join only its isolated private network")
    require(0 < int(worker.get("mem_limit", 0)) <= 2*1024**3 and 0 < float(worker.get("cpus", 0)) <= 2 and 0 < int(worker.get("pids_limit", 0)) <= 256, "Worker resource bounds are missing or widened")
    require(worker.get("tmpfs") == ["/job:rw,nosuid,nodev,size=1073741824,uid=1000,gid=1000,mode=0700", "/tmp:rw,noexec,nosuid,nodev,size=268435456,mode=1777"], "Worker scratch boundary changed")
    oldnet, newnet = before.get("networks", {}), after.get("networks", {})
    require(set(newnet) == set(oldnet) | {"manim-private"}, "Unexpected network change")
    require(all(newnet[k] == v for k,v in oldnet.items()), "An existing network would change")
    require(set(newnet["manim-private"]) <= {"name", "internal", "ipam"}, "Worker network exposes unreviewed routing options")
    require(not newnet["manim-private"].get("ipam"), "Worker network IP routing changed")
    require(newnet["manim-private"].get("internal") is True, "Worker network must have no external route")
    for key in set(before) | set(after):
        if key not in {"services", "networks"}:
            require(before.get(key) == after.get(key), "Existing deployment resources would change: " + key)
    return {"apiImage": API_IMAGE, "workerImage": WORKER_IMAGE, "unchangedServices": sorted(set(old)-{"tutor-core-api"}), "existingNativeDataAndIdentityPreserved": True, "workerContained": True}
