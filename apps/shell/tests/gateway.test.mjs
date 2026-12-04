import test from "node:test";
import assert from "node:assert/strict";

test("OAuth callback failure is specific, safe, and cannot be mistaken for successful reconnection", async () => {
 const {chatgptCallbackFailure}=await import("../lib/gateway.mjs");
 assert.match(chatgptCallbackFailure(new URLSearchParams("chatgpt=failed&reason=invalid_grant")),/not been reconnected/);
 assert.match(chatgptCallbackFailure(new URLSearchParams("chatgpt=failed&reason=identity_invalid")),/could not be verified/);
 assert.equal(chatgptCallbackFailure(new URLSearchParams("chatgpt=connected")),null);
 assert.equal(chatgptCallbackFailure(new URLSearchParams()),null);
 const malicious=chatgptCallbackFailure(new URLSearchParams("chatgpt=failed&reason=synthetic-secret"));
 assert.ok(!malicious.includes("synthetic-secret"));
 assert.ok(!chatgptCallbackFailure(new URLSearchParams("chatgpt=failed&reason=__proto__")).includes("Object"));
});
