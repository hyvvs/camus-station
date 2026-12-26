"""Only invoked inside the isolated no-egress Camus acceptance project."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import wave

from deeptutor.reading.catalog_store import ReadingCatalogStore
from deeptutor.reading.ingestion import ReadingIngestionService
from deeptutor.reading.store import ReadingStore


async def seed():
    if os.environ.get("CAMUS_RECORDING_FIXTURE") != "isolated-library":
        raise RuntimeError("Use the disposable runtime check")
    store = ReadingStore()

    async def transcript(data, **options):
        assert data and options["content_type"] == "audio/mpeg"
        return [SimpleNamespace(timed=True, start_seconds=at, end_seconds=at+2, text=words)
                for at, words in [(0, "Opening remarks"), (73, "Refraction through a lens")]]

    service = ReadingIngestionService(store, ReadingCatalogStore(store.root), transcriber=transcript)
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "Lens seminar.wav"
        with wave.open(str(path), "wb") as track:
            track.setparams((1, 2, 8000, 0, "NONE", ""))
            track.writeframes(bytes(8000*2*96))
        raw = path.read_bytes()
        from deeptutor.reading.ingestion import content_hash
        assert not store.exists(content_hash(raw))
        record = await service.queue_media(path)
        key = record.material_id
        await service.process_media(key)
        assert store.manifest(key).extractor == "configured-stt"
        assert store.raw_path(key).read_bytes() == raw
        from deeptutor.services.session import get_session_store
        chat = await get_session_store().create_session(title="Source range fixture")
        print(json.dumps({"material": key, "sha": hashlib.sha256(raw).hexdigest(), "chat": chat["id"]}))


asyncio.run(seed())
