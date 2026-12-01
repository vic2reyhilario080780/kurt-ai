"""Hosted boundaries: synthetic tenants/tokens/provider keys, no live services."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from kurt.saas.app import App
from kurt.saas.protocol import MAX_BODY, decode, native_request
from kurt.saas.runner import IsolatedRunner, WorkerUnavailable
from kurt.saas.store import Denied, Store

CAPABILITY = 'kurt-skill--shopee-orders--gross_sales--describe'
IMAGE = 'registry.example/kurt-worker@sha256:' + 'a'*64


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store=Store(self.tmp.name)
        self.a,self.token=self.store.grant('starter')

    def test_token_is_hashed_and_files_private(self):
        self.assertNotIn(self.token.encode(),self.store.path.read_bytes())
        self.assertEqual(self.store.path.stat().st_mode&0o777,0o600)
        self.assertEqual(self.store.root.stat().st_mode&0o777,0o700)

    def test_revocation_and_expiration(self):
        self.store.revoke(self.a)
        with self.assertRaises(Denied): self.store.identity(self.token)
        _,token=self.store.grant('starter',tenant=self.a)
        with self.store.db() as db: db.execute('UPDATE tokens SET expires=0')
        with self.assertRaises(Denied): self.store.identity(token)

    def test_quotas_are_per_tenant(self):
        with patch.dict('kurt.saas.store.PLANS',{'starter':{'daily':2,'minute':10,'concurrent':1}}):
            for _ in range(2):
                tenant,lease=self.store.reserve(self.token,'chat');self.store.finish(tenant,lease,'completed')
            with self.assertRaises(Denied) as denied: self.store.reserve(self.token,'chat')
            self.assertEqual(denied.exception.code,'quota_exceeded')
            other,token=self.store.grant('starter')
            tenant,lease=self.store.reserve(token,'chat')
            self.assertEqual(tenant,other); self.store.finish(tenant,lease,'completed')

    def test_parallel_reservations_cannot_bypass_concurrency(self):
        def attempt(_):
            try: return self.store.reserve(self.token,'native')
            except Denied: return None
        with ThreadPoolExecutor(max_workers=8) as pool: results=list(pool.map(attempt,range(8)))
        self.assertEqual(len([r for r in results if r]),1)

    def test_other_tenant_cannot_finish_a_lease(self):
        b,_=self.store.grant('starter')
        tenant,lease=self.store.reserve(self.token,'chat')
        self.store.finish(b,lease,'completed')
        with self.assertRaises(Denied): self.store.reserve(self.token,'chat')
        self.store.finish(tenant,lease,'completed')
        self.store.reserve(self.token,'chat')

    def test_subscription_expiration_blocks_work(self):
        with self.store.db() as db: db.execute('UPDATE tenants SET active_until=0')
        with self.assertRaises(Denied) as denied: self.store.reserve(self.token,'chat')
        self.assertEqual(denied.exception.status,403)


class DevicePairingStoreTests(unittest.TestCase):
    """Store-level coverage for the Web<->CLI device-pairing primitives."""

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store=Store(self.tmp.name)
        self.tenant,self.token=self.store.grant('starter')

    def test_pairing_code_is_single_use_and_format_checked(self):
        code=self.store.create_pairing_code(self.tenant)
        self.assertRegex(code,r'^\d{6}$')
        self.assertEqual(self.store.consume_pairing_code(code),self.tenant)
        with self.assertRaises(Denied) as denied: self.store.consume_pairing_code(code)
        self.assertEqual(denied.exception.code,'invalid_pair_code')
        with self.assertRaises(Denied): self.store.consume_pairing_code('abc123')
        with self.assertRaises(Denied): self.store.consume_pairing_code('1234567')

    def test_pairing_code_expires(self):
        code=self.store.create_pairing_code(self.tenant,ttl_seconds=0)
        with self.store.db() as db: db.execute("UPDATE pairing_codes SET expires=0 WHERE code=?",(code,))
        with self.assertRaises(Denied) as denied: self.store.consume_pairing_code(code)
        self.assertEqual(denied.exception.code,'invalid_pair_code')

    def test_register_device_mints_scoped_token_and_lists_it(self):
        device_id,token=self.store.register_device(self.tenant,'CLI on test-host')
        self.assertTrue(token.startswith('kurt_live_'))
        identity=self.store.device_identity(token)
        self.assertEqual(identity['device_id'],device_id)
        self.assertEqual(identity['id'],self.tenant)
        devices=self.store.list_devices(self.tenant)
        self.assertEqual([d['id'] for d in devices],[device_id])
        self.assertEqual(devices[0]['label'],'CLI on test-host')
        # A plain tenant token is not device-scoped.
        with self.assertRaises(Denied): self.store.device_identity(self.token)

    def test_revoke_device_kills_only_that_devices_token(self):
        device_id,token=self.store.register_device(self.tenant,'laptop')
        other_device,other_token=self.store.register_device(self.tenant,'phone')
        self.store.revoke_device(self.tenant,device_id)
        with self.assertRaises(Denied): self.store.device_identity(token)
        self.store.device_identity(other_token)  # still valid
        self.assertEqual([d['id'] for d in self.store.list_devices(self.tenant)],[other_device])
        with self.assertRaises(Denied) as denied: self.store.revoke_device(self.tenant,device_id)
        self.assertEqual(denied.exception.code,'device_not_found')

    def test_action_enqueue_claim_result_round_trip(self):
        device_id,_=self.store.register_device(self.tenant,'laptop')
        action_id=self.store.enqueue_action(self.tenant,device_id,'open Notes')
        with self.assertRaises(Denied) as denied: self.store.enqueue_action(self.tenant,device_id,'open Safari')
        self.assertEqual(denied.exception.code,'device_busy')
        claimed=self.store.claim_pending_action(device_id)
        self.assertEqual(claimed,{'id':action_id,'task':'open Notes'})
        self.assertIsNone(self.store.claim_pending_action(device_id))  # already running, not pending
        self.store.record_action_result(device_id,action_id,'done',{'content':'opened'})
        action=self.store.get_action(self.tenant,action_id)
        self.assertEqual(action['status'],'done')
        self.assertEqual(action['result'],{'content':'opened'})
        # The slot is free again once the action is no longer pending/running.
        self.store.enqueue_action(self.tenant,device_id,'open Safari')

    def test_result_requires_the_owning_device_and_a_running_action(self):
        device_id,_=self.store.register_device(self.tenant,'laptop')
        action_id=self.store.enqueue_action(self.tenant,device_id,'open Notes')
        other_device,_=self.store.register_device(self.tenant,'phone')
        with self.assertRaises(Denied) as denied:
            self.store.record_action_result(other_device,action_id,'done',{'content':'x'})
        self.assertEqual(denied.exception.code,'action_not_found')  # still pending, not claimed
        self.store.claim_pending_action(device_id)
        with self.assertRaises(Denied):
            self.store.record_action_result(other_device,action_id,'done',{'content':'x'})
        with self.assertRaises(Denied):
            self.store.get_action('not-the-tenant',action_id)


class FakeGateway:
    async def chat(self,messages): return {'content':messages[-1]['content']}


class APITests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store=Store(self.tmp.name)
        self.a,self.token=self.store.grant('starter')
        self.b,self.other=self.store.grant('pro')
        self.app=App(self.store,FakeGateway())
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),base_url='https://test')
        self.addAsyncCleanup(self.client.aclose)

    def auth(self,token=None): return {'Authorization':'Bearer '+(token or self.token)}

    async def test_authentication_and_no_cross_tenant_selector(self):
        self.assertEqual((await self.client.get('/v1/me')).status_code,401)
        a=await self.client.get('/v1/me',headers={**self.auth(),'X-Tenant-ID':self.b})
        b=await self.client.get('/v1/me',headers=self.auth(self.other))
        self.assertEqual(a.json()['tenant']['id'],self.a)
        self.assertEqual(b.json()['tenant']['id'],self.b)
        self.assertNotIn(self.other,a.text)

    async def test_client_cannot_upgrade_plan_or_choose_tenant(self):
        response=await self.client.post('/v1/chat',headers=self.auth(),json={'tenant':self.b,'plan':'pro','messages':[{'role':'user','content':'hi'}]})
        self.assertEqual(response.status_code,400)
        self.assertEqual(self.store.identity(self.token)['plan'],'starter')

    async def test_https_and_no_url_token(self):
        response=await self.client.get('http://test/v1/me',headers=self.auth())
        self.assertEqual(response.status_code,400)
        response=await self.client.get('/v1/me?token='+self.token)
        self.assertEqual(response.status_code,400)
        self.assertNotIn(self.token,response.text)

    async def test_no_cors_or_caching(self):
        response=await self.client.get('/v1/me',headers={**self.auth(),'Origin':'https://evil.test'})
        self.assertEqual(response.headers['cache-control'],'no-store')
        self.assertNotIn('access-control-allow-origin',response.headers)

    async def test_shell_desktop_paths_and_model_overrides_rejected(self):
        for value in ({'cmd':'cat ~/.kurt/.env'},{'capability_id':CAPABILITY,'input_path':'/etc/passwd'},
                      {'messages':[{'role':'user','content':'hi'}],'model':'evil','tools':[]}):
            response=await self.client.post('/v1/native/run' if 'messages' not in value else '/v1/chat',headers=self.auth(),json=value)
            self.assertEqual(response.status_code,400)

    async def test_native_unavailable_has_no_host_fallback(self):
        response=await self.client.post('/v1/native/run',headers=self.auth(),json={'capability_id':CAPABILITY,'rows':[{'x':1}]})
        self.assertEqual(response.status_code,503)

    async def test_duplicate_json_and_nonfinite_numbers_rejected(self):
        for content in ('{"messages":[],"messages":[]}', '{"messages":NaN}'):
            response=await self.client.post('/v1/chat',headers={**self.auth(),'Content-Type':'application/json'},content=content)
            self.assertEqual(response.status_code,400)

    async def test_body_and_messages_bounded(self):
        response=await self.client.post('/v1/chat',headers={**self.auth(),'Content-Type':'application/json','Content-Length':str(MAX_BODY+1)},content='{}')
        self.assertEqual(response.status_code,413)
        response=await self.client.post('/v1/chat',headers=self.auth(),json={'messages':[{'role':'user','content':'x'*32769}]})
        self.assertEqual(response.status_code,400)

    async def test_tokens_redacted_and_prompts_not_persisted(self):
        prompt='PRIVATE CUSTOMER DATA '+self.token
        response=await self.client.post('/v1/chat',headers=self.auth(),json={'messages':[{'role':'user','content':prompt}]})
        self.assertEqual(response.status_code,200)
        self.assertNotIn(self.token,response.text)
        self.assertNotIn(b'PRIVATE CUSTOMER DATA',self.store.path.read_bytes())
        with self.store.db() as db:
            self.assertEqual(db.execute('SELECT status FROM audit').fetchone()[0],'completed')

    async def test_errors_do_not_echo_credentials(self):
        class Broken:
            async def chat(self,messages): raise RuntimeError('secret-key-and-private-prompt')
        self.app.gateway=Broken()
        response=await self.client.post('/v1/chat',headers=self.auth(),json={'messages':[{'role':'user','content':'hi'}]})
        self.assertEqual(response.status_code,500)
        self.assertNotIn('secret-key',response.text)
        with self.store.db() as db: self.assertEqual(db.execute('SELECT COUNT(*) FROM leases').fetchone()[0],0)

    async def test_disconnection_does_not_release_running_job(self):
        started,release=asyncio.Event(),asyncio.Event()
        class Slow:
            async def chat(self,messages):
                started.set(); await release.wait(); return {'content':'ok'}
        self.app.gateway=Slow()
        request=asyncio.create_task(self.client.post('/v1/chat',headers=self.auth(),json={'messages':[{'role':'user','content':'hi'}]}))
        await started.wait(); request.cancel()
        with self.assertRaises(asyncio.CancelledError): await request
        with self.assertRaises(Denied): self.store.reserve(self.token,'chat')
        release.set()
        for _ in range(10): await asyncio.sleep(0)
        tenant,lease=self.store.reserve(self.token,'chat');self.store.finish(tenant,lease,'completed')

    async def test_provider_key_only_in_auth_header(self):
        from kurt.saas.gateway import GroqGateway
        secret='server-key-synthetic-123456789'
        seen=[]
        def upstream(request):
            seen.append(request)
            return httpx.Response(200,json={'choices':[{'message':{'content':secret}}]})
        original=httpx.AsyncClient
        def provider_client(**kwargs): return original(transport=httpx.MockTransport(upstream),**kwargs)
        self.app.gateway=GroqGateway(secret)
        with patch('kurt.saas.gateway.httpx.AsyncClient',side_effect=provider_client):
            response=await self.client.post('/v1/chat',headers=self.auth(),json={'messages':[{'role':'user','content':secret}]})
        self.assertEqual(response.status_code,200)
        self.assertEqual(seen[0].headers['Authorization'],'Bearer '+secret)
        self.assertNotIn(secret,seen[0].content.decode())
        self.assertNotIn(secret,response.text)
        payload=json.loads(seen[0].content)
        self.assertEqual(payload['max_tokens'],1024)
        self.assertNotIn('tools',payload)


class AuthTests(unittest.IsolatedAsyncioTestCase):
    """Self-serve signup/login/logout + CORS, added alongside the existing
    operator-issued-token flow — Bearer header and the kurt_session cookie
    both resolve through the same Store.identity(), so every APITests
    guarantee above (redaction, quotas, no-cors-by-default, etc.) still
    applies identically to cookie-authenticated requests."""

    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store = Store(self.tmp.name)
        self.app = App(self.store, FakeGateway(), allowed_origin='https://app.example')
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url='https://test')
        self.addAsyncCleanup(self.client.aclose)

    def _cookie_from(self, response):
        """Explicit Cookie header, not httpx's cookies=/client jar — this
        client is reused across signup+login within one test, and the jar
        would otherwise silently overwrite session A's cookie with B's
        (same name/domain/path), hiding exactly the bug this test suite
        needs to catch (logout scoping)."""
        set_cookie = response.headers['set-cookie']
        self.assertIn('HttpOnly', set_cookie); self.assertIn('Secure', set_cookie); self.assertIn('SameSite=Strict', set_cookie)
        return {'Cookie': set_cookie.split(';', 1)[0]}

    async def test_signup_issues_cookie_session_on_trial_plan(self):
        response = await self.client.post('/v1/signup', json={'email': 'tito@example.com', 'password': 'correct horse battery'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['tenant']['plan'], 'trial')
        me = await self.client.get('/v1/me', headers=self._cookie_from(response))
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()['tenant']['plan'], 'trial')

    async def test_bearer_mode_signup_returns_token_in_body_and_sets_no_cookie(self):
        response = await self.client.post('/v1/signup', json={'email': 'ext@example.com', 'password': 'correct horse battery', 'client': 'bearer'})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('set-cookie', response.headers)
        token = response.json()['token']
        self.assertTrue(token.startswith('kurt_live_'))
        me = await self.client.get('/v1/me', headers={'Authorization': 'Bearer ' + token})
        self.assertEqual(me.status_code, 200)

    async def test_cookie_and_bearer_share_conversation_but_other_account_cannot_read_it(self):
        account = {"email": "shared@example.com", "password": "correct horse battery"}
        signup = await self.client.post("/v1/signup", json=account)
        browser = self._cookie_from(signup)
        login = await self.client.post("/v1/login", json={**account, "client": "bearer"})
        terminal = {"Authorization": "Bearer " + login.json()["token"]}
        route = "/v1/conversation"
        first = await self.client.post(route, json={"prompt": "From the CLI"}, headers=terminal)
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual((await self.client.get(route, headers=browser)).json()["messages"], first.json()["messages"])
        second = await self.client.post(route, json={"prompt": "From the web"}, headers=browser)
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual([message["content"] for message in second.json()["messages"]],
                         ["From the CLI", "From the CLI", "From the web", "From the web"])
        other = await self.client.post("/v1/signup", json={**account, "email": "separate@example.com"})
        self.assertEqual((await self.client.get(route, headers=self._cookie_from(other))).json(), {"messages": []})
        self.assertEqual((await self.client.get(route, headers=terminal)).json(), {"messages": second.json()["messages"]})

    async def test_shared_conversation_does_not_store_failed_requests(self):
        from kurt.saas.gateway import ProviderUnavailable

        class Unavailable:
            async def chat(self, messages):
                raise ProviderUnavailable("fixture provider unavailable")

        self.app.gateway = Unavailable()
        signup = await self.client.post("/v1/signup", json={
            "email": "failed@example.com", "password": "correct horse battery",
        })
        browser = self._cookie_from(signup)
        route = "/v1/conversation"
        response = await self.client.post(route, json={"prompt": "Unsaved"}, headers=browser)
        self.assertEqual(response.status_code, 503)
        self.assertEqual((await self.client.get(route, headers=browser)).json(), {"messages": []})

    async def test_generated_media_is_saved_and_followup_text_still_works(self):
        class FixtureMedia:
            async def generate(self, kind, prompt):
                return {"content": prompt, "media": {"kind": kind, "url": "https://v3.fal.media/example"}}

        self.app.media = FixtureMedia()
        signup = await self.client.post("/v1/signup", json={
            "email": "media@example.com", "password": "correct horse battery",
        })
        browser = self._cookie_from(signup)
        route = "/v1/conversation"
        for payload, kind in [({"prompt": "/image A landscape"}, "image"),
                              ({"prompt": "A landscape", "kind": "video"}, "video")]:
            result = (await self.client.post(route, json=payload, headers=browser)).raise_for_status().json()
            self.assertEqual(result["messages"][-1]["media"]["kind"], kind)
        response = await self.client.post(route, json={"prompt": "Continue"}, headers=browser)
        self.assertEqual(response.raise_for_status().json()["result"]["content"], "Continue")
        history = (await self.client.get(route, headers=browser)).json()["messages"]
        self.assertEqual([m["media"]["kind"] for m in history if "media" in m], ["image", "video"])

    async def test_bearer_mode_login_returns_token_in_body_and_sets_no_cookie(self):
        await self.client.post('/v1/signup', json={'email': 'ext2@example.com', 'password': 'correct horse battery'})
        response = await self.client.post('/v1/login', json={'email': 'ext2@example.com', 'password': 'correct horse battery', 'client': 'bearer'})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('set-cookie', response.headers)
        token = response.json()['token']
        me = await self.client.get('/v1/me', headers={'Authorization': 'Bearer ' + token})
        self.assertEqual(me.status_code, 200)

    async def test_cookie_mode_response_never_includes_raw_token(self):
        response = await self.client.post('/v1/signup', json={'email': 'web@example.com', 'password': 'correct horse battery'})
        self.assertNotIn('token', response.json())

    async def test_invalid_client_field_rejected(self):
        response = await self.client.post('/v1/signup', json={'email': 'bad@example.com', 'password': 'correct horse battery', 'client': 'evil'})
        self.assertEqual(response.status_code, 400)

    async def test_duplicate_email_rejected(self):
        await self.client.post('/v1/signup', json={'email': 'dupe@example.com', 'password': 'correct horse battery'})
        response = await self.client.post('/v1/signup', json={'email': 'dupe@example.com', 'password': 'another password'})
        self.assertEqual(response.status_code, 409)

    async def test_invalid_email_and_weak_password_rejected(self):
        for payload in ({'email': 'not-an-email', 'password': 'correct horse battery'},
                         {'email': 'ok@example.com', 'password': 'short'}):
            response = await self.client.post('/v1/signup', json=payload)
            self.assertEqual(response.status_code, 400)

    async def test_login_wrong_password_rejected_and_correct_password_issues_new_session(self):
        await self.client.post('/v1/signup', json={'email': 'login@example.com', 'password': 'correct horse battery'})
        wrong = await self.client.post('/v1/login', json={'email': 'login@example.com', 'password': 'nope nope nope'})
        self.assertEqual(wrong.status_code, 401)
        unknown = await self.client.post('/v1/login', json={'email': 'ghost@example.com', 'password': 'whatever12'})
        self.assertEqual(unknown.status_code, 401)
        right = await self.client.post('/v1/login', json={'email': 'login@example.com', 'password': 'correct horse battery'})
        self.assertEqual(right.status_code, 200)
        me = await self.client.get('/v1/me', headers=self._cookie_from(right))
        self.assertEqual(me.status_code, 200)

    async def test_logout_revokes_only_that_session_not_the_whole_tenant(self):
        signup = await self.client.post('/v1/signup', json={'email': 'multi@example.com', 'password': 'correct horse battery'})
        first_cookie = self._cookie_from(signup)
        login = await self.client.post('/v1/login', json={'email': 'multi@example.com', 'password': 'correct horse battery'})
        second_cookie = self._cookie_from(login)
        self.assertNotEqual(first_cookie, second_cookie)
        await self.client.post('/v1/logout', headers=first_cookie)
        after_logout_first = await self.client.get('/v1/me', headers=first_cookie)
        still_works_second = await self.client.get('/v1/me', headers=second_cookie)
        self.assertEqual(after_logout_first.status_code, 401)
        self.assertEqual(still_works_second.status_code, 200)

    async def test_bearer_token_flow_is_unaffected_by_cookie_support(self):
        _, token = self.store.grant('starter')
        response = await self.client.get('/v1/me', headers={'Authorization': 'Bearer ' + token})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['tenant']['plan'], 'starter')

    async def test_cors_preflight_and_headers_only_for_allowed_origin(self):
        allowed = await self.client.options('/v1/signup', headers={'Origin': 'https://app.example', 'Access-Control-Request-Method': 'POST'})
        self.assertEqual(allowed.status_code, 204)
        self.assertEqual(allowed.headers['access-control-allow-origin'], 'https://app.example')
        self.assertEqual(allowed.headers['access-control-allow-credentials'], 'true')
        denied = await self.client.options('/v1/signup', headers={'Origin': 'https://evil.test'})
        self.assertEqual(denied.status_code, 404)
        signup = await self.client.post('/v1/signup', headers={'Origin': 'https://evil.test'}, json={'email': 'origin@example.com', 'password': 'correct horse battery'})
        self.assertNotIn('access-control-allow-origin', signup.headers)

    async def test_signup_rate_limited_per_source(self):
        with patch.object(Store, 'check_rate_limit', side_effect=Denied(429, 'rate_limited')):
            response = await self.client.post('/v1/signup', json={'email': 'limited@example.com', 'password': 'correct horse battery'})
        self.assertEqual(response.status_code, 429)


class MFATests(unittest.IsolatedAsyncioTestCase):
    """TOTP enrollment/login/backup-codes/disable, layered on the same
    account used by AuthTests — login stays password-only until enroll+confirm
    flip mfa_enabled, matching how an existing account opts in."""

    async def asyncSetUp(self):
        from kurt.saas.totp import verify_totp
        self.verify_totp = verify_totp
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store = Store(self.tmp.name)
        self.app = App(self.store, FakeGateway())
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url='https://test')
        self.addAsyncCleanup(self.client.aclose)
        self.account = {'email': 'mfa@example.com', 'password': 'correct horse battery'}
        signup = await self.client.post('/v1/signup', json=self.account)
        self.token = signup.json()['token'] if 'token' in signup.json() else None
        login = await self.client.post('/v1/login', json={**self.account, 'client': 'bearer'})
        self.auth = {'Authorization': 'Bearer ' + login.json()['token']}

    def _code_for(self, secret):
        import time as time_module
        from kurt.saas.totp import _hotp
        return _hotp(secret, int(time_module.time() // 30))

    async def _enroll(self):
        enroll = await self.client.post('/v1/mfa/enroll', json={}, headers=self.auth)
        self.assertEqual(enroll.status_code, 200)
        secret = enroll.json()['secret']
        self.assertIn('otpauth://totp/', enroll.json()['otpauth_uri'])
        confirm = await self.client.post('/v1/mfa/confirm', json={'code': self._code_for(secret)}, headers=self.auth)
        self.assertEqual(confirm.status_code, 200, confirm.text)
        return secret, confirm.json()['backup_codes']

    async def test_status_defaults_to_disabled(self):
        status = await self.client.get('/v1/mfa/status', headers=self.auth)
        self.assertEqual(status.json(), {'enabled': False})

    async def test_enroll_confirm_enables_and_requires_code_at_next_login(self):
        secret, backup_codes = await self._enroll()
        self.assertEqual(len(backup_codes), 8)
        status = await self.client.get('/v1/mfa/status', headers=self.auth)
        self.assertEqual(status.json(), {'enabled': True})
        no_code = await self.client.post('/v1/login', json={**self.account, 'client': 'bearer'})
        self.assertEqual(no_code.status_code, 401)
        self.assertEqual(no_code.json()['error'], 'mfa_required')
        wrong_code = await self.client.post(
            '/v1/login', json={**self.account, 'client': 'bearer', 'mfa_code': '000000'})
        self.assertEqual(wrong_code.status_code, 401)
        self.assertEqual(wrong_code.json()['error'], 'mfa_invalid')
        right_code = await self.client.post(
            '/v1/login', json={**self.account, 'client': 'bearer', 'mfa_code': self._code_for(secret)})
        self.assertEqual(right_code.status_code, 200, right_code.text)

    async def test_confirm_rejects_wrong_code_and_leaves_mfa_disabled(self):
        enroll = await self.client.post('/v1/mfa/enroll', json={}, headers=self.auth)
        bad = await self.client.post('/v1/mfa/confirm', json={'code': '000000'}, headers=self.auth)
        self.assertEqual(bad.status_code, 400)
        status = await self.client.get('/v1/mfa/status', headers=self.auth)
        self.assertEqual(status.json(), {'enabled': False})

    async def test_backup_code_logs_in_once_then_is_rejected(self):
        secret, backup_codes = await self._enroll()
        code = backup_codes[0]
        first = await self.client.post(
            '/v1/login', json={**self.account, 'client': 'bearer', 'mfa_code': code})
        self.assertEqual(first.status_code, 200, first.text)
        second = await self.client.post(
            '/v1/login', json={**self.account, 'client': 'bearer', 'mfa_code': code})
        self.assertEqual(second.status_code, 401)
        self.assertEqual(second.json()['error'], 'mfa_invalid')

    async def test_disable_requires_valid_code_then_login_no_longer_needs_one(self):
        secret, backup_codes = await self._enroll()
        wrong = await self.client.post('/v1/mfa/disable', json={'code': '000000'}, headers=self.auth)
        self.assertEqual(wrong.status_code, 401)
        right = await self.client.post(
            '/v1/mfa/disable', json={'code': self._code_for(secret)}, headers=self.auth)
        self.assertEqual(right.status_code, 200)
        plain_login = await self.client.post('/v1/login', json={**self.account, 'client': 'bearer'})
        self.assertEqual(plain_login.status_code, 200, plain_login.text)

    async def test_enroll_is_scoped_to_the_authenticated_tenant(self):
        other_signup = await self.client.post(
            '/v1/signup', json={'email': 'other@example.com', 'password': 'correct horse battery', 'client': 'bearer'})
        other_auth = {'Authorization': 'Bearer ' + other_signup.json()['token']}
        await self._enroll()
        other_status = await self.client.get('/v1/mfa/status', headers=other_auth)
        self.assertEqual(other_status.json(), {'enabled': False})


class RecordingGateway:
    """Captures every messages list it's called with, so a test can assert
    on what was actually sent to the model (e.g. an injected skill system
    prompt) without needing a real provider."""

    def __init__(self):
        self.calls = []
        self.kwargs_calls = []

    async def chat(self, messages, **kwargs):
        self.calls.append(messages)
        self.kwargs_calls.append(kwargs)
        return {'content': messages[-1]['content']}


class SkillPickerTests(unittest.IsolatedAsyncioTestCase):
    """A picked skill_id is a per-turn override forced into the gateway
    call, not something left to the model's own list_skills/load_skill
    judgment -- see kurt/skills/manager.py's BUILTIN_SKILLS."""

    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store = Store(self.tmp.name)
        self.gateway = RecordingGateway()
        self.app = App(self.store, self.gateway)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url='https://test')
        self.addAsyncCleanup(self.client.aclose)
        signup = await self.client.post(
            '/v1/signup', json={'email': 'skills@example.com', 'password': 'correct horse battery', 'client': 'bearer'})
        self.auth = {'Authorization': 'Bearer ' + signup.json()['token']}

    async def test_lists_builtin_skills(self):
        response = await self.client.get('/v1/skills', headers=self.auth)
        self.assertEqual(response.status_code, 200)
        skills = response.json()['skills']
        ids = {skill['id'] for skill in skills}
        self.assertIn('copywriting', ids)
        self.assertTrue(all({'id', 'name', 'description'} == set(skill) for skill in skills))

    async def test_lists_the_full_expanded_catalog_not_just_the_original_seven(self):
        skills = (await self.client.get('/v1/skills', headers=self.auth)).json()['skills']
        ids = {skill['id'] for skill in skills}
        self.assertGreater(len(ids), 300)
        self.assertIn('games.chess', ids)

    async def test_picking_an_expanded_catalog_skill_injects_its_system_prompt(self):
        from kurt.skills.manager import all_skills
        thread_id = (await self.client.post('/v1/threads', json={}, headers=self.auth)).json()['id']
        response = await self.client.post(
            f'/v1/threads/{thread_id}', json={'prompt': 'Hi', 'skill_id': 'games.chess'}, headers=self.auth)
        self.assertEqual(response.status_code, 200, response.text)
        sent = self.gateway.calls[-1]
        self.assertEqual(sent[0]['content'], all_skills()['games.chess']['system_prompt'])

    async def test_picked_skill_is_injected_as_a_system_message_for_that_turn_only(self):
        from kurt.skills.manager import BUILTIN_SKILLS
        thread_id = (await self.client.post('/v1/threads', json={}, headers=self.auth)).json()['id']
        response = await self.client.post(
            f'/v1/threads/{thread_id}', json={'prompt': 'Write a hook', 'skill_id': 'tiktok'}, headers=self.auth)
        self.assertEqual(response.status_code, 200, response.text)
        sent = self.gateway.calls[-1]
        self.assertEqual(sent[0]['role'], 'system')
        self.assertEqual(sent[0]['content'], BUILTIN_SKILLS['tiktok']['system_prompt'])
        self.assertEqual(sent[-1]['content'], 'Write a hook')
        # Not persisted into the saved transcript -- only the real turn is.
        stored = (await self.client.get(f'/v1/threads/{thread_id}', headers=self.auth)).json()['messages']
        self.assertEqual([m['role'] for m in stored], ['user', 'assistant'])

    async def test_invalid_skill_id_rejected(self):
        thread_id = (await self.client.post('/v1/threads', json={}, headers=self.auth)).json()['id']
        response = await self.client.post(
            f'/v1/threads/{thread_id}', json={'prompt': 'hi', 'skill_id': 'not-a-real-skill'}, headers=self.auth)
        self.assertEqual(response.status_code, 400)

    async def test_no_skill_id_means_no_injected_system_message(self):
        thread_id = (await self.client.post('/v1/threads', json={}, headers=self.auth)).json()['id']
        await self.client.post(f'/v1/threads/{thread_id}', json={'prompt': 'hi'}, headers=self.auth)
        sent = self.gateway.calls[-1]
        self.assertEqual([m['role'] for m in sent], ['user'])


