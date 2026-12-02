"""Provider key custody: only this control-plane client authenticates upstream."""
import asyncio
import json
import logging
import httpx
from .protocol import MAX_OUTPUT, scrub

MODELS = {"openai/gpt-oss-20b", "llama-3.3-70b-versatile"}
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_FAST = "openai/gpt-oss-120b"
OPENROUTER_REASONER = "anthropic/claude-sonnet-5.5"
HOSTED_PERSONA = (
    "You are Kurt, the AI assistant in the hosted Kurt app. When asked who you are or what your name is, "
    "introduce yourself as Kurt. If asked which underlying model is in use, distinguish the model from the "
    "assistant's name and report the model only when known. Match the user's language, including Tagalog or "
    "Taglish. Use the conversation supplied with the current request. This hosted text chat has no access "
    "to the user's local Kurt history, files, desktop, or connectors. Use declared tools when available. "
    "Base claims about actions on actual tool results."
)


class ProviderUnavailable(RuntimeError):
    def __init__(self, message, *, rejected=False):
        super().__init__(message)
        self.rejected = rejected


async def _complete(endpoint, key, model, messages, *, max_tokens, secrets, temperature=None,
                    native_tools=None):
    if native_tools:
        from kurt.capabilities.bridge import function_history

        messages = function_history(messages, native_tools)
    payload = {"model": model, "messages": scrub(messages, secrets),
               "max_tokens": max_tokens, "stream": False}
    if native_tools:
        payload.update(tools=native_tools, tool_choice="auto", parallel_tool_calls=False)
    if temperature is not None:
        payload["temperature"] = temperature
    try:
        async with httpx.AsyncClient(timeout=45, follow_redirects=False, trust_env=False) as client:
            async with client.stream("POST", endpoint,
                    headers={"Authorization": "Bearer " + key}, json=payload) as response:
                response.raise_for_status()
                raw = bytearray()
                async for chunk in response.aiter_bytes():
                    raw.extend(chunk)
                    if len(raw) > MAX_OUTPUT:
                        raise ValueError("Provider response exceeded limit")
        message = json.loads(raw)["choices"][0]["message"]
        if native_tools and message.get("tool_calls"):
            call, = message["tool_calls"]
            function = call["function"]
            name = function["name"]
            params = json.loads(function["arguments"])
            if name not in {tool["function"]["name"] for tool in native_tools} or not isinstance(params, dict):
                raise ValueError("Invalid hosted tool call")
            return json.dumps(scrub({"tool": name, "params": params, "call_id": call["id"]}, secrets))
        content = message["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Invalid provider content")
        return scrub(content, secrets)
    except httpx.HTTPStatusError as exc:
        logging.getLogger(__name__).warning("Hosted model %s returned HTTP %s", model, exc.response.status_code)
        # 413 means this provider's own request-size ceiling was hit -- with
        # bring-your-own MCP tools (Zapier/Composio/n8n) now able to add dozens
        # of tool schemas to native_tools, a tenant's connected toolset alone
        # can push a request over Groq's limit even though it's well within
        # OpenRouter's, so the other candidate is worth a retry rather than a
        # hard failure.
        rejected = exc.response.status_code in (401, 402, 403, 404, 413, 429)
        raise ProviderUnavailable("Provider request failed", rejected=rejected) from None
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError, OSError):
        raise ProviderUnavailable("Provider request failed") from None


class GroqGateway:
    def __init__(self, key, model="openai/gpt-oss-20b"):
        if not key or model not in MODELS:
            raise ValueError("A server-side Groq key and an approved model are required")
        self._key, self.model = key, model

    async def chat(self, messages, *, mcp_connections=None):
        # No native_tools support on this path, so there's nothing to wire
        # bring-your-own MCP tools into -- accepted only for a uniform
        # gateway.chat() signature.
        messages = [{"role": "system", "content": HOSTED_PERSONA}, *messages]
        content = await _complete(GROQ_URL, self._key, self.model, messages,
                                  max_tokens=1024, secrets=(self._key,))
        return {"model": self.model, "content": content}


