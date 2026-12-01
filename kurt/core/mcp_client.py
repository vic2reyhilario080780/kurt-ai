"""
KURT MCP Client — Phase 4
Connect to any MCP server (stdio or HTTP/SSE), list tools, execute tool calls.
Works with: local servers, remote HTTP servers, Composio, Zapier MCP, etc.
"""

from kurt.utils.security import redact, child_env, register_secrets, require_secure_endpoint
from kurt.utils.execution import service_argv

import os
import re
import json
import time
import hashlib
import asyncio
import httpx
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

console = Console()

KURT_DIR = Path.home() / ".kurt"
MCP_REGISTRY_PATH = KURT_DIR / "mcp_connections.json"

# The single fixed endpoint Kurt Web's hosted Composio integration talks to --
# a tenant brings their own `x-consumer-api-key` (see kurt/saas/app.py's
# /v1/composio/key), never an arbitrary server they specify.
COMPOSIO_MCP_URL = "https://connect.composio.dev/mcp"


# ─────────────────────────────────────────────────────────────
# Data Models
# ─────────────────────────────────────────────────────────────

@dataclass
class MCPTool:
    name: str
    description: str
    input_schema: dict = field(default_factory=dict)
    server_name: str = ""
    destructive_hint: bool = False

    def to_tools_prompt_line(self) -> str:
        params = json.dumps(self.input_schema.get("properties", {}), ensure_ascii=False)[:120]
        return f'- **{self.server_name}/{self.name}**: {self.description}\n  Params: {params}'


# In-session TTL cache for MCP tool discovery (avoids respawning stdio servers
# or repeating HTTP handshakes on multi-step tool chains).
_TOOLS_CACHE: dict[str, tuple[float, str, list[MCPTool]]] = {}
TOOLS_CACHE_TTL_SECONDS = 120.0

_DESTRUCTIVE_TOOL_RE = re.compile(
    r"(?:^|[._\-/])("
    r"delete|destroy|drop|purge|wipe|remove|rm|erase|revoke|"
    r"send_email|send_mail|send_message|send_sms|send_dm|post_tweet|publish|"
    r"purchase|buy|pay|charge|transfer|wire|refund|cancel_subscription"
    r")(?:$|[._\-/])",
    re.IGNORECASE,
)


def _conn_fingerprint(conn: "MCPConnection") -> str:
    payload = json.dumps({
        "transport": conn.transport,
        "command": conn.command,
        "args": conn.args,
        "env_keys": sorted((conn.env or {}).keys()),
        "url": conn.url,
        "header_keys": sorted((conn.headers or {}).keys()),
        "enabled": bool(conn.enabled),
    }, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def clear_tools_cache(server_name: Optional[str] = None):
    """Invalidate cached MCP tool schemas for one server or all servers."""
    if server_name is None:
        _TOOLS_CACHE.clear()
    else:
        _TOOLS_CACHE.pop(server_name, None)


def is_destructive_mcp_tool(tool_name: str, tool_meta: Optional[MCPTool] = None) -> bool:
    """Return True when an MCP tool advertises destructiveHint or a high-impact irreversible verb."""
    if tool_meta is not None and tool_meta.destructive_hint:
        return True
    short = (tool_name or "").rsplit("/", 1)[-1]
    return bool(_DESTRUCTIVE_TOOL_RE.search(short))


@dataclass
class MCPConnection:
    name: str
    transport: str          # "stdio" | "http" | "sse"
    # stdio fields
    command: Optional[str] = None
    args: list = field(default_factory=list)
    env: dict = field(default_factory=dict)
    # http/sse fields
    url: Optional[str] = None
    headers: dict = field(default_factory=dict)
    # state
    enabled: bool = True
    description: str = ""


# ─────────────────────────────────────────────────────────────
# Registry (persist connections to ~/.kurt/mcp_connections.json)
# ─────────────────────────────────────────────────────────────

def load_registry() -> dict[str, MCPConnection]:
    """Load saved MCP connections"""
    KURT_DIR.mkdir(exist_ok=True)
    if not MCP_REGISTRY_PATH.exists():
        return {}
    try:
        raw = json.loads(MCP_REGISTRY_PATH.read_text())
        if not isinstance(raw, dict) or not all(isinstance(v, dict) for v in raw.values()):
            raise ValueError("Expected a server configuration map.")
        result = {}
        for name, data in raw.items():
            result[name] = MCPConnection(**{**data, "name": name})
        return result
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid MCP connections file; fix it before adding connections.") from exc


def save_registry(connections: dict[str, MCPConnection]):
    """Save MCP connections"""
    KURT_DIR.mkdir(exist_ok=True)
    raw = {}
    for name, conn in connections.items():
        raw[name] = {
            "name": conn.name,
            "transport": conn.transport,
            "command": conn.command,
            "args": conn.args,
            "env": conn.env,
            "url": conn.url,
            "headers": conn.headers,
            "enabled": conn.enabled,
            "description": conn.description,
        }
    import tempfile
    # Connection configs can hold tokens; preserve the old file until replacement.
    fd, temp_path = tempfile.mkstemp(prefix=".mcp-", dir=KURT_DIR)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(raw, stream, indent=2)
        os.replace(temp_path, MCP_REGISTRY_PATH)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)
    clear_tools_cache()


