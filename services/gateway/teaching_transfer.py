"""Read-only comparisons. Never persist a link, answer, grade or inferred preference."""
import math
from typing import NamedTuple

from fastapi import HTTPException

from learner_settings import CHANGED, valid
from material_resolution import digest, metadata, segment
from merge_contracts.study_context import ContextError, NativePointer
from source_access import inspect_source
from study_citations import KIND as CITATIONS, lesson_key, lesson_state
from teaching_events import admitted, session_limits
from teaching_methods import checks, label
from teaching_path import difficulty_progress, path_scope


def current(ok):
    if not ok:
        raise HTTPException(409, CHANGED)


async def native(app, principal, workspace, route):
    async with app.state.material_resolution.tutor_client(principal) as client:
        return await metadata(client, "/api/" + route, {"dt_workspace":workspace})


async def topic(app, principal, workspace, identifier):
    value = await native(app, principal, workspace, "mastery-paths/topics/" + segment(identifier))
    current(value.get("path_id") == identifier and type(value.get("path_revision")) is int)
    return value


def points(progress):
    result = {}
    modules = progress.get("modules")
    current(isinstance(modules, list))
    for module in modules:
        current(isinstance(module, dict) and isinstance(module.get("knowledge_points"), list))
        for point in module["knowledge_points"]:
            current(isinstance(point, dict) and label(point.get("id")) and label(point.get("name"))
                    and point["id"] not in result)
            result[point["id"]] = point
    return result


class BookAssignment(NamedTuple):
    title: str
    revision: int
    binding: str
    added: float | None
    created: float | None
    updated: float | None


def recorded(value):
    return value if type(value) in (float, int) and 0 < value < 1e12 else None


def book_period(books, first):
    """Native clocks can disprove a historical link. They cannot prove use."""
    dates = [stamp for b in books for stamp in (b.added,b.created,b.updated)]
    boundary = max((d for d in dates if d is not None), default=0)
    if boundary >= first:
        return "older", boundary
    if None in dates or any(b.updated < b.created for b in books):
        return "unknown", boundary
    return "current", boundary


async def assigned_books(app, principal, workspace, sources, goals):
    """Match original source IDs in their declared workspace, never display titles."""
    if not isinstance(sources, list):
        return {}
    refs = {}
    for item in sources:
        if not isinstance(item, dict) or not label(item.get("id")) or item["id"] in refs:
            return {}
        refs[item["id"]] = item
    ids = {}
    for goal in goals:
        selected = goal.get("topic_source_ids")
        if not isinstance(selected, list) or not selected:
            continue
        books = []
        for key in selected:
            item = refs.get(key) if label(key) else None
            if not item or item.get("available") is not True:
                break
            if item.get("kind") != "book":
                continue
            meta = item.get("metadata")
            if (not isinstance(meta, dict) or (meta.get("content_workspace_id") or "") != workspace
                    or not label(item.get("source_id"))):
                break
            books.append((item["source_id"],key,recorded(item.get("created_at"))))
        else:
            if books and len(books) == len({k for k,_,_ in books}):
                ids[goal["id"]] = books
    if not ids:
        return {}
    catalog = (await native(app, principal, workspace, "books")).get("books")
    current(isinstance(catalog, list))
    titles = {}
    for book in catalog:
        if not isinstance(book, dict) or not label(book.get("id")):
            continue
        key = book["id"]
        ready = (key not in titles and book.get("status") == "ready" and label(book.get("title"))
                 and type(book.get("revision")) is int and book["revision"] > 0)
        # Reused identifiers and equal titles cannot prove the same edition.
        # Keep the native revision inside the comparison proof, never the UI.
        titles[key] = book if ready else None
    return {
        goal: {k:BookAssignment(titles[k]["title"][:120], titles[k]["revision"], binding, added,
                                recorded(titles[k].get("created_at")), recorded(titles[k].get("updated_at")))
               for k,binding,added in books}
        for goal,books in ids.items() if all(titles.get(k) for k,_,_ in books)
    }


async def attach_books(app, principal, workspace, path, version, links):
    value = await topic(app, principal, workspace, path)
    current(value["path_revision"] == version)
    goals = {point["id"]:point for a,b,_,_ in links for point in (a,b)}
    books = await assigned_books(app, principal, workspace, value.get("sources"), goals.values())
    if not books:
        return
    latest = await topic(app, principal, workspace, path)
    current(latest["path_revision"] == version)
    current(books == await assigned_books(app, principal, workspace, latest.get("sources"), goals.values()))
    for a,b,row,starts in links:
        source, target = books.get(a["id"]), books.get(b["id"])
        if source and target and source.keys().isdisjoint(target):
            row["books"] = [[book.title for book in side.values()] for side in (source, target)]
            if starts:
                periods = [book_period(side.values(), start)[0]
                           for side,start in zip((source,target),starts)]
                row["bookHistory"] = ("older" if "older" in periods else
                                      "unknown" if "unknown" in periods else "current")


