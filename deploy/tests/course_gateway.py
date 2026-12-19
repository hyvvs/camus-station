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

        async def submit(request):
            if request.url.path=="/api/camus-source":
                if request.method=="GET":
                    return httpx.Response(200,json={"sourceCourse":1})
                write(owner="user:"+case.owner,ticket=request.headers["x-camus-course"])
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=f.app),
                                             base_url="http://gateway") as client:
                    while True:
                        row = read()
                        if "document" in row:
                            saved.update(row)
                            return httpx.Response(202,json={"id":saved["run"]["id"]})
                        response = await client.post("/internal/study/course",json=row)
                        case.assertEqual(response.status_code,200)
                        write(plan=response.json())
            if saved:
                if request.url.path=="/api/generation-runs/"+saved["run"]["id"]:
                    return httpx.Response(200,json={"run":saved["run"]})
                if request.url.path=="/api/stages/"+saved["run"]["stageId"]:
                    return httpx.Response(200,json=saved["document"])
            return await original.handle_async_request(request)

        f.service.transport = httpx.MockTransport(submit)
        key = case.library("course-review")["scope"]
        stage = case.library("course",scope=key)["lessonId"]
        case.answer = answer
        question = dict(stage=stage,agents=["camus-guide","camus-reader"],question=case.opts["question"])
        url = "/gateway/study-context/materials/course/discuss"
        events = f.client.post(url,headers=f.headers,json=question)
        case.assertEqual(events.status_code,200,events.text)
        case.assertIn("fixture-quote",events.text)
        f.content = b'q'*52
        case.assertEqual(f.client.post(url,headers=f.headers,json=question).status_code,409)
        case.assertEqual(len(case.sent),2)
        write(verified=True)
    finally:
        case.doCleanups()


if __name__=="__main__":
    main()
