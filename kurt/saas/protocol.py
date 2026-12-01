"""Strict hosted request formats. No paths, commands, tools or tenant selectors."""
import json
import re

MAX_BODY = 512 * 1024
MAX_OUTPUT = 512 * 1024
MAX_CHAT_MESSAGES = 24
MAX_CHAT_BYTES = 32768


def decode(raw):
    if len(raw) > MAX_BODY:
        raise ValueError("Request too large")
    def pairs(items):
        obj = {}
        for k, v in items:
            if k in obj:
                raise ValueError("Duplicate JSON field")
            obj[k] = v
        return obj
    def constant(_):
        raise ValueError("Non-finite JSON numbers are not allowed")
    value = json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
    if not isinstance(value, dict):
        raise ValueError("An object is required")
    return value


def native_request(value):
    if set(value) != {"capability_id", "rows"}:
        raise ValueError("Expected capability_id and rows only")
    identity, rows = value["capability_id"], value["rows"]
    if not isinstance(identity, str) or len(identity) > 200 or not re.fullmatch(r"kurt-(?:skill|agent|plugin)--[a-z0-9-]+--[a-z0-9_-]+--[a-z0-9_-]+", identity):
        raise ValueError("Invalid native capability ID")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 10_000:
        raise ValueError("Supply 1 to 10,000 records")
    if any(not isinstance(row, dict) or len(row) > 200 or any(not isinstance(k,str) for k in row) for row in rows):
        raise ValueError("Invalid records")
    return {"capability_id": identity, "rows": rows}


def chat_request(value):
    if set(value) != {"messages"} or not isinstance(value["messages"], list) or not 1 <= len(value["messages"]) <= MAX_CHAT_MESSAGES:
        raise ValueError("Expected 1 to 24 messages only")
    total = 0
    for item in value["messages"]:
        if not isinstance(item, dict) or set(item) != {"role", "content"} or item["role"] not in ("user", "assistant") or not isinstance(item["content"], str):
            raise ValueError("Only text user/assistant messages are accepted")
        total += len(item["content"].encode())
    if total > MAX_CHAT_BYTES:
        raise ValueError("Message content exceeds 32 KiB")
    return value


MAX_DEVICE_TASK_BYTES = 2000


def pair_request(value):
    if set(value) != {"code", "label"}:
        raise ValueError("Expected code and label only")
    code, label = value["code"], value["label"]
    if not isinstance(code, str) or not re.fullmatch(r"\d{6}", code):
        raise ValueError("Invalid pairing code")
    if not isinstance(label, str) or not 1 <= len(label.encode()) <= 80:
        raise ValueError("Invalid device label")
    return {"code": code, "label": label}


def composio_toolkit_search_request(value):
    if set(value) - {"query", "limit", "offset"}:
        raise ValueError("Expected query, limit and offset only")
    query = value.get("query", "")
    if not isinstance(query, str) or len(query) > 200:
        raise ValueError("Invalid toolkit query")
    limit = value.get("limit", 50)
    if not isinstance(limit, int) or not 1 <= limit <= 200:
        raise ValueError("limit must be an integer from 1 to 200")
    offset = value.get("offset", 0)
    if not isinstance(offset, int) or not 0 <= offset <= 100_000:
        raise ValueError("offset must be an integer from 0 to 100,000")
    return {"query": query, "limit": limit, "offset": offset}


def composio_connect_request(value):
    if set(value) != {"toolkit"}:
        raise ValueError("Expected toolkit only")
    toolkit = value["toolkit"]
    if not isinstance(toolkit, str) or not 1 <= len(toolkit) <= 100:
        raise ValueError("Invalid toolkit")
    return {"toolkit": toolkit}


def composio_key_request(value):
    if set(value) != {"key"}:
        raise ValueError("Expected key only")
    key = value["key"]
    if not isinstance(key, str) or not 1 <= len(key) <= 200:
        raise ValueError("Invalid Composio key")
    return {"key": key.strip()}