def quiz_matches(scene, version):
    # Same ordered definition as quiz-version.mjs. Never use quiz answers
    # supplied by the browser or compare a historical retry to an edited quiz.
    content = scene.get("content")
    current(scene.get("type") == "quiz" and isinstance(content, dict))
    questions = content.get("questions")
    current(isinstance(questions, list) and questions)
    current(all(isinstance(q, dict) and label(q.get("id")) for q in questions))
    current(len({q["id"] for q in questions}) == len(questions))
    definition = []
    for q in questions:
        current(isinstance(q, dict) and label(q.get("id")) and label(q.get("question")))
        options = q.get("options")
        current(options is None or isinstance(options, list) and all(isinstance(o, dict) for o in options))
        definition.append([q["id"], q.get("type"), q["question"],
                           [[o.get("value"),o.get("label")] for o in options] if options is not None else None,
                           q.get("answer"), q.get("hasAnswer"), q["points"] if q.get("points") is not None else 1,
                           q.get("analysis"), q.get("commentPrompt")])
    current(version == "quiz-v1-" + digest(definition))


async def classroom_sources(service, principal, stage, scene, version, guard):
    selection = service.app.state.material_selection
    saved = service.vault.get(principal.owner_id, CITATIONS, lesson_key(stage))
    if not saved or saved.get("quiz") != scene:
        return None
    books = set()
    workspace = None
    for claim in saved["claims"]:
        pointer = NativePointer.from_payload(claim["origin"]["source"])
        if pointer.reference.engine != "tutor" or pointer.reference.kind != "book" or not pointer.workspace:
            return None
        if workspace is None:
            workspace = pointer.workspace.id
        if workspace != pointer.workspace.id:
            return None
        books.add(pointer.reference.id)
    if not books:
        return None
    await guard()
    await lesson_state(selection, principal, stage, saved, review_quiz=lambda s:quiz_matches(s,version))
    for claim in saved["claims"]:
        await inspect_source(selection, principal, claim["origin"], guard)
    await guard()
    return workspace, books, digest(saved)


def later_baseline(progress, objective, since, now, key, hidden, *, books=None):
    sessions = checks(progress, objective, since, now)
    if not sessions:
        return {}
    last = max(sessions.values(), key=lambda row:row["end"])
    if last["miss"] or not last["independent"]:
        return {}
    # A later mixed-objective or straddling session must block a previous
    # success even if it is ineligible for a comparison itself.
    if any(e.get("knowledge_point_id")==objective and e["timestamp"]>last["end"]
           for e in progress["learning_evidence"]):
        return {}
    result = {}
    if books:
        # Keep older grades on the path. Do not present them as evidence
        # of transfer from a book that was assigned or changed later.
        period, boundary = book_period(books.values(), last["start"])
        result["bookHistory"] = period
        if period == "older":
            return result
        since = max(since, boundary * 1000)
    ordered = sorted((g for g in sessions.values() if g["start"]*1000 > since),
                     key=lambda row:row["start"])
    result.update(after=math.ceil(last["end"] * 1000), **difficulty_progress(ordered))
    from teaching_methods import method_results
    observations = method_results(progress,objective,since,now,at_check=last["end"])
    if observations and len(observations)==1:
        identity,summary=observations[0]
        if hidden.get(digest(["method-review",key,identity])) != -1:
            result["method"] = summary["method"]
            result["report"] = summary["report"]
    return result


