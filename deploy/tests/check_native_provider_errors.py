"""Exercise both engine routes and the original native SDK with synthetic providers only."""
from contextlib import nullcontext
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

import httpx

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / folder) for folder in (
    'deploy', 'services/gateway', 'services/gateway/tests', 'packages/contracts/python',
)]
from provider_test_image import isolated_python
from test_connections import BridgeTests

REJECTIONS = (400, 401, 403, 404, 409, 413, 422, 429, 500, 502, 503, 504)
PRIVATE = 'synthetic-private'


def reject(status):
    def handle(request):
        if status == 'timeout':
            raise httpx.ReadTimeout(PRIVATE, request=request)
        if status == 'offline':
            raise httpx.ConnectError(PRIVATE, request=request)
        return httpx.Response(status, json={'error': {
            key: PRIVATE + '-' + key for key in ('code', 'param', 'message', 'type')
        }})
    return handle


def error_payload(result, expected):
    assert result.status_code == expected, (expected, result.status_code)
    assert result.json()['error']['status_code'] == expected
    assert PRIVATE not in result.text
    return result.json()


ROUTES = tuple(product(('tutor', 'classroom'), ('responses', 'chat/completions')))


def send(fixture, handle, route, model, *, stream=False):
    body = {'model': model, 'stream': stream}
    if route == 'responses':
        body['input'] = 'Synthetic fixture'
    else:
        body['messages'] = [{'role': 'user', 'content': 'Synthetic fixture'}]
    return fixture.shell.post('/internal/providers/v1/' + route, json=body,
                              headers={'Authorization': 'Bearer ' + handle})


def failure(fixture, engine, route, handle, model, status, *, shared):
    attempts = []

    def respond(request):
        if shared and request.method == 'GET':
            return fixture.upstream(request)
        attempts.append(request.method)
        return reject(status)(request)

    transport = httpx.MockTransport(respond)
    unavailable = isinstance(status, str)
    if shared:
        fixture.app.state.chatgpt.transport = transport
        expected = 503 if unavailable or status >= 500 else status
    else:
        fixture.bridge.transport = transport
        expected = 503 if unavailable else (status if status < 500 else 502)
    result = send(fixture, handle, route, model, stream=shared)
    assert attempts == ['POST'], (engine, route, status, len(attempts))
    assert not fixture.bridge.active.get(fixture.owner)
    return error_payload(result, expected), expected


def chatgpt_cases(fixture):
    service = fixture.app.state.chatgpt
    handles = {engine: fixture.bridge.capability(fixture.owner, fixture.account, 'chatgpt', engine)
               for engine in ('tutor', 'classroom')}
    for status in (*REJECTIONS, 'timeout', 'offline'):
        results = []
        capture = fixture.assertLogs('provider_bridge', level='WARNING') if status in REJECTIONS else nullcontext()
        with capture as logs:
            for engine, route in ROUTES:
                results.append(failure(fixture, engine, route, handles[engine],
                                       'account-model', status, shared=True))
        assert all(result == results[0] for result in results)
        if logs:
            assert PRIVATE not in ''.join(logs.output)
        else:
            assert results[0][0]['error']['code'] == 'provider_unavailable'
        yield from results
    service.transport = httpx.MockTransport(fixture.upstream)
    for engine, route in ROUTES:
        result = send(fixture, handles[engine], route, 'account-model')
        assert result.status_code == 200
        assert not fixture.bridge.active.get(fixture.owner)


