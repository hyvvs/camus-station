"""Run inside the disposable Tutor API only. No account data or external services."""
import asyncio
import hashlib
import json
import time
from pathlib import Path
import sys

from deeptutor.services.generation_http import GenerationProviderError
from deeptutor.services.imagegen.adapters.openai_compat import OpenAICompatImagegenAdapter
from deeptutor.services.imagegen.config import ImagegenConfig
from deeptutor.services.search.providers.searxng import SearxngProvider
from deeptutor.services.videogen.adapters.async_task import AsyncTaskVideogenAdapter
from deeptutor.services.videogen.config import VideogenConfig
from deeptutor.services.voice.adapters.openai_compat import OpenAICompatTTSAdapter, OpenAICompatSTTAdapter
from deeptutor.services.voice.base import VoiceProviderHTTPError
from deeptutor.services.voice.config import TTSConfig, STTConfig
from requests.exceptions import HTTPError
from deeptutor.tools.rag_tool import rag_search


async def check_render_recovery(text, options):
    adapter = AsyncTaskVideogenAdapter()
    config = VideogenConfig(model='seedance', poll_interval=.1, poll_timeout=8, **options)
    for status in ('failed', 'cancelled'):
        try:
            await adapter.generate(text + ' TEST_' + status.upper(), config)
        except GenerationProviderError as exc:
            assert f'local-{status} {status}:' in str(exc)
        else:
            raise AssertionError('A failed job must not produce an artifact')

    pending = text + ' TEST_PENDING'
    budget = VideogenConfig(model='seedance', poll_interval=.1, poll_timeout=1, **options)
    try:
        await asyncio.wait_for(adapter.generate(pending, budget), timeout=5)
    except GenerationProviderError as exc:
        assert 'local-pending timed out' in str(exc)
    else:
        raise AssertionError('Polling did not stop at the provider budget')

    polling = asyncio.Event()

    async def progress(message):
        if 'status: running' in message:
            polling.set()

    job = asyncio.create_task(adapter.generate(pending, config, progress=progress))
    try:
        await asyncio.wait_for(polling.wait(), timeout=6)
    finally:
        job.cancel()
        result, = await asyncio.gather(job, return_exceptions=True)
    assert isinstance(result, asyncio.CancelledError)
    payload, kind = await adapter.generate(text, config)
    assert payload == b'camus-test-video-result' and kind == 'video/mp4'
    print('PASS native video failure, provider cancellation, timeout, local stop and fresh submit', flush=True)


async def expect_denial(operation, kind=VoiceProviderHTTPError):
    try:
        await operation
    except kind as exc:
        if isinstance(exc, VoiceProviderHTTPError):
            assert exc.status_code == 401
        else:
            assert "HTTP 401" in str(exc)
    else:
        raise AssertionError("Rejected media request appeared successful")


async def run(digest,edition,keys):
    root = Path('/app/data/knowledge_bases')
    for kb in ('optics', 'recovery'):
        path = root / kb / 'raw' / 'observations.pdf'
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
        for query, index in [('Saffron beacon code', 1), ('Indigo beacon reference', 0)]:
            answer = await rag_search(query, kb, kb_base_dir=str(root), provider='llamaindex', top_k=1)
            assert len(answer['sources']) == 1
            hit = answer['sources'][0]
            assert hit['source_digest'] == digest and hit['document_key'] == path.name
            assert hit['page_index'] == index and query.split()[0] in hit['evidence_text']
    print('PASS both exact uploads, primary and recovered indexes, independent top-one page ranking',flush=True)
    path = root / 'register' / 'raw' / 'observations.pdf'
    assert hashlib.sha256(path.read_bytes()).hexdigest() == edition
    assert [row['number'] for row in keys] == [3, 750, 1498]
    for row in keys:
        start = time.monotonic()
        result = await rag_search(row['term']+' beacon reference', 'register', kb_base_dir=str(root),
                                  provider='llamaindex', top_k=1)
        [hit] = result['sources']
        assert hit['source_digest'] == edition and hit['document_key'] == path.name
        assert hit['page_index'] == row['number']-1 and row['value'] in hit['evidence_text']
        print('PASS 1500-page register, first hit page', row['number'], 'in', round(1000*(time.monotonic()-start)), 'ms')
    endpoint = 'http://model-fixture:9001'
    options = dict(base_url=endpoint+'/v1', api_key='synthetic-fixture-key')
    voice = OpenAICompatTTSAdapter()
    tts = TTSConfig(model='tts-1', voice='alloy', response_format='wav', **options)
    await expect_denial(voice.synthesize('Saffron beacon TEST_DENIED', tts))
    audio, kind = await voice.synthesize('Saffron beacon', tts)
    assert kind.startswith('audio/') and audio[:4] == b'RIFF'
    transcriber = OpenAICompatSTTAdapter()
    stt = STTConfig(model='whisper-1', **options)
    marked = audio[:44] + b'TEST_DENIED' + audio[55:]
    await expect_denial(transcriber.transcribe(marked, stt, filename='sample.wav', content_type=kind))
    text = await transcriber.transcribe(audio, stt, filename='sample.wav', content_type=kind)
    assert text == 'Saffron beacon'
    print('PASS native speech synthesis bytes and multipart transcription',flush=True)
    search = SearxngProvider()
    try:
        search.search('offline optics', base_url=endpoint, timeout=5)
    except HTTPError as exc:
        assert exc.response.status_code == 503 and 'fixture-private' not in str(exc)
    else:
        raise AssertionError("Failed search appeared successful")
    results = search.search('optics', base_url=endpoint, timeout=5)
    assert len(results.citations) == 1 and results.search_results[0].snippet == text
    assert results.search_results[0].url == 'https://example.test/optics'
    print('PASS native SearXNG query and result with citation',flush=True)
    images = OpenAICompatImagegenAdapter()
    image = ImagegenConfig(model='gpt-image-1', **options)
    await expect_denial(images.generate(text+' TEST_DENIED', image), GenerationProviderError)
    [(png, kind)] = await images.generate(text, image)
    assert png.startswith(b'\x89PNG') and kind == 'image/png'
    print('PASS speech, transcription, search and image after rejection on the same adapters',flush=True)
    await check_render_recovery(text, options)


if __name__ == '__main__':
    asyncio.run(run(sys.argv[1],sys.argv[2],json.loads(sys.argv[3])))
