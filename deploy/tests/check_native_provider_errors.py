"""Real bridge error -> original native SDK -> native agent classifier. Synthetic only."""
import json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'services/gateway'),str(ROOT/'services/gateway/tests'),str(ROOT/'packages/contracts/python')]
sys.path.insert(0,str(ROOT/'deploy'))
from native_rollout import API_IMAGE
from test_connections import BridgeTests
fixture=BridgeTests();fixture.setUp()
try:
 vault=fixture.app.state.connection_vault;record=vault.get(fixture.owner,'chatgpt',fixture.account)
 vault.put(fixture.owner,'chatgpt',fixture.account,{**record,'access_token':None},record['revision'])
 reply=fixture.infer(True);assert reply.status_code==401
 body=reply.json();assert body['error']['status_code']==401
finally:fixture.doCleanups()
code=r"""
import asyncio,json,sys
from types import SimpleNamespace
import httpx
from openai import AsyncOpenAI
from deeptutor.services.llm.provider_core.openai_compat_provider import OpenAICompatProvider
from deeptutor.services.llm.exceptions import LLMProviderTransportError,LLMProviderError
from deeptutor.runtime.agentic.client import _ProviderOpenAIStream
body=json.load(sys.stdin)
async def check(payload,status,transient):
 provider=OpenAICompatProvider(api_key='synthetic-key',api_base='http://synthetic.invalid/v1',wire_api='responses')
 await provider._client.close()
 provider._client=AsyncOpenAI(api_key='synthetic-key',base_url='http://synthetic.invalid/v1',max_retries=0,http_client=httpx.AsyncClient(transport=httpx.MockTransport(lambda request:httpx.Response(status,json=payload))))
 try:
  response=await provider.chat_stream(messages=[{'role':'user','content':'Synthetic boundary check.'}],model='synthetic-model')
  assert response.finish_reason=='error'
  try:_ProviderOpenAIStream._raise_for_error_response(SimpleNamespace(_provider=provider,_emitted_content=False),response)
  except LLMProviderTransportError:assert transient
  except LLMProviderError:assert not transient
  else:raise AssertionError('Error reported as model completion')
 finally:await provider.aclose()
async def main():
 old={'error':{'message':'The provider connection ended.','code':'disconnected','type':'provider_error'}}
 await check(old,401,True)
 await check(body,401,False)
 await check({'error':{'message':'ChatGPT renewal is temporarily unavailable.','code':'temporarily_unavailable','status_code':503}},503,True)
 print('PASS real bridge 401 through original native SDK/agent: old error reproduces false transport; corrected 401 is permanent; real 503 remains retryable; no model contacted')
asyncio.run(main())
"""
result=subprocess.run(['docker','run','--rm','--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges:true','--tmpfs','/tmp:rw,noexec,nosuid,size=32m','--tmpfs','/app/data:rw,noexec,nosuid,size=32m,mode=1777','-i','--entrypoint','python',API_IMAGE,'-B','-c',code],input=json.dumps(body).encode(),capture_output=True,timeout=60)
if result.returncode:
 print(result.stderr.decode(errors='replace')[-2500:]);raise SystemExit(result.returncode)
print(result.stdout.decode().strip())