def add_connection(conn: MCPConnection) -> str:
    """Add or update an MCP connection"""
    registry = load_registry()
    registry[conn.name] = conn
    save_registry(registry)
    return f"✅ Saved MCP connection: {conn.name}"


def remove_connection(name: str) -> str:
    """Remove an MCP connection"""
    registry = load_registry()
    if name not in registry:
        return f"❌ Connection not found: {name}"
    del registry[name]
    save_registry(registry)
    return f"✅ Removed MCP connection: {name}"


# ─────────────────────────────────────────────────────────────
# Protocol sessions (official SDK: initialization, SSE, HTTP, stdio)
# ─────────────────────────────────────────────────────────────

from contextlib import asynccontextmanager
from datetime import timedelta


@asynccontextmanager
async def mcp_session(conn: MCPConnection):
    """Own transport and session in one task; always clean up on failure."""
    from contextlib import AsyncExitStack
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from mcp.client.sse import sse_client
    from mcp.client.streamable_http import streamable_http_client

    register_secrets([v for v in conn.env.values()] + [v for k, v in conn.headers.items() if k.lower() not in ("accept", "content-type", "user-agent")])
    if not conn.enabled:
        raise ValueError("Connection is disabled.")
    if conn.transport in ("http", "sse"):
        require_secure_endpoint(conn.url)
    async with AsyncExitStack() as stack:
        if conn.transport == "stdio":
            import tempfile
            # Drain subprocess diagnostics without exposing secrets to the chat.
            errors = stack.enter_context(tempfile.TemporaryFile(mode="w+"))
            argv = service_argv([conn.command, *conn.args], "mcp")
            streams = await stack.enter_async_context(stdio_client(
                StdioServerParameters(command=argv[0], args=argv[1:],
                                      env=child_env(extra=conn.env)), errlog=errors))
        elif conn.transport == "sse":
            streams = await stack.enter_async_context(sse_client(
                conn.url, headers=conn.headers, timeout=15, sse_read_timeout=30))
        elif conn.transport == "http":
            client = await stack.enter_async_context(httpx.AsyncClient(
                headers=conn.headers, timeout=httpx.Timeout(30, connect=15), follow_redirects=False))
            streams = await stack.enter_async_context(streamable_http_client(
                conn.url, http_client=client))
        else:
            raise ValueError("Unsupported MCP transport.")
        session = await stack.enter_async_context(ClientSession(
            streams[0], streams[1], read_timeout_seconds=timedelta(seconds=30)))
        await session.initialize()
        yield session


async def probe_connection(conn: MCPConnection) -> list[MCPTool]:
    """Initialize and list every page of tools, raising on real failures."""
    tools = []
    async with mcp_session(conn) as session:
        cursor = None
        seen = set()
        while True:
            result = await session.list_tools(cursor=cursor)
            tools.extend(MCPTool(
                name=t.name,
                description=t.description or "",
                input_schema=t.inputSchema,
                server_name=conn.name,
                destructive_hint=bool(getattr(getattr(t, "annotations", None), "destructiveHint", False)),
            ) for t in result.tools)
            cursor = result.nextCursor
            if not cursor:
                break
            if cursor in seen:
                raise ValueError("Server repeated its tool pagination cursor.")
            seen.add(cursor)
    return tools


def connection_error(exc: Exception) -> str:
    """Return useful diagnostics without printing credential-bearing URLs."""
    children = getattr(exc, "exceptions", None)
    if children:
        return "; ".join(dict.fromkeys(connection_error(e) for e in children))
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        if code in (401, 403):
            return f"HTTP {code}: access denied; provide the app's API key/access token. Reconnect from the MCP picker to authorize again or update credentials."
        return f"HTTP {code}: server rejected the MCP request."
    if isinstance(exc, FileNotFoundError):
        return "Required executable is missing; install the configured command (such as npx or uvx)."
    if isinstance(exc, (TimeoutError, httpx.TimeoutException)):
        return "Connection timed out."
    # Error messages from packages and endpoints can contain secrets.
    return f"{type(exc).__name__}: connection failed; check transport, endpoint and credentials."


