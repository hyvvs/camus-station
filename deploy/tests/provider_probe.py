"""Bound a short diagnostic at the HTTP transport used by the native Chat SDK.

No connection or credentials are loaded here. Supply the actual transport
explicitly. A successful response alone is insufficient evidence of routing.
"""
import json

import httpx


class SingleChatProbe(httpx.AsyncBaseTransport):
    def __init__(self, transport, *, url, model):
        self.transport = transport
        self.url = httpx.URL(url)
        self.model = model
        self.attempts = self.forwarded = 0
        self.status = None

    def accepts(self, request):
        if request.method != "POST" or request.url != self.url:
            return False
        body = json.loads(request.content)
        if not isinstance(body, dict):
            return False
        # Match the entire synthetic turn, including absence of extra context.
        expected = {
            "model": self.model,
            "input": [{"role": "user", "content": [{"type": "input_text", "text": "Reply only OK"}]}],
            "max_output_tokens": 64,
            "stream": False,
            "store": False,
        }
        if body.get("instructions") is None:
            body.pop("instructions", None)
        if isinstance(body.get("temperature"), (float, int)):
            body.pop("temperature")
        return body == expected

    async def handle_async_request(self, request):
        # Consume the attempt before I/O, including on failure or cancellation.
        self.attempts += 1
        if self.attempts != 1 or not self.accepts(request):
            raise RuntimeError("Probe refused an unexpected or repeated request")
        self.forwarded += 1
        response = await self.transport.handle_async_request(request)
        self.status = response.status_code
        return response

    def verified(self, answer):
        return (
            self.attempts == self.forwarded == 1
            and self.status == 200
            and isinstance(answer, str)
            and answer.strip() == "OK"
        )

    async def aclose(self):
        await self.transport.aclose()