def relay_cases(fixture):
    for kind, endpoint in (
        ('openai-compatible', 'https://provider.example/v1'),
        ('openrouter', 'https://router.example/api/v1'),
        ('ollama', 'http://localhost:11434/v1'),
    ):
        profile = {'kind': kind, 'endpoint': endpoint, 'models': ['study'], 'capabilities': ['chat']}
        if kind != 'ollama':
            profile['apiKey'] = PRIVATE
        vault = fixture.app.state.connection_vault
        stored = vault.put(fixture.owner, 'provider', 'test-' + kind, profile, 0)
        for engine, route in ROUTES:
            handle = fixture.bridge.capability(fixture.owner, stored['id'], 'provider', engine)

            for status in (*REJECTIONS, 'timeout', 'offline'):
                payload, expected = failure(fixture, engine, route, handle, 'study', status, shared=False)
                code = 'provider_unavailable' if expected == 503 else 'provider_rejected'
                assert payload['error']['code'] == code
                assert not fixture.bridge.active.get(fixture.owner)
                yield payload, expected
            fixture.bridge.transport = httpx.MockTransport(lambda req: httpx.Response(200, json={'ok': True}))
            assert send(fixture, handle, route, 'study').json() == {'ok': True}
            assert not fixture.bridge.active.get(fixture.owner)
            assert vault.get(fixture.owner, 'provider', stored['id'])['revision'] == stored['revision']


fixture = BridgeTests()
fixture.setUp()
try:
    # Feed each distinct sanitized error to the native classifier once.
    cases = [*chatgpt_cases(fixture), *relay_cases(fixture)]
    assert len(cases) == 224
    # Replay the gateway's actual SSE bytes for an error after headers and a text delta.
    interrupted = []
    for terminal in ([], [{'type': 'response.completed', 'response': {
            'status': 'failed', 'error': {'code': 'insufficient_quota', 'message': PRIVATE}}}]):
        fixture.events = [{'type': 'response.output_text.delta', 'delta': 'Partial'}] + terminal
        raw = send(fixture, fixture.key, 'responses', 'account-model', stream=True)
        assert raw.status_code == 200 and PRIVATE not in raw.text and 'response.completed' not in raw.text
        interrupted.append(raw.text)
    failures = [json.loads(value) for value in dict.fromkeys(map(json.dumps, cases))]
    vault = fixture.app.state.connection_vault
    record = vault.get(fixture.owner, 'chatgpt', fixture.account)
    vault.put(fixture.owner, 'chatgpt', fixture.account, {**record, 'access_token': None}, record['revision'])
    body = error_payload(fixture.infer(True), 401)
finally:
    fixture.doCleanups()

