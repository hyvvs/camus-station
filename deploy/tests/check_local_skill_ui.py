"""Explicit local UI exercise. Only fixture requests cross the stdio bridge."""
import json
import subprocess
from check_local_skill_trials import Trials, LocalSkillRunner, RUN, SAVED, ROOT


def main():
    demo = Trials()
    demo.setUp()
    try:
        del demo.files["book/run.py"]
        demo.files["book/run.mjs"] = "console.log('<b>'+text+' / '+(saved??'none')+'</b>')"
        demo.install(LocalSkillRunner())
        original = demo.saved()
        allowed = {RUN + action for action in ("review", "run", "save", "cancel")}
        allowed.update((SAVED+"list", "/gateway/skill-library/imports/installed"))
        with subprocess.Popen(["node", "deploy/tests/check_local_skill_ui.cjs"], cwd=ROOT,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True, encoding="utf-8") as child:
            try:
                print(json.dumps(demo.chosen), file=child.stdin, flush=True)
                for line in child.stdout:
                    request = json.loads(line)
                    if request["path"] not in allowed:
                        raise AssertionError("Unexpected route")
                    response = demo.client.post(request["path"], json=request["body"], headers=demo.headers)
                    print(json.dumps(dict(id=request["id"], status=response.status_code, body=response.json())),
                          file=child.stdin, flush=True)
                demo.assertEqual(child.wait(timeout=15), 0)
            finally:
                if child.poll() is None:
                    child.kill()
        records = demo.api("list", {}, prefix=SAVED)
        demo.assertEqual(len(records), 2)
        demo.assertEqual(demo.api("open", original, prefix=SAVED)["text"], "Private answer")
        new, = [r for r in records if r["id"] != original["id"]]
        ref = dict(id=new["id"], revision=new["revision"])
        demo.assertEqual(demo.api("open", ref, prefix=SAVED)["text"], "<b>Study / Private answer</b>\n")
        print("Installed package → review → edit → confirm → inert text → independent private save passed")
    finally:
        demo.doCleanups()


if __name__ == "__main__":
    main()