async def list_tools(conn: MCPConnection, *, refresh: bool = False) -> list[MCPTool]:
    fp = _conn_fingerprint(conn)
    if not refresh:
        entry = _TOOLS_CACHE.get(conn.name)
        if entry is not None:
            cached_at, cached_fp, cached_tools = entry
            if cached_fp == fp and (time.monotonic() - cached_at) < TOOLS_CACHE_TTL_SECONDS:
                return list(cached_tools)
    try:
        tools = await probe_connection(conn)
        _TOOLS_CACHE[conn.name] = (time.monotonic(), fp, list(tools))
        return tools
    except Exception as exc:
        console.print(f"❌ {conn.name}: {connection_error(exc)}", markup=False)
        return []


def has_fresh_tools_cache(conn: MCPConnection) -> bool:
    entry = _TOOLS_CACHE.get(conn.name)
    if entry is None:
        return False
    cached_at, cached_fp, _ = entry
    return cached_fp == _conn_fingerprint(conn) and (time.monotonic() - cached_at) < TOOLS_CACHE_TTL_SECONDS


async def call_tool(conn: MCPConnection, tool_name: str, params: dict) -> str:
    try:
        async with mcp_session(conn) as session:
            result = await session.call_tool(tool_name, arguments=params)
            parts = [item.text if hasattr(item, "text") else item.model_dump_json()
                     for item in result.content]
            text = "\n".join(parts)
            if result.structuredContent:
                text += "\n" + json.dumps(result.structuredContent, ensure_ascii=False)
            return ("❌ Tool error: " if result.isError else "") + redact(text)
    except Exception as exc:
        return f"❌ MCP error ({conn.name}/{tool_name}): {connection_error(exc)}"


async def list_all_tools() -> dict[str, list[MCPTool]]:
    """List tools from ALL enabled connections"""
    registry = load_registry()
    enabled = {name: conn for name, conn in registry.items() if conn.enabled}
    if not enabled:
        return {}

    results = {}
    tasks = [(name, list_tools(conn)) for name, conn in enabled.items()]
    for name, coro in tasks:
        tools = await coro
        if tools:
            results[name] = tools
    return results


async def execute_mcp_tool(tool_ref: str, params: dict, *, confirmed: bool = False) -> str:
    """
    Execute a tool by reference: "server_name/tool_name" or just "tool_name"
    Searches all enabled connections. Potentially irreversible/destructive tools
    require explicit confirmation (`confirmed=True`) after user authorization.
    """
    registry = load_registry()

    def _cached_meta(srv_name: str, t_name: str) -> Optional[MCPTool]:
        entry = _TOOLS_CACHE.get(srv_name)
        if entry is None:
            return None
        for t in entry[2]:
            if t.name == t_name:
                return t
        return None

    def _guard_destructive(srv_name: str, t_name: str, meta: Optional[MCPTool] = None) -> Optional[str]:
        if confirmed:
            return None
        if is_destructive_mcp_tool(t_name, meta):
            return (
                f"⚠️ Confirmation required before running potentially irreversible MCP tool "
                f"'{srv_name}/{t_name}'. Ask the user to confirm first, or re-call mcp_tool "
                f"with confirmed=true ONLY if the user explicitly authorized this action."
            )
        return None

    # Parse server/tool format
    if "/" in tool_ref:
        server_name, tool_name = tool_ref.rsplit("/", 1)
        if server_name not in registry:
            return f"❌ MCP server not found: {server_name}"
        if not registry[server_name].enabled:
            return f"❌ MCP server is disabled: {server_name}"
        blocked = _guard_destructive(server_name, tool_name, _cached_meta(server_name, tool_name))
        if blocked:
            return blocked
        return await call_tool(registry[server_name], tool_name, params)

    # Search all servers for the tool
    for name, conn in registry.items():
        if not conn.enabled:
            continue
        tools = await list_tools(conn)
        for t in tools:
            if t.name == tool_ref:
                blocked = _guard_destructive(name, tool_ref, t)
                if blocked:
                    return blocked
                return await call_tool(conn, tool_ref, params)

    return f"❌ Tool not found in any MCP server: {tool_ref}"


# ─────────────────────────────────────────────────────────────
# Display helpers
# ─────────────────────────────────────────────────────────────

def show_connections():
    """Display all MCP connections in a Rich table"""
    registry = load_registry()
    if not registry:
        console.print("[dim]No MCP connections saved. Use: kurt mcp add[/dim]")
        return

    t = Table(title="🔌 KURT MCP Connections", box=box.ROUNDED)
    t.add_column("Name", style="cyan")
    t.add_column("Transport", style="yellow")
    t.add_column("Target")
    t.add_column("Status")
    t.add_column("Description", style="dim")

    for name, conn in registry.items():
        target = conn.url or (f"{conn.command} {' '.join(conn.args)}" if conn.command else "—")
        status = "[green]✓ enabled[/green]" if conn.enabled else "[dim]disabled[/dim]"
        t.add_row(name, conn.transport, redact(target)[:50], status, redact(conn.description)[:40])

    console.print(t)


