"""Assemble an editable, source-only Classroom lesson without running a research agent."""
from html import escape
import re
from time import time

import httpx
from fastapi import HTTPException

from source_turn import refuse
from study_evidence import require


def label(value):
    # Native quiz fields render Markdown. Keep source markup literal.
    return re.sub(r"([!#*+\-./:<>@\[\]\\^`_{|}~$])", r"\\\1", value)


def prepare(sections, options, citation):
    """Use only the original words, including distractors. Never ask an AI grader."""
    slides, questions = [], []
    for number, item in enumerate(sections, 1):
        excerpt, gap = item["excerpt"], item["gap"]
        alternatives = []
        for word in re.findall(r"[^\W_]+", excerpt, re.UNICODE):
            if (word.casefold() not in gap.casefold() and len(word) > 1
                    and word.casefold() not in [w.casefold() for w in alternatives]):
                alternatives.append(word)
                if len(alternatives) == 3:
                    break
        if not alternatives:
            refuse()
        correct = (item["start"] + number) % (1 + len(alternatives))
        alternatives.insert(correct, gap)
        paired = isinstance(citation, tuple)
        origin = citation[number-1] if paired else citation
        edition = options["items"][number-1] if paired else options
        prefix = f"Source {number} · " if paired else ""
        source = (f"{prefix}Unit {origin['page']} · Character {item['start']+1} · "
                  f"Edition {edition['sha256'][:12]}")
        questions.append(dict(id=f"recall-{number}", type="single",
            question=label(excerpt.replace(gap, "▢")), hasAnswer=True,
            options=[dict(label=label(term), value=chr(65+i)) for i,term in enumerate(alternatives)],
            answer=[chr(65+correct)], analysis=label(excerpt+" — "+source)))
        elements = []
        def block(key, text, top, height, size, color):
            elements.append(dict(id=f"{key}-{number}", type="text", left=72, top=top,
                width=856, height=height, rotate=0, defaultFontName="Arial", defaultColor=color,
                content=f'<p><span style="font-size:{size}px">{escape(text)}</span></p>'))
        heading = "PAIRED READING" if paired else "PASSAGE STUDY"
        block("heading", f"{heading}  /  {number:02}", 58, 42, 18, "#3157a1")
        block("passage", excerpt, 130, 320, 24 if len(excerpt)>160 else 32, "#15243c")
        block("citation", source, 475, 45, 17, "#415671")
        slides.append(dict(type="slide",canvas=dict(id=f"slide-{number}",viewportSize=1000,
            viewportRatio=0.5625, elements=elements, background=dict(type="solid",color="#f5f7fb"),
            theme=dict(backgroundColor="#f5f7fb",themeColors=["#3157a1","#415671","#15243c"],
                       fontName="Arial",fontColor="#15243c"))))
    return [*slides, dict(type="quiz", questions=questions)]


async def save_lesson(service, principal, answer, options, citation, current, snapshot, selection):
    if answer.get("unsupported"):
        return {"answer":answer}
    contents = prepare(answer["sections"], options, citation)
    if isinstance(citation, tuple):
        name = f"Paired reading · Units {citation[0]['page']} and {citation[1]['page']}"
        description = "\n".join(f"Source {i} · Edition {row['sha256']} · Passage {hit['citationId']}"
                                for i, (row, hit) in enumerate(zip(options["items"], citation), 1))
    else:
        name = f"Passage study · Unit {citation['page']} · {options['sha256'][:8]}"
        description = f"Edition {options['sha256']} · Passage {citation['citationId']}"
    original = options["recipient"]["reference"]["id"]
    async with service.resolver.classroom_client(principal) as client:
        async def get(url):
            response = await client.get(url)
            require(response.status_code == 200)
            return response.json()

        existing = {row["id"] for row in (await get("/api/stages"))["stages"]}
        await current()
        try:
            created = await client.post("/api/stages",json=dict(name=name,description=description))
            require(created.status_code in (200,201))
            stage_id = created.json()["stage"]["id"]
            require(re.fullmatch(r"stage-[A-Za-z0-9_-]+",stage_id)
                    and stage_id != original and stage_id not in existing)
            url = "/api/stages/"+stage_id
            draft = await get(url)
            stage = draft["stage"]
            require(stage["id"] == stage_id and stage["name"] == name
                    and stage.get("description") == description and draft["scenes"] == []
                    and not draft["outline"]["generationComplete"] and not draft["outline"]["outlines"])
            now = int(time()*1000)
            scenes = [dict(id=f"{stage_id}-{i}",stageId=stage_id,order=i,actions=[],
                        createdAt=now,updatedAt=now,type=content["type"],content=content,
                        title="Recall" if content["type"]=="quiz" else f"Passage {i+1}")
                      for i,content in enumerate(contents)]
            document = dict(draft,stage=dict(stage,agentIds=[]),scenes=scenes,
                            outline=dict(draft["outline"],generationComplete=True,updatedAt=now))
            require(await get(url) == draft)
            await current()
            result = await client.put(url,json=document)
            require(result.status_code in (200,204))
            saved = await get(url)
            require(saved["stage"]["id"] == stage_id and saved["stage"].get("description") == description
                    and saved["scenes"] == scenes
                    and saved["outline"]["generationComplete"] and not saved["stage"].get("agentIds"))
            await current()
            from study_citations import save_lesson_sources
            spans = [(section["start"] - (citation[i] if isinstance(citation, tuple) else citation)["start"],
                      len(section["excerpt"])) for i, section in enumerate(answer["sections"])]
            save_lesson_sources(service, principal, saved, snapshot, selection, options, spans,
                                answer.get("relation"))
            return {"lessonId":stage_id}
        except (HTTPException,httpx.HTTPError,ValueError,TypeError,KeyError,AttributeError):
            # Neither replay a potentially committed write nor remove learner work.
            raise HTTPException(409,"Check Classroom for a new draft before retrying. Your original lesson was preserved.") from None