class ComposioTests(unittest.IsolatedAsyncioTestCase):
    """Bring-your-own Composio consumer key: /v1/composio/key validates by
    actually probing https://connect.composio.dev/mcp (mocked here) and
    caches the returned tool schemas; chat threads that key + schemas
    through to the gateway so NativeToolRouter can offer/dispatch them (see
    kurt/capabilities/bridge.py's composio_key/composio_tools wiring)."""

    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store = Store(self.tmp.name)
        self.gateway = RecordingGateway()
        self.app = App(self.store, self.gateway)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url='https://test')
        self.addAsyncCleanup(self.client.aclose)
        signup = await self.client.post(
            '/v1/signup', json={'email': 'composio@example.com', 'password': 'correct horse battery', 'client': 'bearer'})
        self.auth = {'Authorization': 'Bearer ' + signup.json()['token']}

    async def test_status_defaults_to_disconnected(self):
        self.assertEqual((await self.client.get('/v1/composio/status', headers=self.auth)).json(), {'connected': False})

    async def test_saving_an_invalid_key_is_rejected_and_nothing_persists(self):
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock, side_effect=RuntimeError('boom')):
            response = await self.client.post('/v1/composio/key', json={'key': 'ck_bad'}, headers=self.auth)
        self.assertEqual(response.status_code, 400)
        self.assertEqual((await self.client.get('/v1/composio/status', headers=self.auth)).json(), {'connected': False})

    async def test_saving_a_valid_key_connects_and_persists_tool_schemas(self):
        from kurt.core.mcp_client import MCPTool
        fake_tools = [MCPTool(name='COMPOSIO_SEARCH_TOOLS', description='Search', input_schema={'type': 'object', 'properties': {}})]
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock, return_value=fake_tools):
            response = await self.client.post('/v1/composio/key', json={'key': 'ck_real'}, headers=self.auth)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'connected', 'tool_count': 1})
        self.assertEqual((await self.client.get('/v1/composio/status', headers=self.auth)).json(), {'connected': True})

    async def test_disconnect_clears_the_key(self):
        from kurt.core.mcp_client import MCPTool
        fake_tools = [MCPTool(name='COMPOSIO_SEARCH_TOOLS', description='Search', input_schema={})]
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock, return_value=fake_tools):
            await self.client.post('/v1/composio/key', json={'key': 'ck_real'}, headers=self.auth)
        deleted = await self.client.delete('/v1/composio/key', headers=self.auth)
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual((await self.client.get('/v1/composio/status', headers=self.auth)).json(), {'connected': False})

    async def test_connected_key_and_tools_are_threaded_into_the_gateway_chat_call(self):
        from kurt.core.mcp_client import MCPTool
        fake_tools = [MCPTool(name='COMPOSIO_SEARCH_TOOLS', description='Search', input_schema={})]
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock, return_value=fake_tools):
            await self.client.post('/v1/composio/key', json={'key': 'ck_real'}, headers=self.auth)
        thread_id = (await self.client.post('/v1/threads', json={}, headers=self.auth)).json()['id']
        await self.client.post(f'/v1/threads/{thread_id}', json={'prompt': 'hi'}, headers=self.auth)
        kwargs = self.gateway.kwargs_calls[-1]
        connections = kwargs['mcp_connections']
        self.assertEqual(len(connections), 1)
        self.assertEqual(connections[0]['name'], 'composio')
        self.assertEqual(connections[0]['headers'], {'x-consumer-api-key': 'ck_real'})
        self.assertEqual(connections[0]['tools'][0]['name'], 'COMPOSIO_SEARCH_TOOLS')

    async def test_no_connection_means_no_composio_kwargs_sent(self):
        thread_id = (await self.client.post('/v1/threads', json={}, headers=self.auth)).json()['id']
        await self.client.post(f'/v1/threads/{thread_id}', json={'prompt': 'hi'}, headers=self.auth)
        self.assertEqual(self.gateway.kwargs_calls[-1], {})

    async def test_key_is_encrypted_at_rest_not_stored_in_plain_text(self):
        from kurt.core.mcp_client import MCPTool
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock,
                   return_value=[MCPTool(name='X', description='', input_schema={})]):
            await self.client.post('/v1/composio/key', json={'key': 'ck_supersecret'}, headers=self.auth)
        with self.store.db() as db:
            row = db.execute("SELECT composio_key FROM accounts WHERE email='composio@example.com'").fetchone()
        self.assertNotIn('ck_supersecret', row['composio_key'])

    async def test_a_key_encrypted_under_a_different_secret_is_unreadable_not_a_crash(self):
        from kurt.core.mcp_client import MCPTool
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock,
                   return_value=[MCPTool(name='X', description='', input_schema={})]):
            await self.client.post('/v1/composio/key', json={'key': 'ck_real'}, headers=self.auth)
        account = self.store.account_by_email('composio@example.com')
        self.assertEqual(self.store.get_composio_key(account['tenant']), 'ck_real')
        from cryptography.fernet import Fernet
        rotated = Store(self.tmp.name, fernet_key=Fernet.generate_key())
        self.assertIsNone(rotated.get_composio_key(account['tenant']))

    async def test_toolkit_search_finds_real_composio_slugs(self):
        response = await self.client.post('/v1/composio/toolkits', json={'query': 'github', 'limit': 5}, headers=self.auth)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertGreater(body['total'], 0)
        self.assertTrue(any(item['slug'] == 'github' for item in body['items']))
        self.assertTrue(all({'slug', 'name'} == set(item) for item in body['items']))

    async def test_toolkit_search_pages_through_the_full_directory_with_offset(self):
        first_page = (await self.client.post('/v1/composio/toolkits', json={'limit': 60, 'offset': 0}, headers=self.auth)).json()
        second_page = (await self.client.post('/v1/composio/toolkits', json={'limit': 60, 'offset': 60}, headers=self.auth)).json()
        self.assertEqual(len(first_page['items']), 60)
        self.assertEqual(len(second_page['items']), 60)
        self.assertEqual(first_page['total'], second_page['total'])
        self.assertGreater(first_page['total'], 1000)
        first_slugs = {t['slug'] for t in first_page['items']}
        second_slugs = {t['slug'] for t in second_page['items']}
        self.assertEqual(first_slugs & second_slugs, set())

    async def test_toolkit_search_rejects_an_invalid_offset(self):
        response = await self.client.post('/v1/composio/toolkits', json={'offset': -1}, headers=self.auth)
        self.assertEqual(response.status_code, 400)

    async def test_connect_requires_an_existing_composio_connection_first(self):
        response = await self.client.post('/v1/composio/connect', json={'toolkit': 'github'}, headers=self.auth)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error'], 'composio_not_connected')

    async def test_connect_rejects_a_toolkit_not_in_the_real_catalog(self):
        from kurt.core.mcp_client import MCPTool
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock,
                   return_value=[MCPTool(name='X', description='', input_schema={})]):
            await self.client.post('/v1/composio/key', json={'key': 'ck_real'}, headers=self.auth)
        response = await self.client.post('/v1/composio/connect', json={'toolkit': 'not-a-real-toolkit'}, headers=self.auth)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error'], 'unknown_toolkit')

    async def test_connect_initiates_and_returns_the_redirect_url(self):
        from kurt.core.mcp_client import MCPTool
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock,
                   return_value=[MCPTool(name='X', description='', input_schema={})]):
            await self.client.post('/v1/composio/key', json={'key': 'ck_real'}, headers=self.auth)
        fake_response = json.dumps({"data": {"results": {"github": {"redirect_url": "https://connect.composio.dev/link/abc"}}}})
        with patch('kurt.core.mcp_client.call_tool', new_callable=AsyncMock, return_value=fake_response):
            response = await self.client.post('/v1/composio/connect', json={'toolkit': 'github'}, headers=self.auth)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'redirect_url': 'https://connect.composio.dev/link/abc'})

    async def test_connect_surfaces_a_clean_error_when_composio_response_is_unparseable(self):
        from kurt.core.mcp_client import MCPTool
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock,
                   return_value=[MCPTool(name='X', description='', input_schema={})]):
            await self.client.post('/v1/composio/key', json={'key': 'ck_real'}, headers=self.auth)
        with patch('kurt.core.mcp_client.call_tool', new_callable=AsyncMock, return_value='not json'):
            response = await self.client.post('/v1/composio/connect', json={'toolkit': 'github'}, headers=self.auth)
        self.assertEqual(response.status_code, 502)


