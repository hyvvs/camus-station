"""Interrupt only a disposable worker just before native index publication."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from fastapi import BackgroundTasks, HTTPException

from deeptutor.api.routers import knowledge
from deeptutor.knowledge.indexing_run import IndexingRun, visible_run
from deeptutor.services.rag.embedding_binding import default_selection, get_embedding_config
from deeptutor.tools.rag_tool import rag_search


KB = "recovery"
ROOT = Path("/app/data/knowledge_bases")
SOURCE = ROOT / KB / "raw/observations.pdf"
SELECTION = {"profile_id": "notes-provider", "model_id": "notes-vector"}
INTERRUPTED = 79


def guard(digest):
    if (os.getenv("CAMUS_DISPOSABLE_INDEX") != "source-provider"
            or hashlib.sha256(SOURCE.read_bytes()).hexdigest() != digest
            or default_selection() != SELECTION
            or get_embedding_config(SELECTION).base_url not in {
                "http://model-fixture:9001/v1", "http://model-fixture:9001/v1/embeddings"
            }):
        raise RuntimeError("Only the disposable source-provider fixture is supported")


async def expect_conflict(call):
    try:
        await call
    except HTTPException as error:
        assert error.status_code == 409, error
    else:
        raise AssertionError("Expected indexing conflict")


async def start(tasks, selection=""):
    return await knowledge.reindex_knowledge_base(
        KB, tasks, indexing_llm="", config_fingerprint="", embedding_model=selection
    )


async def work(mode):
    tasks = BackgroundTasks()
    job = await start(tasks, json.dumps(SELECTION) if mode != "resume" else "")
    assert job["task_id"] and not job["noop"]
    if mode == "resume":
        await tasks()
        return

    original = IndexingRun.verify_sources

    def before_publish(run):
        assert run.kb_dir == ROOT / KB
        assert run.data["phase"] == "verifying"
        current = visible_run(ROOT / KB)
        assert current["task_id"] == run.task_id and current["state"] == "running"
        if mode == "interrupt":
            # Simulate losing the child process, including its in-memory state
            # and lease, without modifying the journal or stopping any service.
            os._exit(INTERRUPTED)

        async def cancel():
            await expect_conflict(start(BackgroundTasks()))
            await expect_conflict(knowledge.cancel_indexing_run(KB, current["previous_task_id"]))
            assert not visible_run(ROOT / KB)["cancel_requested"]
            response = await knowledge.cancel_indexing_run(KB, run.task_id)
            assert response["cancel_requested"]
            assert visible_run(ROOT / KB)["cancel_requested"]

        asyncio.run(cancel())
        return original(run)

    # The native pipeline invokes verification in a worker thread. Leave all
    # parsing, storage, embedding, cancellation and publication logic intact.
    with patch.object(IndexingRun, "verify_sources", before_publish):
        await tasks()


async def check_pages(digest):
    guard(digest)
    answer = await rag_search("Saffron beacon code", KB, kb_base_dir=str(ROOT),
                              provider="llamaindex", top_k=1)
    [page] = answer["sources"]
    assert page["page_index"] == 1 and page["source_digest"] == digest
    assert "Saffron" in page["evidence_text"]


async def exercise(digest):
    for mode, expected in (("cancel", "cancelled"), ("interrupt", "interrupted")):
        previous = visible_run(ROOT / KB)
        assert previous["state"] == "completed" and previous["usable_version"]
        for action in (mode, "resume"):
            result = subprocess.run(
                [sys.executable, "-B", __file__, digest, action], timeout=55,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            if result.returncode != (INTERRUPTED if action == "interrupt" else 0):
                raise RuntimeError(f"{action} worker exited {result.returncode}: {result.stdout[-1700:]}")
            current = (await knowledge.get_indexing_run(KB))["run"]
            assert current["previous_task_id"] == previous["task_id"]
            assert current["task_id"] != previous["task_id"]
            assert current["state"] == ("completed" if action == "resume" else expected), (
                action, current["state"], current.get("error")
            )
            if action == "resume":
                assert current["usable_version"] and not current["cancel_requested"]
            # A new reader must resolve the persisted index after each event.
            # A cached retriever could otherwise hide a failed publication.
            subprocess.run([sys.executable, "-B", __file__, digest, "read"],
                           timeout=35, check=True)
            previous = current
        print(f"PASS {expected} reindex preserved the PDF, top page and explicit recovery", flush=True)


if __name__ == "__main__":
    guard(sys.argv[1])
    if len(sys.argv) == 2:
        asyncio.run(exercise(sys.argv[1]))
    elif sys.argv[2] == "read":
        asyncio.run(check_pages(sys.argv[1]))
    else:
        assert sys.argv[2] in ("cancel", "interrupt", "resume")
        asyncio.run(work(sys.argv[2]))
