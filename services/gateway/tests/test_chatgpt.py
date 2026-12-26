"""Synthetic OAuth issuer/requests only. Never contacts an account or model."""
import asyncio
import json
from pathlib import Path
import secrets
import sqlite3
import tempfile
import time
import unittest
from urllib.parse import parse_qs, urlsplit
import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from chatgpt import ChatGPTService, ConnectionError, ISSUER, TOKEN, RESOURCE, SCOPES, TERMINAL_REFRESH_ERRORS
from credential_vault import CredentialVault, RevisionConflict


class VaultTests(unittest.TestCase):
    def test_at_rest_owner_binding_and_conflicts(self):
        with tempfile.TemporaryDirectory() as temp:
            vault = CredentialVault(Path(temp), b'v' * 32)
            saved = vault.put('owner-a', 'chatgpt', 'account', {'access_token':'synthetic-secret-needle'}, 0)
            self.assertIsNone(vault.get('owner-b', 'chatgpt', 'account'))
            self.assertNotIn(b'synthetic-secret-needle', vault.path.read_bytes())
            self.assertEqual(saved['revision'], 1)
            with self.assertRaises(RevisionConflict):
                vault.put('owner-a', 'chatgpt', 'account', {}, 0)
            # Swapping ciphertext into another owner's record must not decrypt.
            with vault.connect() as db:
                ciphertext = db.execute('SELECT cipher FROM records').fetchone()[0]
                db.execute('INSERT INTO records VALUES(?,?,?,?,?)', ('owner-b','chatgpt','account',1,ciphertext))
            with self.assertRaises(Exception):
                vault.get('owner-b', 'chatgpt', 'account')
            self.assertEqual(vault.host_id(), CredentialVault(Path(temp), b'v' * 32).host_id())


class OAuthTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.vault = CredentialVault(Path(self.temp.name), b'x' * 32)
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.jwk = {**jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key(), as_dict=True), 'kid':'test-key','use':'sig'}
        self.subject = 'synthetic-subject'
        self.claim_overrides = {}
        self.return_scopes = SCOPES
        self.refreshes = 0
        self.fail_refresh = False
        self.refresh_error = "invalid_grant"
        self.refresh_status = 400
        self.refresh_transport_failure = False
        self.revocation = 200
        self.service = ChatGPTService(self.vault, 'Camus Atelier', transport=httpx.MockTransport(self.route))

    def token(self, client='issued-client', nonce=None):
        claims = dict(iss=ISSUER, sub=self.subject, aud=client, iat=int(time.time()), exp=int(time.time())+3600)
        if nonce is not None:
            claims['nonce'] = nonce
        claims.update(self.claim_overrides)
        return jwt.encode(claims,self.key,algorithm='RS256',headers={'kid':'test-key'})

    async def route(self, request):
        if request.url.path == '/.well-known/openid-configuration':
            return httpx.Response(200,json={'issuer':ISSUER,'jwks_uri':ISSUER+'/keys','revocation_endpoint':ISSUER+'/revoke'})
        if request.url.path == '/keys':
            return httpx.Response(200,json={'keys':[self.jwk]})
        if str(request.url) == TOKEN:
            fields=parse_qs(request.content.decode())
            self.assertEqual(fields['resource'],[RESOURCE])
            if fields['grant_type']==['refresh_token']:
                self.refreshes += 1
                await asyncio.sleep(.02)
                if self.refresh_transport_failure:
                    raise httpx.ConnectError('private diagnostic must not leak',request=request)
                if self.fail_refresh:
                    return httpx.Response(self.refresh_status,json={'error':self.refresh_error,'description':'synthetic-secret-should-not-leak'})
                return httpx.Response(200,json={'access_token':'refreshed-access','refresh_token':'rotated-refresh','expires_in':3600,'scope':SCOPES})
            pending=next(j for j in self.service.jobs.values() if j['phase']=='exchanging')
            self.assertEqual(fields['redirect_uri'],[pending['callback']])
            self.assertEqual(fields['code_verifier'],[pending['verifier']])
            self.assertNotEqual(fields['client_id'],['dynamic_agent_client'])
            return httpx.Response(200,json={'access_token':'synthetic-access','refresh_token':'synthetic-refresh','id_token':self.token(fields['client_id'][0],pending['nonce']),'token_type':'Bearer','expires_in':3600,'scope':self.return_scopes})
        if request.url.path == '/revoke':
            return httpx.Response(self.revocation)
        if str(request.url) == RESOURCE+'/models':
            return httpx.Response(200,json={'models':[{'slug':'account-model','display_name':'Account model','visibility':'list'},{'slug':'hidden','visibility':'hide'}]})
        self.fail('Unexpected network target')

    async def connected(self):
        start=self.service.begin('owner-a')
        query=parse_qs(urlsplit(start['authorizeUrl']).query)
        result=await self.service.complete({'state':query['state'][0],'client_id':'issued-client','code':'synthetic-code'})
        return self.service.accounts('owner-a')[0], result

    async def test_dynamic_registration_pkce_host_identity_and_restart(self):
        start=self.service.begin('owner-a')
        query=parse_qs(urlsplit(start['authorizeUrl']).query)
        self.assertEqual(query['client_id'],['dynamic_agent_client'])
        self.assertEqual(query['agent_name_hint'],['Camus Atelier'])
        self.assertEqual(query['redirect_uri'],['http://127.0.0.1:1459/auth/callback'])
        self.assertEqual(query['ext_agent_host_id'],[self.vault.host_id()])
        self.assertEqual(query['code_challenge_method'],['S256'])
        self.assertNotIn('client_secret',query)
        await self.service.complete({'state':query['state'][0],'client_id':'issued-client','code':'synthetic-code'})
        account=self.service.accounts('owner-a')[0]
        self.assertTrue(account['connected'] and account['planUsage'])
        self.assertEqual(self.service.accounts('owner-b'),[])
        self.assertNotIn('synthetic-access',json.dumps(account))
        self.assertNotIn(b'synthetic-refresh',self.vault.path.read_bytes())
        restarted=ChatGPTService(CredentialVault(Path(self.temp.name), b'x'*32),'Camus Atelier',transport=self.service.transport)
        self.assertTrue(restarted.accounts('owner-a')[0]['connected'])
        returning=restarted.begin('owner-a',account['id'])
        query=parse_qs(urlsplit(returning['authorizeUrl']).query)
        self.assertEqual(query['client_id'],['issued-client'])
        self.assertNotIn('agent_name_hint',query)
        self.assertIn('id_token_hint',query)

    async def test_invalid_state_replay_and_owner_status(self):
        start=self.service.begin('owner-a')
        with self.assertRaises(ConnectionError):
            self.service.status('owner-b',start['attempt'])
        with self.assertRaises(ConnectionError):
            await self.service.complete({'state':'unknown-state-which-is-not-valid'})
        query=parse_qs(urlsplit(start['authorizeUrl']).query)
        await self.service.complete({'state':query['state'][0],'client_id':'issued-client','code':'code'})
        with self.assertRaises(ConnectionError):
            await self.service.complete({'state':query['state'][0],'client_id':'issued-client','code':'code'})

    async def test_signature_claim_failures_do_not_link(self):
        for override in [{'iat':int(time.time())+3600},{'nonce':'wrong'},{'aud':'another-client'},{'iss':'https://untrusted.invalid'},{'exp':int(time.time())-100}]:
            self.claim_overrides=override
            start=self.service.begin('owner-a');query=parse_qs(urlsplit(start['authorizeUrl']).query)
            with self.assertRaises(ConnectionError):
                await self.service.complete({'state':query['state'][0],'client_id':'issued-client','code':'code'})
            self.assertEqual(self.service.accounts('owner-a'),[])

    async def test_returning_identity_and_client_must_match(self):
        account,_=await self.connected()
        start=self.service.begin('owner-a',account['id']);query=parse_qs(urlsplit(start['authorizeUrl']).query)
        with self.assertRaises(ConnectionError):
            await self.service.complete({'state':query['state'][0],'client_id':'different-client','code':'code'})
        start=self.service.begin('owner-a',account['id']);query=parse_qs(urlsplit(start['authorizeUrl']).query)
        self.subject='another-subject'
        with self.assertRaises(ConnectionError):
            await self.service.complete({'state':query['state'][0],'code':'code'})
        self.assertTrue(self.service.accounts('owner-a')[0]['connected'])

    async def test_returning_reconnect_without_callback_client_id_keeps_registration(self):
        account,_=await self.connected();old=self.vault.get('owner-a','chatgpt',account['id'])
        self.vault.put('owner-a','chatgpt',account['id'],{**old,'access_token':None,'refresh_token':None,'id_token':None},old['revision'])
        start=self.service.begin('owner-a',account['id']);query=parse_qs(urlsplit(start['authorizeUrl']).query)
        self.assertEqual(query['client_id'],['issued-client']);self.assertNotIn('agent_name_hint',query)
        result=await self.service.complete({'state':query['state'][0],'code':'fresh-code'})
        self.assertEqual(result['phase'],'connected')
        saved=self.vault.get('owner-a','chatgpt',account['id'])
        self.assertEqual(saved['client_id'],old['client_id']);self.assertEqual(saved['subject'],old['subject'])
        self.assertTrue(saved['access_token']);self.assertTrue(saved['refresh_token'])
        self.assertEqual(len(self.service.accounts('owner-a')),1)

    async def test_declined_consent_missing_registration_and_cancel(self):
        for data in [{'error':'access_denied'},{'code':'code'}]:
            start=self.service.begin('owner-a');query=parse_qs(urlsplit(start['authorizeUrl']).query)
            with self.assertRaises(ConnectionError):
                await self.service.complete({'state':query['state'][0],**data})
        start=self.service.begin('owner-a');query=parse_qs(urlsplit(start['authorizeUrl']).query)
        self.service.cancel('owner-a',start['attempt'])
        with self.assertRaises(ConnectionError):
            await self.service.complete({'state':query['state'][0],'code':'code','client_id':'issued-client'})
        self.assertEqual(self.service.accounts('owner-a'),[])

    async def test_plan_permission_is_separate_from_identity(self):
        self.return_scopes='openid profile email'
        account,result=await self.connected()
        self.assertFalse(result['planUsage'])
        with self.assertRaises(ConnectionError) as error:
            await self.service.access('owner-a',account['id'])
        self.assertEqual(error.exception.code,'plan_not_enabled')

    async def test_refresh_rotates_and_serializes_across_service_instances(self):
        account,_=await self.connected()
        record=self.vault.get('owner-a','chatgpt',account['id'])
        self.vault.put('owner-a','chatgpt',account['id'],{**record,'expires_at':0},record['revision'])
        other=ChatGPTService(self.vault,'Camus Atelier',transport=self.service.transport)
        values=await asyncio.gather(self.service.access('owner-a',account['id']),other.access('owner-a',account['id']))
        self.assertEqual(values,['refreshed-access']*2)
        self.assertEqual(self.refreshes,1)
        self.assertEqual(self.vault.get('owner-a','chatgpt',account['id'])['refresh_token'],'rotated-refresh')

    async def test_refresh_failure_clears_tokens_preserves_registration(self):
        account,_=await self.connected();record=self.vault.get('owner-a','chatgpt',account['id'])
        self.vault.put('owner-a','chatgpt',account['id'],{**record,'expires_at':0},record['revision']);self.fail_refresh=True
        with self.assertRaises(ConnectionError) as error:
            await self.service.access('owner-a',account['id'])
        self.assertNotIn('should-not-leak',str(error.exception))
        saved=self.vault.get('owner-a','chatgpt',account['id'])
        self.assertIsNone(saved['access_token']);self.assertEqual(saved['client_id'],'issued-client')

    async def test_terminal_refresh_codes_require_reconnect_and_preserve_registration(self):
        for code in TERMINAL_REFRESH_ERRORS:
            with self.subTest(code=code):
                account,_=await self.connected();record=self.vault.get('owner-a','chatgpt',account['id'])
                self.vault.put('owner-a','chatgpt',account['id'],{**record,'expires_at':0},record['revision'])
                self.fail_refresh=True;self.refresh_error=code
                with self.assertRaises(ConnectionError) as error:
                    await self.service.access('owner-a',account['id'])
                self.assertEqual(error.exception.status,401)
                self.assertIn('Settings > Connections & models',str(error.exception))
                saved=self.vault.get('owner-a','chatgpt',account['id'])
                self.assertIsNone(saved['access_token']);self.assertIsNone(saved['refresh_token'])
                self.assertEqual(saved['client_id'],'issued-client')
                self.fail_refresh=False

    async def test_temporary_refresh_failures_keep_tokens_and_recover_with_rotation(self):
        account,_=await self.connected();record=self.vault.get('owner-a','chatgpt',account['id'])
        before=self.vault.put('owner-a','chatgpt',account['id'],{**record,'expires_at':0},record['revision'])
        for code,status,transport in [('temporarily_unavailable',503,False),('unknown',429,False),('unknown',503,False),('unknown',503,True)]:
            with self.subTest(code=code,status=status,transport=transport):
                self.fail_refresh=True;self.refresh_error=code;self.refresh_status=status;self.refresh_transport_failure=transport
                with self.assertRaises(ConnectionError) as error:await self.service.access('owner-a',account['id'])
                self.assertEqual(error.exception.code,'temporarily_unavailable');self.assertEqual(error.exception.status,503)
                self.assertNotIn('private',str(error.exception));self.assertNotIn('synthetic-secret',str(error.exception))
                self.assertEqual(self.vault.get('owner-a','chatgpt',account['id']),before)
        self.fail_refresh=False;self.refresh_transport_failure=False
        self.assertEqual(await self.service.access('owner-a',account['id']),'refreshed-access')

    async def test_models_and_disconnect_keep_scopes_owner_private(self):
        account,_=await self.connected()
        self.assertEqual(await self.service.models('owner-a',account['id']),[{'id':'account-model','name':'Account model'}])
        with self.assertRaises(ConnectionError):
            await self.service.models('owner-b',account['id'])
        result=await self.service.disconnect('owner-a',account['id'])
        self.assertTrue(result['remoteRevocationConfirmed'])
        self.assertFalse(self.service.accounts('owner-a')[0]['connected'])

    async def test_remote_revocation_failure_is_explicit_and_local_clear_wins(self):
        account,_=await self.connected();self.revocation=503
        result=await self.service.disconnect('owner-a',account['id'])
        self.assertFalse(result['remoteRevocationConfirmed'])
        self.assertFalse(self.service.accounts('owner-a')[0]['connected'])

if __name__=='__main__':
    unittest.main()