class ZapierOAuthTests(unittest.IsolatedAsyncioTestCase):
    """Zapier's MCP gateway (https://mcp.zapier.com/api/v1/connect) is a
    full OAuth 2.0 + PKCE resource server (confirmed live against the real
    endpoint), unlike Composio's static key -- see kurt/saas/zapier_oauth.py.
    /v1/zapier/connect starts the flow (state + PKCE verifier stashed via
    Store.create_oauth_pending); /v1/zapier/callback is the unauthenticated
    redirect landing that exchanges the code for tokens."""

    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store = Store(self.tmp.name)
        self.gateway = RecordingGateway()
        self.app = App(self.store, self.gateway, zapier_client_id='test-client-id',
                       zapier_redirect_uri='https://test.example/v1/zapier/callback')
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url='https://test')
        self.addAsyncCleanup(self.client.aclose)
        signup = await self.client.post(
            '/v1/signup', json={'email': 'zapier@example.com', 'password': 'correct horse battery', 'client': 'bearer'})
        self.auth = {'Authorization': 'Bearer ' + signup.json()['token']}

    async def test_status_defaults_to_disconnected(self):
        self.assertEqual((await self.client.get('/v1/zapier/status', headers=self.auth)).json(),
                          {'connected': False, 'tools': []})

    async def test_connect_requires_server_configuration(self):
        unconfigured = App(Store(self.tmp.name), RecordingGateway())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=unconfigured), base_url='https://test') as client:
            signup = await client.post(
                '/v1/signup', json={'email': 'unconfigured@example.com', 'password': 'correct horse battery', 'client': 'bearer'})
            auth = {'Authorization': 'Bearer ' + signup.json()['token']}
            response = await client.post('/v1/zapier/connect', json={}, headers=auth)
        self.assertEqual(response.status_code, 503)

    async def test_connect_returns_a_real_authorize_url(self):
        response = await self.client.post('/v1/zapier/connect', json={}, headers=self.auth)
        self.assertEqual(response.status_code, 200)
        url = response.json()['authorize_url']
        self.assertIn('https://mcp.zapier.com/oauth/authorize', url)
        self.assertIn('client_id=test-client-id', url)
        self.assertIn('code_challenge=', url)

    async def test_callback_rejects_missing_code_or_state(self):
        response = await self.client.get('/v1/zapier/callback', params={'state': 'x'})
        self.assertEqual(response.status_code, 400)

    async def test_callback_rejects_an_unknown_or_expired_state(self):
        response = await self.client.get('/v1/zapier/callback', params={'code': 'abc', 'state': 'never-issued'})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error'], 'invalid_or_expired_state')

    async def test_callback_surfaces_authorization_denied(self):
        response = await self.client.get('/v1/zapier/callback', params={'error': 'access_denied'})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error'], 'zapier_authorization_denied')

    async def test_callback_exchanges_code_and_connects(self):
        from kurt.core.mcp_client import MCPTool
        connect = await self.client.post('/v1/zapier/connect', json={}, headers=self.auth)
        state = connect.json()['authorize_url'].split('state=')[1].split('&')[0]
        fake_tokens = {'access_token': 'at_123', 'refresh_token': 'rt_456', 'expires_in': 3600}
        fake_tools = [MCPTool(name='ZAP_SEND_SLACK_MESSAGE', description='Send a Slack message', input_schema={})]
        with patch('kurt.saas.zapier_oauth.exchange_code', new_callable=AsyncMock, return_value=fake_tokens), \
             patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock, return_value=fake_tools):
            response = await self.client.get('/v1/zapier/callback', params={'code': 'auth-code', 'state': state})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), {'status': 'connected', 'tool_count': 1})
        self.assertEqual((await self.client.get('/v1/zapier/status', headers=self.auth)).json(),
                          {'connected': True, 'tools': [{'name': 'ZAP_SEND_SLACK_MESSAGE', 'description': 'Send a Slack message'}]})

    async def test_callback_state_is_single_use(self):
        from kurt.core.mcp_client import MCPTool
        connect = await self.client.post('/v1/zapier/connect', json={}, headers=self.auth)
        state = connect.json()['authorize_url'].split('state=')[1].split('&')[0]
        with patch('kurt.saas.zapier_oauth.exchange_code', new_callable=AsyncMock,
                   return_value={'access_token': 'at', 'refresh_token': 'rt', 'expires_in': 3600}), \
             patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock,
                   return_value=[MCPTool(name='X', description='', input_schema={})]):
            await self.client.get('/v1/zapier/callback', params={'code': 'auth-code', 'state': state})
            second = await self.client.get('/v1/zapier/callback', params={'code': 'auth-code', 'state': state})
        self.assertEqual(second.status_code, 400)

    async def test_disconnect_clears_tokens(self):
        from kurt.core.mcp_client import MCPTool
        connect = await self.client.post('/v1/zapier/connect', json={}, headers=self.auth)
        state = connect.json()['authorize_url'].split('state=')[1].split('&')[0]
        with patch('kurt.saas.zapier_oauth.exchange_code', new_callable=AsyncMock,
                   return_value={'access_token': 'at', 'refresh_token': 'rt', 'expires_in': 3600}), \
             patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock,
                   return_value=[MCPTool(name='X', description='', input_schema={})]):
            await self.client.get('/v1/zapier/callback', params={'code': 'auth-code', 'state': state})
        deleted = await self.client.delete('/v1/zapier/key', headers=self.auth)
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual((await self.client.get('/v1/zapier/status', headers=self.auth)).json(),
                          {'connected': False, 'tools': []})

    async def test_zapier_tools_are_threaded_into_the_gateway_chat_call(self):
        from kurt.core.mcp_client import MCPTool
        connect = await self.client.post('/v1/zapier/connect', json={}, headers=self.auth)
        state = connect.json()['authorize_url'].split('state=')[1].split('&')[0]
        with patch('kurt.saas.zapier_oauth.exchange_code', new_callable=AsyncMock,
                   return_value={'access_token': 'at_123', 'refresh_token': 'rt_456', 'expires_in': 3600}), \
             patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock,
                   return_value=[MCPTool(name='ZAP_SEND_SLACK_MESSAGE', description='', input_schema={})]):
            await self.client.get('/v1/zapier/callback', params={'code': 'auth-code', 'state': state})
        thread_id = (await self.client.post('/v1/threads', json={}, headers=self.auth)).json()['id']
        await self.client.post(f'/v1/threads/{thread_id}', json={'prompt': 'hi'}, headers=self.auth)
        connections = self.gateway.kwargs_calls[-1]['mcp_connections']
        self.assertEqual(connections[0]['name'], 'zapier')
        self.assertEqual(connections[0]['headers'], {'Authorization': 'Bearer at_123'})
        self.assertEqual(connections[0]['tools'][0]['name'], 'ZAP_SEND_SLACK_MESSAGE')

    async def test_expired_access_token_is_refreshed_transparently(self):
        from kurt.core.mcp_client import MCPTool
        connect = await self.client.post('/v1/zapier/connect', json={}, headers=self.auth)
        state = connect.json()['authorize_url'].split('state=')[1].split('&')[0]
        with patch('kurt.saas.zapier_oauth.exchange_code', new_callable=AsyncMock,
                   return_value={'access_token': 'stale_token', 'refresh_token': 'rt_456', 'expires_in': -10}), \
             patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock,
                   return_value=[MCPTool(name='ZAP_X', description='', input_schema={})]):
            await self.client.get('/v1/zapier/callback', params={'code': 'auth-code', 'state': state})
        thread_id = (await self.client.post('/v1/threads', json={}, headers=self.auth)).json()['id']
        with patch('kurt.saas.zapier_oauth.refresh_access_token', new_callable=AsyncMock,
                   return_value={'access_token': 'fresh_token', 'refresh_token': 'rt_456', 'expires_in': 3600}) as refresh_mock:
            await self.client.post(f'/v1/threads/{thread_id}', json={'prompt': 'hi'}, headers=self.auth)
        refresh_mock.assert_awaited_once_with('test-client-id', 'rt_456')
        connections = self.gateway.kwargs_calls[-1]['mcp_connections']
        self.assertEqual(connections[0]['headers'], {'Authorization': 'Bearer fresh_token'})


