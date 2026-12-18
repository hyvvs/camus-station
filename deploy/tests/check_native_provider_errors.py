"""Exercise both engine routes and the original native SDK with synthetic providers only."""
import json
from pathlib import Path
import subprocess
import sys

import httpx

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / folder) for folder in (
    'deploy', 'services/gateway', 'services/gateway/tests', 'packages/contracts/python',
)]
from native_rollout import API_IMAGE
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


def chatgpt_cases(fixture):
    service = fixture.app.state.chatgpt
    handle = fixture.bridge.capability(fixture.owner, fixture.account, 'chatgpt', 'classroom')

    def classroom():
        return fixture.shell.post('/internal/providers/v1/responses', json={
            'model': 'account-model', 'input': 'Synthetic fixture', 'stream': True,
        }, headers={'Authorization': 'Bearer ' + handle})

    for status in REJECTIONS:
        service.transport = httpx.MockTransport(
            lambda req: fixture.upstream(req) if req.method == 'GET' else reject(status)(req)
        )
        expected = status if status < 500 else 503
        with fixture.assertLogs('provider_bridge', level='WARNING') as logs:
            payload = error_payload(fixture.infer(True), expected)
            assert error_payload(classroom(), expected) == payload
        assert PRIVATE not in ''.join(logs.output)
        yield payload, expected
    for status in ('timeout', 'offline'):
        service.transport = httpx.MockTransport(
            lambda req: fixture.upstream(req) if req.method == 'GET' else reject(status)(req)
        )
        payload = error_payload(fixture.infer(True), 503)
        assert payload['error']['code'] == 'provider_unavailable'
        assert error_payload(classroom(), 503) == payload
        yield payload, 503
    service.transport = httpx.MockTransport(fixture.upstream)
    assert fixture.infer().status_code == classroom().status_code == 200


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
        for engine, route in (('tutor', 'chat/completions'), ('classroom', 'responses')):
            handle = fixture.bridge.capability(fixture.owner, stored['id'], 'provider', engine)

            def send():
                return fixture.shell.post('/internal/providers/v1/' + route,
                    json={'model': 'study', 'input': 'synthetic'},
                    headers={'Authorization': 'Bearer ' + handle})

            for status in (*REJECTIONS, 'timeout', 'offline'):
                fixture.bridge.transport = httpx.MockTransport(reject(status))
                expected = 503 if isinstance(status, str) else (status if status < 500 else 502)
                payload = error_payload(send(), expected)
                code = 'provider_unavailable' if expected == 503 else 'provider_rejected'
                assert payload['error']['code'] == code
                assert not fixture.bridge.active.get(fixture.owner)
                yield payload, expected
            fixture.bridge.transport = httpx.MockTransport(lambda req: httpx.Response(200, json={'ok': True}))
            assert send().json() == {'ok': True}
            assert not fixture.bridge.active.get(fixture.owner)
            assert vault.get(fixture.owner, 'provider', stored['id'])['revision'] == stored['revision']


fixture = BridgeTests()
fixture.setUp()
try:
    # Feed each distinct sanitized error to the native classifier once.
    cases = [*chatgpt_cases(fixture), *relay_cases(fixture)]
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

body, failures = json.load(sys.stdin)


async def check(payload, status, transient):
    base = 'http://synthetic.invalid/v1'
    provider = OpenAICompatProvider(api_key='synthetic-key', api_base=base, wire_api='responses')
    await provider._client.close()
    transport = httpx.MockTransport(lambda request: httpx.Response(status, json=payload))
    provider._client = AsyncOpenAI(
        api_key='synthetic-key', base_url=base, max_retries=0,
        http_client=httpx.AsyncClient(transport=transport),
    )
    try:
        response = await provider.chat_stream(
            messages=[{'role': 'user', 'content': 'Synthetic boundary check.'}], model='synthetic-model',
        )
        assert response.finish_reason == 'error'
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


async def main():
    old = {'error': {'message': 'The provider connection ended.', 'code': 'disconnected', 'type': 'provider_error'}}
    await check(old, 401, True)
    await check(body, 401, False)
    for payload, status in failures:
        await check(payload, status, status in (429, 502, 503))
    print("PASS 14 cases each for ChatGPT, API, OpenRouter and local connections on both routes, redaction, retry rules and recovery")
    await check({'error': {
        'message': 'ChatGPT renewal is temporarily unavailable.',
        'code': 'temporarily_unavailable', 'status_code': 503,
    }}, 503, True)
    print('PASS native SDK/agent: old error reproduces false transport, disconnected 401 permanent, 503 retryable, no model contacted')


asyncio.run(main())
"""
result = subprocess.run([
    'docker', 'run', '--rm', '--label', 'com.docker.compose.project=camus-provider-fixture',
    '--pull=never', '--network=none', '--read-only', '--cap-drop=ALL',
    '--security-opt=no-new-privileges:true', '--tmpfs', '/tmp:rw,noexec,nosuid,size=32m',
    '--tmpfs', '/app/data:rw,noexec,nosuid,size=32m,mode=1777', '-i', '--entrypoint', 'python',
    API_IMAGE, '-B', '-c', code,
], input=json.dumps([body, failures]).encode(), capture_output=True, timeout=60)
if result.returncode:
    print(result.stderr.decode(errors='replace')[-2500:])
    raise SystemExit(result.returncode)
print(result.stdout.decode().strip())