class HostedAutoGateway:
    """Run the shared semantic selector against an operator-owned text catalog."""

    supports_native_tools = True
    strict_selection = True

    def __init__(self, groq_key, openrouter_key, groq_model="openai/gpt-oss-20b"):
        if not openrouter_key or (groq_key and groq_model not in MODELS):
            raise ValueError("Hosted Auto requires valid provider configuration")
        self._keys = {"groq": groq_key, "openrouter": openrouter_key}
        specs = [
            ("groq", groq_model, "Fast general text and straightforward math.", False),
            ("openrouter", OPENROUTER_FAST, "General text, coding and math.", False),
            ("openrouter", OPENROUTER_REASONER, "Advanced proofs, coding and multi-step reasoning.", True),
        ]
        self._pool = [
            {"id": number, "provider": provider, "model": model, "description": description,
             "advanced": advanced, "tools": False, "vision": False}
            for number, (provider, model, description, advanced) in enumerate(specs)
            if self._has_key(provider)
        ]
        self._allowed = {(candidate["provider"], candidate["model"]) for candidate in self._pool}

    def _has_key(self, provider):
        return bool(self._keys.get(provider))

    async def route(self, provider, model, messages, *, stream=False, temperature=None, native_tools=None):
        if (provider, model) not in self._allowed:
            raise ProviderUnavailable("Hosted model is unavailable")
        endpoint = GROQ_URL if provider == "groq" else OPENROUTER_URL
        output_limit = 768 if temperature is not None else (5500 if model == OPENROUTER_REASONER else 1600)
        yield await _complete(endpoint, self._keys[provider], model, messages,
                              max_tokens=output_limit, secrets=tuple(self._keys.values()),
                              temperature=temperature, native_tools=native_tools)

    async def _answer(self, target, messages, *, mcp_connections=None):
        from kurt.capabilities.bridge import NativeToolRouter, parse_request

        receipts = []
        mcp_tool_names = {t["name"] for conn in (mcp_connections or []) for t in conn["tools"]}

        def record(name, result):
            if name == "load_skill" and result.get("status") == "ok":
                receipts.append({"tool": name, "status": "ok", "id": result["id"]})
            if name == "world_news":
                receipts.append({"tool": name, "status": result["status"], "source": result["source"]})
            if name in mcp_tool_names:
                content = result.get("content", "") if isinstance(result, dict) else ""
                receipts.append({"tool": name, "status": "error" if content.startswith("❌") else "ok"})

        history = [
            {**message, "content": "Prior assistant text:\n" + message["content"]}
            if message["role"] == "assistant" and parse_request(message["content"]) else message.copy()
            for message in messages
        ]
        router = NativeToolRouter(self, max_tools=4, hosted=True, on_result=record, mcp_connections=mcp_connections)
        content = "".join([chunk async for chunk in router.route(*target, history)])
        return {"content": content, **({"tools": receipts} if receipts else {})}

    async def _answer_with_fallback(self, active, fallback, messages, *, mcp_connections=None):
        try:
            return active, await self._answer(active, messages, mcp_connections=mcp_connections)
        except ProviderUnavailable as exc:
            if not exc.rejected or active == fallback:
                raise
            return fallback, await self._answer(fallback, messages, mcp_connections=mcp_connections)

    async def chat(self, messages, *, mcp_connections=None):
        from kurt.core.auto_routing import select_model
        from kurt.core.orchestrator import TaskAnalysis, TaskType

        messages = scrub(messages, tuple(self._keys.values()))
        baseline = self._pool[0]
        target = baseline["provider"], baseline["model"]
        analysis = TaskAnalysis(TaskType.CHAT, target[1], target[0], "Hosted Auto", target[1], target[0])
        selected = await select_model(self, analysis, messages, eligible_candidates=self._pool)
        active = selected.provider, selected.model
        fallback = selected.fallback_provider, selected.fallback_model
        messages = [{"role": "system", "content": HOSTED_PERSONA}, *messages]
        try:
            active, result = await asyncio.wait_for(
                self._answer_with_fallback(active, fallback, messages, mcp_connections=mcp_connections), 225)
        except asyncio.TimeoutError:
            raise ProviderUnavailable("Hosted answer timed out") from None
        return {"provider": active[0], "model": active[1], **result}