class N8nConnectionTests(unittest.IsolatedAsyncioTestCase):
    """Unlike Composio/Zapier, n8n has no single hosted MCP gateway -- each
    tenant exposes their own via an MCP Server Trigger node in their own
    n8n instance (http(s)://<their-host>/mcp/<path>, optional Bearer auth).
    So /v1/n8n/connect is bring-your-own URL *and* token: it SSRF-checks the
    URL (kurt.core.web_browse.validate_public_url) before probing it."""

    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store = Store(self.tmp.name)
        self.gateway = RecordingGateway()
        self.app = App(self.store, self.gateway)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url='https://test')
        self.addAsyncCleanup(self.client.aclose)
        signup = await self.client.post(
            '/v1/signup', json={'email': 'n8n@example.com', 'password': 'correct horse battery', 'client': 'bearer'})
        self.auth = {'Authorization': 'Bearer ' + signup.json()['token']}

    async def test_status_defaults_to_disconnected(self):
        self.assertEqual((await self.client.get('/v1/n8n/status', headers=self.auth)).json(), {'connected': False})

    async def test_a_private_or_local_url_is_rejected_before_probing(self):
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock) as probe:
            response = await self.client.post(
                '/v1/n8n/connect', json={'url': 'http://127.0.0.1:5678/mcp/abc', 'token': ''}, headers=self.auth)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error'], 'n8n_url_rejected')
        probe.assert_not_called()

    async def test_saving_an_unreachable_url_is_rejected_and_nothing_persists(self):
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock, side_effect=RuntimeError('boom')):
            response = await self.client.post(
                '/v1/n8n/connect', json={'url': 'https://example.com/mcp/abc', 'token': ''}, headers=self.auth)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error'], 'invalid_n8n_connection')
        self.assertEqual((await self.client.get('/v1/n8n/status', headers=self.auth)).json(), {'connected': False})

    async def test_connecting_with_a_bearer_token_probes_and_persists_tool_schemas(self):
        from kurt.core.mcp_client import MCPConnection, MCPTool
        fake_tools = [MCPTool(name='Custom_n8n_Workflow_Tool', description='Run my workflow', input_schema={})]
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock, return_value=fake_tools) as probe:
            response = await self.client.post(
                '/v1/n8n/connect', json={'url': 'https://example.com/mcp/abc', 'token': 'n8n-secret'},
                headers=self.auth)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'connected', 'tool_count': 1})
        self.assertEqual((await self.client.get('/v1/n8n/status', headers=self.auth)).json(), {'connected': True})
        conn: MCPConnection = probe.call_args[0][0]
        self.assertEqual(conn.url, 'https://example.com/mcp/abc')
        self.assertEqual(conn.headers, {'Authorization': 'Bearer n8n-secret'})

    async def test_connecting_without_a_token_sends_no_authorization_header(self):
        from kurt.core.mcp_client import MCPConnection, MCPTool
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock,
                   return_value=[MCPTool(name='X', description='', input_schema={})]) as probe:
            await self.client.post('/v1/n8n/connect', json={'url': 'https://example.com/mcp/abc'}, headers=self.auth)
        conn: MCPConnection = probe.call_args[0][0]
        self.assertEqual(conn.headers, {})

    async def test_disconnect_clears_the_connection(self):
        from kurt.core.mcp_client import MCPTool
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock,
                   return_value=[MCPTool(name='X', description='', input_schema={})]):
            await self.client.post('/v1/n8n/connect', json={'url': 'https://example.com/mcp/abc'}, headers=self.auth)
        deleted = await self.client.delete('/v1/n8n/key', headers=self.auth)
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual((await self.client.get('/v1/n8n/status', headers=self.auth)).json(), {'connected': False})

    async def test_connected_tools_are_threaded_into_the_gateway_chat_call(self):
        from kurt.core.mcp_client import MCPTool
        with patch('kurt.core.mcp_client.probe_connection', new_callable=AsyncMock,
                   return_value=[MCPTool(name='Custom_n8n_Workflow_Tool', description='', input_schema={})]):
            await self.client.post(
                '/v1/n8n/connect', json={'url': 'https://example.com/mcp/abc', 'token': 'n8n-secret'},
                headers=self.auth)
        thread_id = (await self.client.post('/v1/threads', json={}, headers=self.auth)).json()['id']
        await self.client.post(f'/v1/threads/{thread_id}', json={'prompt': 'hi'}, headers=self.auth)
        connections = self.gateway.kwargs_calls[-1]['mcp_connections']
        self.assertEqual(connections[0]['name'], 'n8n')
        self.assertEqual(connections[0]['url'], 'https://example.com/mcp/abc')
        self.assertEqual(connections[0]['headers'], {'Authorization': 'Bearer n8n-secret'})
        self.assertEqual(connections[0]['tools'][0]['name'], 'Custom_n8n_Workflow_Tool')