async def show_tools(server_name: Optional[str] = None):
    """Display available tools from connected MCP servers"""
    registry = load_registry()
    if not registry:
        console.print("[dim]No MCP connections. Add one with: kurt mcp add[/dim]")
        return

    to_check = {}
    if server_name:
        if server_name not in registry:
            console.print(f"[red]❌ Server not found: {server_name}[/red]")
            return
        to_check = {server_name: registry[server_name]}
    else:
        to_check = {n: c for n, c in registry.items() if c.enabled}

    total = 0
    for name, conn in to_check.items():
        console.print(f"\n[cyan]🔌 {name}[/cyan] [dim]({conn.transport})[/dim]")
        tools = await list_tools(conn)
        if not tools:
            console.print("  [dim]No tools found or connection failed[/dim]")
            continue
        for t in tools:
            schema_preview = ", ".join(list(t.input_schema.get("properties", {}).keys())[:5])
            console.print(f"  [yellow]•[/yellow] [bold]{t.name}[/bold]  [dim]{t.description[:60]}[/dim]")
            if schema_preview:
                console.print(f"    [dim]params: {schema_preview}[/dim]")
            total += 1

    console.print(f"\n[dim]Total: {total} tools across {len(to_check)} server(s)[/dim]")


# ─────────────────────────────────────────────────────────────
# Quick-add presets for common MCP servers
# ─────────────────────────────────────────────────────────────

PRESETS = {
    "filesystem": MCPConnection(
        name="filesystem",
        transport="stdio",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-filesystem", "."],
        description="Local filesystem access",
    ),
    # @modelcontextprotocol/server-github was archived — GitHub now hosts
    # its own maintained remote MCP server (api.githubcopilot.com), auth'd
    # with a bearer PAT instead of a local npx process.
    "github": MCPConnection(
        name="github",
        transport="http",
        url="https://api.githubcopilot.com/mcp/",
        headers={"Authorization": os.environ.get("GITHUB_TOKEN", "")},
        description="GitHub repos, issues, PRs — official remote MCP server",
    ),
    "postgres": MCPConnection(
        name="postgres",
        transport="stdio",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-postgres",
              os.environ.get("DATABASE_URL", "postgresql://localhost/mydb")],
        description="PostgreSQL database",
    ),
    # @modelcontextprotocol/server-brave-search was pulled from npm —
    # Brave's own README points to this as the official successor.
    "brave-search": MCPConnection(
        name="brave-search",
        transport="stdio",
        command="npx",
        args=["-y", "@brave/brave-search-mcp-server", "--transport", "stdio"],
        env={"BRAVE_API_KEY": os.environ.get("BRAVE_API_KEY", "")},
        description="Brave web search",
    ),
    # @modelcontextprotocol/server-sqlite was removed from npm entirely
    # (404). Its suggested PyPI replacement, mcp-server-sqlite, actually
    # crashes on startup against the current MCP Python SDK (confirmed by
    # running it — AttributeError: 'Server' object has no attribute
    # 'list_resources', an old decorator API that no longer exists).
    # mcp-sqlite-server (npm) was verified working end-to-end instead —
    # real initialize + tools/list against a live process.
    "sqlite": MCPConnection(
        name="sqlite",
        transport="stdio",
        command="npx",
        args=["-y", "mcp-sqlite-server"],
        description="SQLite database (read-only by default)",
    ),
    # @modelcontextprotocol/server-puppeteer was archived — Microsoft's
    # actively maintained Playwright MCP server is the modern equivalent.
    "puppeteer": MCPConnection(
        name="puppeteer",
        transport="stdio",
        command="npx",
        args=["-y", "@playwright/mcp"],
        description="Browser automation (via Playwright MCP)",
    ),
}


def get_preset(name: str) -> Optional[MCPConnection]:
    return PRESETS.get(name.lower())


def list_presets():
    """Show available quick-add presets"""
    t = Table(title="⚡ MCP Quick-Add Presets", box=box.ROUNDED)
    t.add_column("Preset", style="cyan")
    t.add_column("Transport", style="yellow")
    t.add_column("Description")
    t.add_column("Needs")
    for name, conn in PRESETS.items():
        needs = ""
        if conn.env:
            needs = ", ".join(conn.env.keys())
        t.add_row(name, conn.transport, conn.description, needs or "—")
    console.print(t)
    console.print("\n[dim]Usage: kurt mcp add --preset <name>[/dim]")
