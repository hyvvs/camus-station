"""Bridge only a synthetic Classroom transport to the actual in-memory native runner."""
import json
import sys
import httpx
from test_source_course import CourseCases


def read():
    return json.loads(sys.stdin.readline())


def write(**data):
    print("COURSE",json.dumps(data),flush=True)


def main():
    case = CourseCases()
    try:
        case.setUp()
        case.setup_library(False)
        f = case.fixture
        answer = case.answer
        case.answer = {"sections":[answer]}
        case.result["page"] = case.hit["page"]
        f.response = httpx.Response(200,json=case.result)
        original = f.service.transport
        saved = {}
        attempts = 0

        async def submit(request):
            nonlocal attempts
            if request.url.path=="/api/camus-source":
                if request.method=="GET":
                    return httpx.Response(200,json={"sourceCourse":1})
                case.assertFalse(saved)
                write(owner="user:"+case.owner,ticket=request.headers["x-camus-course"])
                row = read()
                case.assertEqual(row["step"],"start")
                await checkpoint(row)
                saved["id"] = row["run"]
                return httpx.Response(202,json={"id":saved["id"]})
            if saved and request.url.path=="/api/generation-runs/"+saved["id"]:
                attempts += 1
                if attempts == 1:
                    return httpx.Response(503)
                while True:
                    row = read()
                    if "document" in row:
                        saved.update(row)
                        case.assertEqual(row["run"]["id"],saved["id"])
                        return httpx.Response(200,json={"run":saved["run"]})
                    await checkpoint(row)
            if "document" in saved and request.url.path=="/api/stages/"+saved["run"]["stageId"]:
                return httpx.Response(200,json=saved["document"])
            return await original.handle_async_request(request)

        async def checkpoint(row):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=f.app),
                                         base_url="http://gateway") as client:
                response = await client.post("/internal/study/course",json=row)
                case.assertEqual(response.status_code,200)
                write(plan=response.json())

        f.service.transport = httpx.MockTransport(submit)
        key = case.library("course-review")["scope"]
        stage = case.library("course",scope=key)["lessonId"]
        case.assertEqual(attempts,2)
        case.answer = answer
        question = dict(stage=stage,agents=["camus-guide","camus-reader"],question=case.opts["question"])
        url = "/gateway/study-context/materials/course/discuss"
        events = f.client.post(url,headers=f.headers,json=question)
        case.assertEqual(events.status_code,200,events.text)
        case.assertIn("fixture-quote",events.text)
        source = "/gateway/study-context/materials/citation"
        identity = dict(recipient=f.pointer("classroom", "stage", stage, None), index=0)
        opened = f.client.post(source, headers=f.headers, json=identity)
        case.assertEqual(opened.status_code, 200, opened.text)
        case.assertEqual(opened.json()["excerpt"], "fixture-quote")
        case.assertEqual(opened.json()["lesson"]["passages"], ["unchanged"])
        f.content = b'q'*52
        case.assertEqual(f.client.post(source, headers=f.headers, json=identity).status_code, 409)
        case.assertEqual(f.client.post(url,headers=f.headers,json=question).status_code,409)
        case.assertEqual(len(case.sent),2)
        write(verified=True)
    finally:
        case.doCleanups()


if __name__=="__main__":
    main()