code = r"""
import asyncio
import json
import sys
from types import SimpleNamespace
import httpx
from openai import AsyncOpenAI
from deeptutor.services.llm.provider_core.openai_compat_provider import OpenAICompatProvider
from deeptutor.services.llm.exceptions import LLMProviderTransportError, LLMProviderError
from deeptutor.runtime.agentic.client import _ProviderOpenAIStream

body, failures, interrupted = json.load(sys.stdin)


async def check(payload, status, transient, *, sse=False):
    base = 'http://synthetic.invalid/v1'
    provider = OpenAICompatProvider(api_key='synthetic-key', api_base=base, wire_api='responses')
    await provider._client.close()
    def respond(request):
        if sse:
            return httpx.Response(200, headers={'Content-Type': 'text/event-stream'}, text=payload)
        return httpx.Response(status, json=payload)

    transport = httpx.MockTransport(respond)
    provider._client = AsyncOpenAI(
        api_key='synthetic-key', base_url=base, max_retries=0,
        http_client=httpx.AsyncClient(transport=transport),
    )
    try:
        response = await provider.chat_stream(
            messages=[{'role': 'user', 'content': 'Synthetic boundary check.'}], model='synthetic-model',
        )
        assert response.finish_reason == 'error'
        if sse:
            return
        stream = SimpleNamespace(_provider=provider, _emitted_content=False)
        try:
            _ProviderOpenAIStream._raise_for_error_response(stream, response)
        except LLMProviderTransportError:
            assert transient, (status, 'unexpected retry')
        except LLMProviderError:
            assert not transient, (status, 'missing retry')
        else:
            raise AssertionError('Error reported as model completion')
    finally:
        await provider.aclose()


async def check_probe():
    base = 'http://synthetic.invalid/v1'
    url = base + '/responses'
    model = 'gpt-6.2-sol'
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json={
            'id': 'resp_test', 'object': 'response', 'status': 'completed', 'model': model,
            'output': [{'id': 'msg_test', 'type': 'message', 'role': 'assistant',
                        'content': [{'type': 'output_text', 'text': 'OK', 'annotations': []}]}],
        })

    def wrap(handler):
        return SingleChatProbe(httpx.MockTransport(handler), url=url, model=model)

    probe = wrap(respond)
    assert not probe.verified('OK')  # No match without an observed request.
    provider = OpenAICompatProvider(api_key='synthetic-key', api_base=base, wire_api='responses')
    await provider._client.close()
    provider._client = AsyncOpenAI(
        api_key='synthetic-key', base_url=base, max_retries=0,
        http_client=httpx.AsyncClient(transport=probe, follow_redirects=False, trust_env=False),
    )
    try:
        answer = await provider.chat_with_retry(
            messages=[{'role': 'user', 'content': 'Reply only OK'}], model=model,
            max_tokens=64, retry_delays=[], allow_image_fallback=False,
        )
        assert len(calls) == 1 and probe.verified(answer.content), (probe.attempts, probe.forwarded, probe.status)
        assert not probe.verified('wrong')
        request = calls[0]
        await refused(probe, request)
        assert len(calls) == 1 and not probe.verified('OK')
    finally:
        await provider.aclose()

    payload = json.loads(request.content)
    for extra in ({'model': 'different'}, {'input': 'other'}, {'tools': [{}]},
                  {'previous_response_id': 'other'}, {'instructions': 'history'},
                  {'max_output_tokens': 1024}, {'store': True}, {'stream': True}):
        async with wrap(respond) as blocked:
            await refused(blocked, httpx.Request('POST', url, json={**payload, **extra}))
            assert blocked.forwarded == 0
    async with wrap(respond) as blocked:
        await refused(blocked, httpx.Request('POST', base + '/chat/completions', json=payload))
        assert blocked.forwarded == 0
    assert len(calls) == 1

    def timeout(req):
        raise httpx.ReadTimeout('synthetic', request=req)

    async with wrap(timeout) as failed:
        try:
            await failed.handle_async_request(request)
        except httpx.ReadTimeout:
            pass
        else:
            raise AssertionError('Expected timeout')
        await refused(failed, request)
        assert failed.forwarded == 1 and not failed.verified('OK')
    print('PASS native single-request probe, missing observation, retry, timeout and scope refusals')


async def refused(probe, request):
    try:
        await probe.handle_async_request(request)
    except RuntimeError as error:
        assert 'Probe refused' in str(error)
    else:
        raise AssertionError('Unexpected request forwarded')


async def main():
    await check_probe()
    old = {'error': {'message': 'The provider connection ended.', 'code': 'disconnected', 'type': 'provider_error'}}
    for event_stream in interrupted:
        await check(event_stream, 200, False, sse=True)
    print('PASS native Chat rejects partial and failed streams even after HTTP 200')
    await check(old, 401, True)
    await check(body, 401, False)
    for payload, status in failures:
        await check(payload, status, status in (429, 502, 503))
    print("PASS 224 single-attempt failures: 4 providers x 2 engines x 2 routes x 14 errors, redaction and recovery")
    await check({'error': {
        'message': 'ChatGPT renewal is temporarily unavailable.',
        'code': 'temporarily_unavailable', 'status_code': 503,
    }}, 503, True)
    print('PASS native SDK/agent: old error reproduces false transport, disconnected 401 permanent, 503 retryable, no model contacted')


asyncio.run(main())
"""
result = subprocess.run(
    isolated_python(Path(__file__).with_name('provider_probe.py').read_text(encoding='utf-8') + '\n' + code),
    input=json.dumps([body, failures, interrupted]).encode(),
    capture_output=True, timeout=60,
)
if result.returncode:
    print(result.stderr.decode(errors='replace')[-2500:])
    raise SystemExit(result.returncode)
print(result.stdout.decode().strip())
