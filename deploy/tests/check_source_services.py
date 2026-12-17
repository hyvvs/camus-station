"""Run inside the disposable Tutor API only. No account data or external services."""
import asyncio
import hashlib
import json
import time
from pathlib import Path
import sys

from deeptutor.services.imagegen.adapters.openai_compat import OpenAICompatImagegenAdapter
from deeptutor.services.imagegen.config import ImagegenConfig
from deeptutor.services.search.providers.searxng import SearxngProvider
from deeptutor.services.videogen.adapters.async_task import AsyncTaskVideogenAdapter
from deeptutor.services.videogen.config import VideogenConfig
from deeptutor.services.voice.adapters.openai_compat import OpenAICompatTTSAdapter, OpenAICompatSTTAdapter
from deeptutor.services.voice.config import TTSConfig, STTConfig
from deeptutor.tools.rag_tool import rag_search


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
    audio, kind = await OpenAICompatTTSAdapter().synthesize(
        'Saffron beacon', TTSConfig(model='tts-1', voice='alloy', response_format='wav', **options))
    assert kind.startswith('audio/') and audio[:4] == b'RIFF'
    text = await OpenAICompatSTTAdapter().transcribe(
        audio, STTConfig(model='whisper-1', **options), filename='sample.wav', content_type=kind)
    assert text == 'Saffron beacon'
    print('PASS native speech synthesis bytes and multipart transcription',flush=True)
    results = SearxngProvider().search('optics', base_url=endpoint, timeout=5)
    assert len(results.citations) == 1 and results.search_results[0].snippet == text
    assert results.search_results[0].url == 'https://example.test/optics'
    print('PASS native SearXNG query and result with citation',flush=True)
    [(png, kind)] = await OpenAICompatImagegenAdapter().generate(text, ImagegenConfig(model='gpt-image-1', **options))
    assert png.startswith(b'\x89PNG') and kind == 'image/png'
    payload, kind = await AsyncTaskVideogenAdapter().generate(
        text, VideogenConfig(model='seedance', poll_interval=.1, poll_timeout=8, **options))
    assert payload == b'camus-test-video-result' and kind == 'video/mp4'
    print('PASS native image bytes and video submit, poll and result transport',flush=True)


if __name__ == '__main__':
    asyncio.run(run(sys.argv[1],sys.argv[2],json.loads(sys.argv[3])))