class CatalogAndConnectorsTests(unittest.IsolatedAsyncioTestCase):
    """Read-only browse/search over the two existing CLI catalogs: 30,000
    native CSV/JSON workflow recipes (runtime.search(), already usable via
    the search_native/inspect_native hosted chat tools) and ~6,600 reference
    app/service names from kurt/skills/*.py's `*_DOMAINS` dicts (a directory
    only -- none of these are wired into chat; using one for real needs its
    own API key/OAuth)."""

    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store = Store(self.tmp.name)
        self.app = App(self.store, FakeGateway())
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url='https://test')
        self.addAsyncCleanup(self.client.aclose)
        signup = await self.client.post(
            '/v1/signup', json={'email': 'catalog@example.com', 'password': 'correct horse battery', 'client': 'bearer'})
        self.auth = {'Authorization': 'Bearer ' + signup.json()['token']}

    async def test_catalog_search_finds_native_workflows(self):
        response = await self.client.post(
            '/v1/catalog', json={'query': 'shopee gross_sales', 'kind': 'skill', 'limit': 5}, headers=self.auth)
        self.assertEqual(response.status_code, 200)
        items = response.json()['items']
        self.assertGreater(len(items), 0)
        self.assertTrue(all(item['kind'] == 'skill' for item in items))

    async def test_catalog_rejects_invalid_kind(self):
        response = await self.client.post('/v1/catalog', json={'kind': 'not-a-kind'}, headers=self.auth)
        self.assertEqual(response.status_code, 400)

    async def test_connectors_search_finds_known_names_and_respects_limit(self):
        response = await self.client.post('/v1/connectors', json={'query': 'github', 'limit': 3}, headers=self.auth)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertLessEqual(len(body['items']), 3)
        self.assertGreater(body['total'], 0)
        self.assertTrue(all({'name', 'category', 'module'} == set(item) for item in body['items']))

    async def test_connectors_empty_query_returns_a_bounded_page_of_the_full_directory(self):
        response = await self.client.post('/v1/connectors', json={}, headers=self.auth)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertGreater(body['total'], 1000)
        self.assertEqual(len(body['items']), 50)  # default limit

    async def test_connectors_include_n8n_integrations(self):
        response = await self.client.post('/v1/connectors', json={'query': 'n8n_integrations', 'limit': 5}, headers=self.auth)
        items = response.json()['items']
        self.assertGreater(len(items), 0)
        self.assertTrue(all(item['module'] == 'n8n' for item in items))

    async def test_connectors_page_without_overlap(self):
        first = (await self.client.post('/v1/connectors', json={'limit': 50, 'offset': 0}, headers=self.auth)).json()
        second = (await self.client.post('/v1/connectors', json={'limit': 50, 'offset': 50}, headers=self.auth)).json()
        self.assertEqual(first['total'], second['total'])
        first_keys = {(i['name'], i['category'], i['module']) for i in first['items']}
        second_keys = {(i['name'], i['category'], i['module']) for i in second['items']}
        self.assertEqual(first_keys & second_keys, set())


