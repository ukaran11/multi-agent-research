"""
Retrieval MCP Server — exposes `fetch_url` tool via stdio transport.

Fetches a URL, strips HTML to readable plain text, and returns the content.
Safe: validates URLs, caps content length, no SSRF to private IP ranges.

Run as a subprocess by the retrieval agent:
  python src/mcp_servers/retrieval_server.py
"""
import asyncio
import ipaddress
import json
import socket
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

app = Server("retrieval-server")

_TOOL_NAME = "fetch_url"
_MAX_CONTENT_LENGTH = 20_000  # characters
_REQUEST_TIMEOUT = 15.0

_BLOCKED_SCHEMES = {"file", "ftp", "data", "javascript"}
_PRIVATE_RANGES = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
]


def _is_ssrf_safe(url: str) -> bool:
    """Block private/loopback/non-http URLs to prevent SSRF."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return False
    hostname = parsed.hostname or ""
    try:
        ip = ipaddress.ip_address(socket.gethostbyname(hostname))
        return not any(ip in net for net in _PRIVATE_RANGES)
    except (socket.gaierror, ValueError):
        return True  # Can't resolve → allow (will fail on request)


def _extract_text(html: str, url: str) -> tuple[str, str]:
    """Return (title, clean_text) from raw HTML."""
    soup = BeautifulSoup(html, "html.parser")

    # Remove noise
    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()

    title = soup.title.string.strip() if soup.title and soup.title.string else url

    # Prefer <article> or <main>, fall back to <body>
    content_el = soup.find("article") or soup.find("main") or soup.body
    text = content_el.get_text(separator="\n", strip=True) if content_el else ""

    # Collapse excessive blank lines
    lines = [ln for ln in text.splitlines() if ln.strip()]
    clean = "\n".join(lines)

    return title, clean[:_MAX_CONTENT_LENGTH]


@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name=_TOOL_NAME,
            description=(
                "Fetch the full readable text content of a public web URL. "
                "Returns {url, title, full_content}."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "The public URL to fetch",
                    }
                },
                "required": ["url"],
            },
        )
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict | None) -> list[TextContent]:
    if name != _TOOL_NAME:
        raise ValueError(f"Unknown tool: {name}")

    arguments = arguments or {}
    url: str = (arguments.get("url") or "").strip()

    if not url:
        return [TextContent(type="text", text=json.dumps({"error": "url is required"}))]

    if not _is_ssrf_safe(url):
        return [
            TextContent(
                type="text",
                text=json.dumps({"error": "URL blocked for security reasons"}),
            )
        ]

    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=_REQUEST_TIMEOUT,
            headers={"User-Agent": "ResearchAssistant/1.0 (+research-bot)"},
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
            html = response.text

        title, full_content = _extract_text(html, url)

        result = {"url": url, "title": title, "full_content": full_content}
        return [TextContent(type="text", text=json.dumps(result))]

    except httpx.HTTPStatusError as exc:
        return [
            TextContent(
                type="text",
                text=json.dumps({"error": f"HTTP {exc.response.status_code}"}),
            )
        ]
    except Exception as exc:
        return [
            TextContent(
                type="text",
                text=json.dumps({"error": str(exc)}),
            )
        ]


async def main() -> None:
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options(),
        )


if __name__ == "__main__":
    asyncio.run(main())