def n8n_connect_request(value):
    if set(value) - {"url", "token"}:
        raise ValueError("Expected url and optional token only")
    url = value.get("url")
    if not isinstance(url, str) or not 1 <= len(url) <= 500:
        raise ValueError("Invalid n8n MCP server URL")
    token = value.get("token", "")
    if not isinstance(token, str) or len(token) > 500:
        raise ValueError("Invalid n8n bearer token")
    return {"url": url.strip(), "token": token.strip()}


def connector_request(value):
    if set(value) - {"query", "limit", "offset"}:
        raise ValueError("Expected query, limit and offset only")
    query = value.get("query", "")
    if not isinstance(query, str) or len(query) > 200:
        raise ValueError("Invalid connector query")
    limit = value.get("limit", 50)
    if not isinstance(limit, int) or not 1 <= limit <= 200:
        raise ValueError("limit must be an integer from 1 to 200")
    offset = value.get("offset", 0)
    if not isinstance(offset, int) or not 0 <= offset <= 100_000:
        raise ValueError("offset must be an integer from 0 to 100,000")
    return {"query": query, "limit": limit, "offset": offset}


def catalog_request(value):
    if set(value) - {"query", "kind", "limit"}:
        raise ValueError("Expected query, kind and limit only")
    query = value.get("query", "")
    if not isinstance(query, str) or len(query) > 200:
        raise ValueError("Invalid catalog query")
    kind = value.get("kind")
    if kind is not None and kind not in ("skill", "agent", "plugin"):
        raise ValueError("kind must be skill, agent or plugin")
    limit = value.get("limit", 50)
    if not isinstance(limit, int) or not 1 <= limit <= 200:
        raise ValueError("limit must be an integer from 1 to 200")
    return {"query": query, "kind": kind, "limit": limit}


MAX_MEMORY_BYTES = 4000


def memory_request(value):
    if set(value) != {"text"}:
        raise ValueError("Expected text only")
    text = value["text"]
    if not isinstance(text, str) or len(text.encode()) > MAX_MEMORY_BYTES:
        raise ValueError("Memory text must be a string up to 4000 bytes")
    return {"text": text}


MAX_THREAD_TITLE_BYTES = 200


def thread_title_request(value):
    if set(value) - {"title"}:
        raise ValueError("Expected title only")
    title = value.get("title", "")
    if not isinstance(title, str) or len(title.encode()) > MAX_THREAD_TITLE_BYTES:
        raise ValueError("Invalid thread title")
    return {"title": title.strip()}


def mfa_code_request(value):
    if set(value) != {"code"}:
        raise ValueError("Expected code only")
    code = value["code"]
    if not isinstance(code, str) or not 1 <= len(code) <= 20:
        raise ValueError("Invalid MFA code")
    return {"code": code}


def device_action_request(value):
    if set(value) != {"task"} or not isinstance(value["task"], str):
        raise ValueError("Expected a text task only")
    task = value["task"].strip()
    if not 1 <= len(task.encode()) <= MAX_DEVICE_TASK_BYTES:
        raise ValueError("Task must be 1 to 2000 bytes")
    return {"task": task}


def recent_chat(messages):
    """Keep a bounded recent suffix of the account conversation."""
    remaining = MAX_CHAT_BYTES
    recent = []
    for message in reversed(messages[-MAX_CHAT_MESSAGES:]):
        size = len(message["content"].encode())
        if size > remaining:
            if not recent:
                content = message["content"].encode()[:remaining].decode("utf-8", errors="ignore")
                recent.append({**message, "content": content})
            break
        recent.append(message)
        remaining -= size
    return list(reversed(recent))


def scrub(value, secrets=()):
    """Pure redaction: no reads from the desktop's home, env files or memory."""
    if isinstance(value, str):
        for secret in sorted((s for s in secrets if s), key=len, reverse=True):
            value = value.replace(secret, "[REDACTED]")
        return re.sub(r"\b(?:sk-[\w-]{20,}|gsk_[\w-]{20,}|kurt_(?:live|cli)_[\w-]{30,})\b", "[REDACTED]", value)
    if isinstance(value, list):
        return [scrub(item, secrets) for item in value]
    if isinstance(value, dict):
        return {key: scrub(item, secrets) for key,item in value.items()}
    return value