class MemoryTests(unittest.IsolatedAsyncioTestCase):
    """Persistent per-account memory (kurt/persona/memory.md's hosted
    equivalent): always-on, injected into every real chat turn -- unlike
    skill_id, which is an explicit per-turn override."""

    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store = Store(self.tmp.name)
        self.gateway = RecordingGateway()
        self.app = App(self.store, self.gateway)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url='https://test')
        self.addAsyncCleanup(self.client.aclose)
        signup = await self.client.post(
            '/v1/signup', json={'email': 'memtest@example.com', 'password': 'correct horse battery', 'client': 'bearer'})
        self.auth = {'Authorization': 'Bearer ' + signup.json()['token']}

    async def test_defaults_to_empty_then_round_trips(self):
        self.assertEqual((await self.client.get('/v1/memory', headers=self.auth)).json(), {'text': ''})
        saved = await self.client.post('/v1/memory', json={'text': 'Gusto ng Taglish, Mac user.'}, headers=self.auth)
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(
            (await self.client.get('/v1/memory', headers=self.auth)).json(), {'text': 'Gusto ng Taglish, Mac user.'})

    async def test_oversized_memory_rejected(self):
        response = await self.client.post('/v1/memory', json={'text': 'x' * 4001}, headers=self.auth)
        self.assertEqual(response.status_code, 400)

    async def test_saved_memory_is_injected_into_every_chat_turn(self):
        await self.client.post('/v1/memory', json={'text': 'Gusto ng Taglish, Mac user.'}, headers=self.auth)
        thread_id = (await self.client.post('/v1/threads', json={}, headers=self.auth)).json()['id']
        await self.client.post(f'/v1/threads/{thread_id}', json={'prompt': 'hi'}, headers=self.auth)
        sent = self.gateway.calls[-1]
        self.assertEqual(sent[0]['role'], 'system')
        self.assertIn('Gusto ng Taglish, Mac user.', sent[0]['content'])

    async def test_no_memory_means_no_injected_system_message(self):
        thread_id = (await self.client.post('/v1/threads', json={}, headers=self.auth)).json()['id']
        await self.client.post(f'/v1/threads/{thread_id}', json={'prompt': 'hi'}, headers=self.auth)
        sent = self.gateway.calls[-1]
        self.assertEqual([m['role'] for m in sent], ['user'])

    async def test_memory_and_skill_can_both_be_injected_in_the_right_order(self):
        from kurt.skills.manager import BUILTIN_SKILLS
        await self.client.post('/v1/memory', json={'text': 'Mac user.'}, headers=self.auth)
        thread_id = (await self.client.post('/v1/threads', json={}, headers=self.auth)).json()['id']
        await self.client.post(
            f'/v1/threads/{thread_id}', json={'prompt': 'hi', 'skill_id': 'tiktok'}, headers=self.auth)
        sent = self.gateway.calls[-1]
        self.assertIn('Mac user.', sent[0]['content'])
        self.assertEqual(sent[1]['content'], BUILTIN_SKILLS['tiktok']['system_prompt'])
        self.assertEqual(sent[-1]['content'], 'hi')

    async def test_memory_is_scoped_to_the_authenticated_tenant(self):
        await self.client.post('/v1/memory', json={'text': 'Secret fact.'}, headers=self.auth)
        other_signup = await self.client.post(
            '/v1/signup', json={'email': 'other-mem@example.com', 'password': 'correct horse battery', 'client': 'bearer'})
        other_auth = {'Authorization': 'Bearer ' + other_signup.json()['token']}
        self.assertEqual((await self.client.get('/v1/memory', headers=other_auth)).json(), {'text': ''})


