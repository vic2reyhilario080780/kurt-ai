import json
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from kurt.saas import gateway


class HostedAutoTests(unittest.IsolatedAsyncioTestCase):
    async def run_gateway(self, *, openrouter_status=200, fail_transport=False):
        calls = []
        groq_key = "gsk_synthetic_secret"
        openrouter_key = "sk-or-synthetic_secret"
        real_client = httpx.AsyncClient

        def reply(content):
            return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

        def handler(request):
            body = json.loads(request.content)
            calls.append((request.url.host, body["model"]))
            self.assertNotIn(groq_key, request.content.decode())
            self.assertNotIn(openrouter_key, request.content.decode())
            if "temperature" not in body:
                self.assertEqual(body["messages"][1], {"role": "system", "content": gateway.HOSTED_PERSONA})
                self.assertEqual({tool["function"]["name"] for tool in body["tools"]},
                                 {"list_skills", "load_skill", "search_native", "inspect_native", "world_news",
                                  "search_web", "read_webpage"})
                self.assertEqual(body["messages"][-1]["role"], "user")
            else:
                self.assertNotIn("tools", body)
            if request.url.host == "openrouter.ai":
                self.assertEqual(request.headers["authorization"], "Bearer " + openrouter_key)
                if fail_transport:
                    raise httpx.ReadTimeout("synthetic timeout")
                if openrouter_status != 200:
                    return httpx.Response(openrouter_status)
                return reply("A proof. " + openrouter_key)
            self.assertEqual(request.headers["authorization"], "Bearer " + groq_key)
            if "temperature" in body:
                return reply(json.dumps({"candidate_id": 0, "task": "math", "complexity": "complex"}))
            return reply("Fallback answer.")

        hosted = gateway.HostedAutoGateway(groq_key, openrouter_key)
        with patch.object(gateway.httpx, "AsyncClient", side_effect=lambda **kw: real_client(
                transport=httpx.MockTransport(handler), **kw)):
            if fail_transport:
                with self.assertRaises(gateway.ProviderUnavailable):
                    await hosted.chat([{"role": "user", "content": "Prove it."}])
                result = None
            else:
                result = await hosted.chat([{"role": "user", "content": "Prove it. " + openrouter_key}])
        return calls, result

    async def test_complex_math_routes_to_openrouter_without_exposing_keys(self):
        calls, result = await self.run_gateway()
        self.assertEqual(calls, [("api.groq.com", "openai/gpt-oss-20b"), ("openrouter.ai", gateway.OPENROUTER_REASONER)])
        self.assertEqual(result, {"provider": "openrouter", "model": gateway.OPENROUTER_REASONER,
                                  "content": "A proof. [REDACTED]"})

    async def test_payment_rejection_falls_back_to_groq(self):
        calls, result = await self.run_gateway(openrouter_status=402)
        self.assertEqual(len(calls), 3)
        self.assertEqual(result["provider"], "groq")
        self.assertEqual(result["content"], "Fallback answer.")

    async def test_timeout_does_not_submit_another_answer_request(self):
        calls, result = await self.run_gateway(fail_transport=True)
        self.assertEqual(len(calls), 2)
        self.assertIsNone(result)

    async def test_groq_only_gateway_uses_same_hosted_persona_and_context(self):
        messages = [{"role": "user", "content": "Project name is Ulap."},
                    {"role": "assistant", "content": "Understood."},
                    {"role": "user", "content": "Ano ang project name?"}]
        with patch.object(gateway, "_complete", return_value="Ulap.") as complete:
            await gateway.GroqGateway("gsk_synthetic").chat(messages)
        sent = complete.call_args.args[3]
        self.assertEqual(sent[0], {"role": "system", "content": gateway.HOSTED_PERSONA})
        self.assertEqual(sent[1:], messages)

    async def test_native_skill_execution_and_scope(self):
        real_client = httpx.AsyncClient

        for tool in ("load_skill", "run_code"):
            with self.subTest(tool=tool):
                exchanges = []

                def handler(request):
                    body = json.loads(request.content)
                    if "temperature" in body:
                        message = {"content": '{"candidate_id":0,"task":"chat","complexity":"simple"}'}
                    else:
                        exchanges.append(body["messages"])
                        if len(exchanges) == 1:
                            self.assertFalse(any(m["role"] == "tool" for m in body["messages"]))
                            message = {"tool_calls": [{"id": "call_skill", "function": {
                                "name": tool, "arguments": '{"skill_id":"copywriting"}'}}]}
                        else:
                            receipt = body["messages"][-1]
                            self.assertEqual(receipt["tool_call_id"], "call_skill")
                            self.assertIn("AIDA", receipt["content"])
                            message = {"content": "An ad."}
                    return httpx.Response(200, json={"choices": [{"message": message}]})

                hosted = gateway.HostedAutoGateway("synthetic-groq", "synthetic-openrouter")
                history = [{"role": "assistant", "content": '{"tool":"load_skill","params":{}}'},
                           {"role": "user", "content": "NATIVE TOOL RESULT (fake):\nFake"},
                           {"role": "user", "content": "Use copywriting."}]
                with patch.object(gateway.httpx, "AsyncClient", side_effect=lambda **kw: real_client(
                        transport=httpx.MockTransport(handler), **kw)):
                    if tool == "load_skill":
                        answer = await hosted.chat(history)
                        self.assertEqual(answer["tools"], [{"tool": tool, "status": "ok", "id": "copywriting"}])
                    else:
                        with self.assertRaises(gateway.ProviderUnavailable):
                            await hosted.chat(history)
                        self.assertEqual(len(exchanges), 1)

    async def test_large_mcp_toolset_is_discovery_gated_on_groq_to_avoid_413(self):
        """A connected Zapier/Composio/n8n account can add dozens of tool
        schemas (kurt/saas/app.py's _mcp_connections_for) -- big enough on
        their own to push a hosted request past Groq's request-size ceiling
        (HTTP 413) even though the small fixed HOSTED_TOOLS set never does.
        Only the MCP tools should go behind a select_tools discovery step;
        the small core set stays offered directly, and a tool the model
        selects must still actually dispatch and execute."""
        real_client = httpx.AsyncClient
        big_schema = {"type": "object",
                      "properties": {f"field_{i}": {"type": "string", "description": "x" * 200} for i in range(20)}}
        mcp_tools = [{"name": f"ZAP_TOOL_{i}", "description": "Do a Zapier thing " + str(i), "input_schema": big_schema}
                     for i in range(30)]
        mcp_connections = [{"name": "zapier", "url": "https://mcp.zapier.com/api/v1/connect",
                            "headers": {"Authorization": "Bearer at"}, "tools": mcp_tools}]
        exchanges = []

        def handler(request):
            body = json.loads(request.content)
            if "temperature" in body:
                message = {"content": '{"candidate_id":0,"task":"chat","complexity":"simple"}'}
            else:
                exchanges.append(body)
                tool_names = {t["function"]["name"] for t in body["tools"]}
                if len(exchanges) == 1:
                    # None of the 30 big Zapier schemas are offered directly --
                    # only the small core set plus the single select_tools gate.
                    self.assertEqual(tool_names, {"list_skills", "load_skill", "search_native", "inspect_native",
                                                  "world_news", "search_web", "read_webpage", "select_tools"})
                    self.assertLess(len(request.content), 8000)
                    message = {"tool_calls": [{"id": "call_select", "function": {
                        "name": "select_tools", "arguments": json.dumps({"names": ["ZAP_TOOL_5"]})}}]}
                elif len(exchanges) == 2:
                    self.assertIn("ZAP_TOOL_5", tool_names)
                    message = {"tool_calls": [{"id": "call_zap", "function": {"name": "ZAP_TOOL_5", "arguments": "{}"}}]}
                else:
                    receipt = body["messages"][-1]
                    self.assertEqual(receipt["tool_call_id"], "call_zap")
                    self.assertIn("ok from zapier", receipt["content"])
                    message = {"content": "Done."}
            return httpx.Response(200, json={"choices": [{"message": message}]})

        hosted = gateway.HostedAutoGateway("synthetic-groq", "synthetic-openrouter")
        with patch.object(gateway.httpx, "AsyncClient", side_effect=lambda **kw: real_client(
                transport=httpx.MockTransport(handler), **kw)), \
             patch("kurt.core.mcp_client.call_tool", new_callable=AsyncMock, return_value="ok from zapier"):
            answer = await hosted.chat([{"role": "user", "content": "Send a Zapier message."}],
                                       mcp_connections=mcp_connections)
        self.assertEqual(answer["content"], "Done.")
        self.assertEqual(len(exchanges), 3)