async def compare(service, principal, data, check):
    """Offer eligible paths, then objectives only in the path explicitly selected."""
    valid(isinstance(data, dict))
    try:
        recipient = NativePointer.from_payload(data.get("recipient"))
    except (ContextError, TypeError, AttributeError):
        raise HTTPException(400, "Choose a lesson or path.") from None
    classroom = recipient.reference.engine == "classroom"
    valid(recipient.workspace is None and recipient.reference.kind == ("stage" if classroom else "workspace"))
    required = {"recipient","window"} | ({"scene","version"} if classroom else {"pathId"})
    valid(set(data) in (required, required | {"peer"}, required | {"peer","point","scope"}))
    for k in set(data) - {"recipient"}:
        valid(label(data[k]) and len(data[k]) <= 512)
    source = {"recipient":recipient.to_payload()}
    if not classroom:
        source["pathId"] = data["pathId"]

    async def window(scope, **extra):
        value = await service.edit(principal, "window", dict(scope, **extra), check)
        current(value.get("available"))
        return value

    initial = await window(source)
    current(initial["window"] == data["window"])
    actor = await service.owner(principal)
    access = service.access(principal)
    settings = service.recommendations(principal, actor)
    current(access["enabled"] and settings["enabled"])
    profile = service.profile(principal, actor)
    from learner_settings import KIND
    revisions = {"access":access["revision"], "recommendations":settings["revision"],
                 "choices":profile["revision"]}

    async def guard():
        check()
        current(all(service.vault.revision(principal.subject, KIND, k) == v for k,v in revisions.items()))

    await guard()
    current((await window(source))["window"] == data["window"])
    if classroom:
        match = await classroom_sources(service, principal, recipient, data["scene"], data["version"], guard)
        if not match:
            await guard()
            return dict(paths=[], reason="unlinked")
        workspace, lesson_books, lesson_stamp = match
    else:
        workspace = recipient.reference.id
    work = NativePointer.from_payload(dict(reference=dict(engine="tutor",kind="workspace",id=workspace),
                                          workspace=None))
    proof = await service.app.state.material_resolution.context(principal, work, {})
    key = digest(["objective", principal.subject, proof["resolvedWorkspace"]])
    assignments = profile["assignments"]
    own = None if classroom else assignments.get(path_scope(key, data["pathId"]))
    if not classroom and own not in profile["subjects"]:
        return dict(paths=[],reason="subject")

    await guard()
    topics = (await native(service.app, principal, workspace, "mastery-paths/topics/index")).get("topics")
    current(isinstance(topics, list))
    paths = {}
    source_name = None
    seen = set()
    for entry in topics:
        current(isinstance(entry, dict) and label(entry.get("name")) and label(entry.get("path_id")))
        identifier = entry["path_id"]
        current(identifier not in seen)
        seen.add(identifier)
        scoped = path_scope(key, identifier)
        if scoped in access["paused"]:
            continue
        if identifier == data.get("pathId"):
            source_name = entry["name"][:120]
        subject = assignments.get(scoped)
        if classroom or (subject != own and subject in profile["subjects"]):
            paths[identifier] = dict(id=identifier, name=entry["name"][:120])
            if not classroom:
                paths[identifier]["subject"] = profile["subjects"][subject]["name"]
    result = dict(paths=list(paths.values()))
    if not classroom:
        result["subject"] = profile["subjects"][own]["name"]
        result["sourcePath"] = source_name
    await guard()
    if "peer" not in data:
        return result

    peer = data["peer"]
    current(peer in paths)
    target = {"recipient":work.to_payload(), "pathId":peer}
    target_window = await window(target)
    scope = [data["window"], peer, target_window["window"], source_name, paths[peer]]
    detail = await topic(service.app, principal, workspace, peer)
    await guard()
    progress = await native(service.app, principal, workspace, "mastery-paths/progress/" + segment(peer))
    current(progress.get("book_id") == peer and progress.get("version") == detail["path_revision"])
    goals = points(progress)
    await guard()
    if classroom:
        books = await assigned_books(service.app,principal,workspace,detail.get("sources"),goals.values())
        await guard()
        goals = {k:g for k,g in goals.items() if lesson_books.intersection(books.get(k, {}))}
        # The client can finish reading local history before the final
        # authorization and grade checks. Bind that lower bound to the choice.
        result["since"] = max(initial["since"],target_window["since"])
        scope.append(result["since"])
        scope.extend([lesson_stamp, data["scene"], data["version"],
                      {k:books[k] for k in goals}])
    result["goals"] = [dict(id=k, name=p["name"][:160]) for k,p in goals.items()]
    # The prompt to choose a goal and the result must refer to the same
    # authorized sources. Grades can change, so always read those afresh.
    result["scope"] = digest([scope, result["goals"]])
    if "point" in data:
        current(result["scope"] == data["scope"])
        point = data["point"]
        current(point in goals)
        if classroom:
            since = result["since"]
            result.update(now=initial["now"],
                          books=[book.title for k,book in books[point].items() if k in lesson_books],
                          additional=bool(lesson_books.difference(books[point])))
            projection = admitted(progress, session_limits(principal, proof["resolvedWorkspace"], access, settings), point)
            current(projection is not None)
            result.update(later_baseline(projection[0],point,since,initial["now"],
                                         path_scope(key,peer), settings["hidden"], books=books[point]))
        else:
            review = await window(target, objective=point, methods=True)
            current(review["window"] == target_window["window"] and isinstance(review["methods"], list))
            result["methods"] = [{k:v for k,v in row.items() if k != "token"}
                                 for row in review["methods"] if not row["excluded"]]
    await guard()
    current((await window(target))["window"] == target_window["window"])
    current((await window(source))["window"] == data["window"])
    if classroom:
        current(await classroom_sources(service,principal,recipient,data["scene"],data["version"],guard) == match)
        latest = await topic(service.app, principal, workspace, peer)
        current(latest["path_revision"] == detail["path_revision"])
        await guard()
        current(await assigned_books(service.app, principal, workspace, latest.get("sources"),
                                     goals.values()) == {k:books[k] for k in goals})
    await guard()
    return result