class ThreadsTests(unittest.IsolatedAsyncioTestCase):
    """Multi-conversation history: /v1/threads list/create/rename/delete,
    and /v1/threads/<id> as a named sibling of the legacy singular
    /v1/conversation (which is just the thread whose id == tenant id)."""

    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store = Store(self.tmp.name)
        self.app = App(self.store, FakeGateway())
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url='https://test')
        self.addAsyncCleanup(self.client.aclose)
        signup = await self.client.post(
            '/v1/signup', json={'email': 'threads@example.com', 'password': 'correct horse battery', 'client': 'bearer'})
        self.auth = {'Authorization': 'Bearer ' + signup.json()['token']}

    async def test_listing_lazily_creates_the_default_thread(self):
        listed = await self.client.get('/v1/threads', headers=self.auth)
        self.assertEqual(listed.status_code, 200)
        threads = listed.json()['threads']
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0]['title'], 'Default')

    async def test_default_thread_shares_storage_with_legacy_conversation_route(self):
        await self.client.post('/v1/conversation', json={'prompt': 'From legacy route'}, headers=self.auth)
        default_id = (await self.client.get('/v1/threads', headers=self.auth)).json()['threads'][0]['id']
        via_thread = await self.client.get(f'/v1/threads/{default_id}', headers=self.auth)
        self.assertEqual(via_thread.status_code, 200)
        self.assertEqual([m['content'] for m in via_thread.json()['messages']], ['From legacy route', 'From legacy route'])

    async def test_create_send_and_list_shows_most_recently_updated_first(self):
        created = await self.client.post('/v1/threads', json={'title': 'Planning'}, headers=self.auth)
        self.assertEqual(created.status_code, 200)
        thread_id = created.json()['id']
        sent = await self.client.post(f'/v1/threads/{thread_id}', json={'prompt': 'Hello there'}, headers=self.auth)
        self.assertEqual(sent.status_code, 200, sent.text)
        self.assertEqual(sent.json()['messages'][0]['content'], 'Hello there')
        listed = (await self.client.get('/v1/threads', headers=self.auth)).json()['threads']
        self.assertEqual(listed[0]['id'], thread_id)

    async def test_untitled_thread_auto_titles_from_first_message(self):
        created = await self.client.post('/v1/threads', json={}, headers=self.auth)
        thread_id = created.json()['id']
        await self.client.post(
            f'/v1/threads/{thread_id}', json={'prompt': 'What is the capital of France?'}, headers=self.auth)
        listed = (await self.client.get('/v1/threads', headers=self.auth)).json()['threads']
        self.assertEqual(next(t for t in listed if t['id'] == thread_id)['title'], 'What is the capital of France?')

    async def test_rename_and_delete(self):
        thread_id = (await self.client.post('/v1/threads', json={}, headers=self.auth)).json()['id']
        renamed = await self.client.post(f'/v1/threads/{thread_id}/rename', json={'title': 'Renamed'}, headers=self.auth)
        self.assertEqual(renamed.status_code, 200)
        listed = (await self.client.get('/v1/threads', headers=self.auth)).json()['threads']
        self.assertEqual(next(t for t in listed if t['id'] == thread_id)['title'], 'Renamed')
        deleted = await self.client.delete(f'/v1/threads/{thread_id}', headers=self.auth)
        self.assertEqual(deleted.status_code, 200)
        listed_after = (await self.client.get('/v1/threads', headers=self.auth)).json()['threads']
        self.assertNotIn(thread_id, [t['id'] for t in listed_after])

    async def test_another_tenant_cannot_read_rename_or_delete_a_foreign_thread(self):
        thread_id = (await self.client.post('/v1/threads', json={}, headers=self.auth)).json()['id']
        other_signup = await self.client.post(
            '/v1/signup', json={'email': 'other-thread@example.com', 'password': 'correct horse battery', 'client': 'bearer'})
        other_auth = {'Authorization': 'Bearer ' + other_signup.json()['token']}
        self.assertEqual((await self.client.get(f'/v1/threads/{thread_id}', headers=other_auth)).status_code, 404)
        self.assertEqual(
            (await self.client.post(f'/v1/threads/{thread_id}', json={'prompt': 'hi'}, headers=other_auth)).status_code, 404)
        self.assertEqual(
            (await self.client.post(f'/v1/threads/{thread_id}/rename', json={'title': 'x'}, headers=other_auth)).status_code, 404)
        self.assertEqual((await self.client.delete(f'/v1/threads/{thread_id}', headers=other_auth)).status_code, 404)

    async def test_deleting_an_unmaterialized_default_thread_is_a_no_op_not_a_404(self):
        default_id = (await self.client.get('/v1/me', headers=self.auth)).json()['tenant']['id']
        deleted = await self.client.delete(f'/v1/threads/{default_id}', headers=self.auth)
        self.assertEqual(deleted.status_code, 200)


