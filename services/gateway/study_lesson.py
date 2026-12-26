"""Assemble an editable, source-only Classroom lesson without running a research agent."""
from html import escape
import re
from time import time

import httpx
from fastapi import HTTPException

from source_turn import refuse
from study_evidence import require


def label(value):
    # QuizMathText and the exported quiz show ordinary punctuation verbatim.
    # Preserve the existing escapes for markup, list prefixes, links and math.
    if not re.search(r"[#*+/:<>@\[\]\\^`_{|}~$]|^\s*(?:-|\d+[.)]\s)|\w\.[^\W\d_]", value, re.M):
        return value
    return re.sub(r"([!#*+\-./:<>@\[\]\\^`_{|}~$])", r"\\\1", value)


LINKS = {
    "supports": "Where do the claims agree?",
    "qualifies": "What might limit the earlier claim?",
    "contrasts": "Do the claims conflict under the same conditions?",
    "uncertain": "What would you need to connect the two claims?",
}


def scope_note(row):
    warning = "Partial index" if row["partial"] else "Sample"
    if row.get("omittedBundles") or row.get("omittedNotes") or row.get("unresolvedNotes"):
        warning += " · check missing notes"
    if row["omittedReviews"]:
        warning += " · review candidates omitted"
    return (f"{warning} · {row['searchable']}/{row['last'] - row['first'] + 1} indexed"
            f" · {row['sampled']} sampled · {row['selected']} selected")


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
        sample = options.get("synthesis")
        index = sample[number-1]["source"] if sample else number - 1
        prefix = f"Source {index+1} · " if paired else ""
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
        if sample:
            region = sample[number-1]["section"]
            heading = f"SECTION STUDY  /  {number:02}    ·    Units {region['first']}–{region['last']}"
            if region["review"]:
                heading += "    ·    Check for a revision"
            task = (f"Compare with passage {item['link']+1}   ·   {LINKS[item['relation']]}"
                    if "link" in item else "Which claim should you test against the next passage?")
            if "link" in item and item["relation"] == "uncertain":
                from source_comparison import lesson_link
                task = lesson_link(sample,item["link"],number-1) or task
            from source_comparison import note_pairs
            sources = [str(a+1) for a,b in note_pairs(sample) if b == number-1]
            notes = [str(b+1) for a,b in note_pairs(sample) if a == number-1]
            remote = any(sample[int(n)-1]["hit"]["page"] != sample[number-1]["hit"]["page"]
                         for n in sources+notes)
            note_label = "Source note" if remote else "Footnote"
            if sources:
                task = note_label+" for "+", ".join(sources)+" · How does this limit the claim?"
            elif notes:
                task = "Read with "+note_label.lower()+" "+", ".join(notes)+" · What conditions matter?"
            elif sample[number-1].get("unresolvedNotes"):
                task = "Check the unresolved note in the original before applying this claim."
            block("heading", heading, 36, 36, 18, "#3157a1")
            block("passage", excerpt, 92, 250, 20 if len(excerpt)>160 else 26, "#15243c")
            block("compare", task, 354, 65, 20, "#3157a1")
            block("coverage", scope_note(options["coverage"][index]), 432, 40, 16, "#415671")
            block("citation", source, 480, 45, 17, "#415671")
        else:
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
    if "synthesis" in options:
        rows = options["coverage"]
        name = "Section study · " + ("Two sources" if len(rows) == 2 else
                                     f"Units {rows[0]['first']}–{rows[0]['last']}")
        description = "\n".join(
            f"Source {i} · Units {row['first']}–{row['last']} of {row['total']} · {scope_note(row)}"
            for i, row in enumerate(rows, 1))
        for i, (item, hit) in enumerate(zip(options["items"], citation)):
            source = options["synthesis"][i]["source"] + 1
            description += (f"\nSource {source} · Edition {item['sha256']} · Passage {hit['citationId']}")
    elif isinstance(citation, tuple):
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
