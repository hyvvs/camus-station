"""Explicit one-question trials of personal instructions, outside either chat store."""
import asyncio
import json
import secrets
from threading import Lock
from time import monotonic

from fastapi import Depends, HTTPException, Request, Response

from native_settings import fingerprint
from personal_skills import instructions, validate
from source_turn import complete_once, route


def reply(raw):
    try:
        data = json.loads(raw)
        choices = data["choices"]
        if "error" in data or not isinstance(choices, list) or len(choices) != 1:
            raise ValueError
        choice = choices[0]
        msg = choice["message"]
        text = msg["content"]
        if (choice["finish_reason"] != "stop" or msg["role"] != "assistant" or
                msg.get("tool_calls") or msg.get("function_call") or msg.get("refusal") or
                not isinstance(text, str) or not text.strip() or "\0" in text):
            raise ValueError
        text.encode()
        return text.strip()
    except (ValueError, KeyError, TypeError, RecursionError, AttributeError):
        raise HTTPException(422, "Trial stopped. The model must reply once in plain text.") from None


def register_trials(app, library, csrf, current):
    from skill_outputs import register_outputs
    register_outputs(app, library, csrf, current)
    # Only one-use digests in this gateway process. Restarting cancels reviews.
    tickets, lock = {}, Lock()

    @app.post("/gateway/skill-library/trial/{operation}")
    async def trial(operation: str, request: Request, response: Response, principal=Depends(csrf)):
        response.headers["Cache-Control"] = "private, no-store"
        cfg = library.config
        if not cfg.continuous_frontend or operation not in {"review", "run"}:
            raise HTTPException(404, "Not found")
        if (request.query_params or principal.origin != cfg.authority_origin
                or not cfg.local_workspace or principal.owner_id != cfg.local_subject):
            raise HTTPException(403, "Use a personal draft in General.")
        data = await instructions(request)
        token = data.pop("review", None) if operation == "run" else None
        if set(data) != {"engine", "instructions", "question"} or data["engine"] not in ("tutor","classroom"):
            raise HTTPException(400, "Choose Chat or Classroom and a trial question.")
        engine = data["engine"]
        _, _, body, _ = validate(dict(handle="my-trial", description="Trial",
                                     instructions=data["instructions"], destinations=[engine]))
        question = data["question"]
        if (not isinstance(question, str) or not 1 <= len(question.strip()) <= 2000
                or len(question) > 2000 or "\0" in question or any(0xd800 <= ord(c) <= 0xdfff for c in question)):
            raise HTTPException(400, "Enter a question up to 2,000 characters.")
        session = principal.session_hash

        def active():
            if current(request).session_hash != session:
                raise HTTPException(401, "Session changed. Review the trial again.")

        active()
        model = await route(library, principal, engine)
        active()
        digest = fingerprint([principal.owner_id, session, engine, model["stamp"], body, question])
        with lock:
            now = monotonic()
            for key, (_, deadline) in list(tickets.items()):
                if now >= deadline:
                    del tickets[key]
            if operation == "review":
                if len(tickets) >= 128:
                    raise HTTPException(429, "Wait for previous reviews to expire before trying again.")
                token = secrets.token_hex(24)
                tickets[token] = (digest, now+120)
                return dict(provider=model["provider"], model=model["model"], review=token)
            if not isinstance(token, str) or tickets.pop(token, (None,))[0] != digest:
                raise HTTPException(409, "Review this question and model again.")

        async def guard():
            active()
            if await request.is_disconnected() or await route(library, principal, engine) != model:
                raise HTTPException(409, "Trial interrupted. Check the selected model and review again.")
            active()

        messages = [
            {"role":"system","content":"Test the proposed teaching method on this one question. "
             "Use only the supplied text. You have no tools, files, memory or actions. Reply in plain text."},
            {"role":"user","content":json.dumps({"instructions":body,"question":question}, ensure_ascii=False)},
        ]
        # Cancellation is local. A provider may have received the question already.
        task = asyncio.create_task(complete_once(library, principal, engine, model, messages, guard))
        try:
            async with asyncio.timeout(60):
                while not task.done():
                    done, _ = await asyncio.wait({task}, timeout=2)
                    if not done:
                        await guard()
                answer = reply(task.result())
                await guard()
        except TimeoutError:
            raise HTTPException(504, "The trial timed out. Check the model before trying again.") from None
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        active()
        return {"answer":answer}