class DeviceAPITests(unittest.IsolatedAsyncioTestCase):
    """Route-level coverage for Web<->CLI device pairing: pair-code issuance,
    the unauthenticated code-exchange, and the long-poll dispatch/result
    round trip, mirroring APITests'/AuthTests' App+ASGITransport pattern."""

    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store = Store(self.tmp.name)
        self.tenant, self.token = self.store.grant('starter')
        self.app = App(self.store, FakeGateway())
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url='https://test')
        self.addAsyncCleanup(self.client.aclose)

    def auth(self, token=None): return {'Authorization': 'Bearer ' + (token or self.token)}

    async def _pair(self, label='CLI on test-host'):
        code = self.store.create_pairing_code(self.tenant)
        response = await self.client.post('/v1/devices/pair', json={'code': code, 'label': label})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        return body['device_id'], body['token']

    async def test_pair_code_requires_tenant_auth_and_exchange_is_single_use(self):
        no_auth = await self.client.post('/v1/devices/pair-code')
        self.assertEqual(no_auth.status_code, 401)
        issued = await self.client.post('/v1/devices/pair-code', headers=self.auth())
        self.assertEqual(issued.status_code, 200)
        code = issued.json()['code']
        self.assertRegex(code, r'^\d{6}$')
        first = await self.client.post('/v1/devices/pair', json={'code': code, 'label': 'laptop'})
        self.assertEqual(first.status_code, 200)
        self.assertTrue(first.json()['token'].startswith('kurt_live_'))
        second = await self.client.post('/v1/devices/pair', json={'code': code, 'label': 'laptop'})
        self.assertEqual(second.status_code, 400)

    async def test_pair_rejects_malformed_payloads(self):
        for payload in ({'code': '123456'}, {'code': 'abcdef', 'label': 'x'}, {'code': '123456', 'label': ''}):
            response = await self.client.post('/v1/devices/pair', json=payload)
            self.assertEqual(response.status_code, 400)

    async def test_list_and_unpair_device(self):
        device_id, device_token = await self._pair()
        listed = await self.client.get('/v1/devices', headers=self.auth())
        self.assertEqual([d['id'] for d in listed.json()['devices']], [device_id])
        unpaired = await self.client.delete('/v1/devices/' + device_id, headers=self.auth())
        self.assertEqual(unpaired.status_code, 200)
        self.assertEqual((await self.client.get('/v1/devices', headers=self.auth())).json()['devices'], [])
        still_using_it = await self.client.get('/v1/devices/poll', headers=self.auth(device_token))
        self.assertEqual(still_using_it.status_code, 401)

    async def test_action_dispatch_poll_and_result_round_trip(self):
        device_id, device_token = await self._pair()
        enqueue = await self.client.post(f'/v1/devices/{device_id}/actions', headers=self.auth(), json={'task': 'open Notes'})
        self.assertEqual(enqueue.status_code, 200)
        action_id = enqueue.json()['action_id']
        busy = await self.client.post(f'/v1/devices/{device_id}/actions', headers=self.auth(), json={'task': 'open Safari'})
        self.assertEqual(busy.status_code, 409)
        # The action is already pending, so claim_pending_action resolves on
        # the very first check inside the route -- no 25s wait in this test.
        polled = await self.client.get('/v1/devices/poll', headers=self.auth(device_token))
        self.assertEqual(polled.status_code, 200)
        self.assertEqual(polled.json()['action'], {'id': action_id, 'task': 'open Notes'})
        reported = await self.client.post(f'/v1/devices/actions/{action_id}/result', headers=self.auth(device_token),
                                          json={'status': 'done', 'result': {'content': 'opened'}})
        self.assertEqual(reported.status_code, 200)
        status = await self.client.get(f'/v1/devices/actions/{action_id}', headers=self.auth())
        self.assertEqual(status.json()['action']['status'], 'done')
        self.assertEqual(status.json()['action']['result'], {'content': 'opened'})
        # A different tenant's token can never see this action or this device's queue.
        _, other_token = self.store.grant('starter')
        self.assertEqual((await self.client.get(f'/v1/devices/actions/{action_id}', headers=self.auth(other_token))).status_code, 404)

    async def test_result_requires_a_device_token_not_a_tenant_token(self):
        device_id, _ = await self._pair()
        await self.client.post(f'/v1/devices/{device_id}/actions', headers=self.auth(), json={'task': 'open Notes'})
        polled = await self.client.get('/v1/devices/poll', headers=self.auth())  # tenant token, not device token
        self.assertEqual(polled.status_code, 401)

    async def test_preflight_allows_delete_for_unpair(self):
        app = App(self.store, FakeGateway(), allowed_origin='https://app.example')
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='https://test') as client:
            response = await client.options('/v1/devices/x', headers={'Origin': 'https://app.example'})
        self.assertIn('DELETE', response.headers['access-control-allow-methods'])


class StoreAuthTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store = Store(self.tmp.name)

    def test_rate_limit_blocks_after_threshold_and_resets_next_window(self):
        for _ in range(3):
            self.store.check_rate_limit('k', 3600, 3)
        with self.assertRaises(Denied) as denied:
            self.store.check_rate_limit('k', 3600, 3)
        self.assertEqual(denied.exception.code, 'rate_limited')
        with self.store.db() as db:
            db.execute("UPDATE auth_counters SET window='3600:0'")
        self.store.check_rate_limit('k', 3600, 3)  # old window pruned, fresh count

    def test_issue_token_cannot_outlive_subscription(self):
        tenant, _ = self.store.grant('starter', days=1)
        token = self.store.issue_token(tenant, days=30)
        identity = self.store.identity(token)
        self.assertLessEqual(identity['active_until'], time.time() + 86400 + 5)

    def test_issue_token_rejects_unknown_tenant(self):
        with self.assertRaises(Denied):
            self.store.issue_token('not-a-real-tenant')


class CreateAppTests(unittest.TestCase):
    """create_app() is the real uvicorn entrypoint (deploy/saas/kurt-api.service
    runs it directly) and had zero coverage; APITests only exercises App()
    built by hand with a synthetic https scheme, which would never have
    caught require_https defaulting to True with no documented way off it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.env = {"KURT_SAAS_STATE_DIR": self.tmp.name}

    def test_defaults_to_requiring_https(self):
        with patch.dict(os.environ, self.env, clear=True):
            from kurt.saas.app import create_app
            app = create_app()
        self.assertTrue(app.require_https)

    def test_dev_opt_out_disables_https_requirement(self):
        with patch.dict(os.environ, {**self.env, "KURT_SAAS_DEV_INSECURE_HTTP": "1"}, clear=True):
            from kurt.saas.app import create_app
            app = create_app()
        self.assertFalse(app.require_https)

    def test_missing_state_dir_fails_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            from kurt.saas.app import create_app
            with self.assertRaises(RuntimeError):
                create_app()


class RunnerTests(unittest.TestCase):
    def test_image_must_be_digest_pinned(self):
        for image in ('image:latest','image; cat /etc/passwd',''):
            with self.assertRaises(ValueError): IsolatedRunner(image)

    def test_no_mounts_secrets_host_network_or_custom_entrypoint(self):
        runner=IsolatedRunner(IMAGE)
        args=runner.create_args('kurt-job-fixed')
        for flag in ('--runtime=runsc','--network=none','--read-only','--cap-drop=ALL','--user=10001:10001','--pull=never','--memory=256m','--pids-limit=64'):
            self.assertIn(flag,args)
        self.assertFalse(any(arg.startswith(('--volume','--mount','--privileged','--publish')) for arg in args))
        self.assertNotIn('GROQ_API_KEY',str(args))
        self.assertEqual(args[-3:], [IMAGE,'-m','kurt.saas.worker'])

    def test_unsupported_host_fails_closed(self):
        with patch('kurt.saas.runner.platform.system',return_value='Darwin'):
            with self.assertRaises(WorkerUnavailable): IsolatedRunner(IMAGE).run({'capability_id':CAPABILITY,'rows':[{'x':1}]})

    def test_missing_runtime_or_resource_controllers_fail_closed(self):
        runner=IsolatedRunner(IMAGE)
        data={'Runtimes':{'runsc':{'path':'runsc'}},'OSType':'linux','CgroupVersion':'2','SecurityOptions':['name=rootless'],'MemoryLimit':True,'CpuCfsQuota':True,'PidsLimit':True}
        for broken in ({**data,'Runtimes':{}},{**data,'SecurityOptions':[]},{**data,'MemoryLimit':False},{**data,'CgroupVersion':'1'}):
            with patch('kurt.saas.runner.platform.system',return_value='Linux'),patch('kurt.saas.runner.shutil.which',return_value='/usr/bin/docker'),patch.object(runner,'_control',return_value=SimpleNamespace(returncode=0,stdout=json.dumps(broken))):
                with self.assertRaises(WorkerUnavailable):runner.preflight('/tmp')

    def test_timeout_removes_container(self):
        runner=IsolatedRunner(IMAGE)
        with patch.object(runner,'preflight'),patch.object(runner,'_control',return_value=SimpleNamespace(returncode=0)) as control,patch.object(runner,'_attached',side_effect=WorkerUnavailable('deadline')):
            with self.assertRaises(WorkerUnavailable):runner.run({'capability_id':CAPABILITY,'rows':[{'x':1}]})
        self.assertEqual(control.call_args.args[1][:2],['rm','--force'])

    def test_worker_executes_real_native_recipe_without_site_packages(self):
        from kurt.capabilities.runtime import domain_pack
        from kurt.capabilities.engine import sample_rows
        rows=sample_rows(domain_pack('shopee-orders')['profile'])
        with tempfile.TemporaryDirectory() as home:
            response=subprocess.run([sys.executable,'-S','-m','kurt.saas.worker'],input=json.dumps({'capability_id':CAPABILITY,'rows':rows}),capture_output=True,text=True,timeout=15,
                                    env={'PATH':os.defpath,'HOME':home,'PYTHONPATH':str(Path(__file__).resolve().parents[1])})
        self.assertEqual(response.returncode,0,response.stderr)
        result=json.loads(response.stdout)
        self.assertEqual(result['id'],CAPABILITY)
        self.assertNotIn('error',result)


if __name__=='__main__':unittest.main()
