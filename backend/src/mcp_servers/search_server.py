"""
Search MCP Server — exposes `web_search` tool via stdio transport.

Run as a subprocess by the search agent:
  python src/mcp_servers/search_server.py

Environment variables:
  TAVILY_API_KEY  — required
"""
import asyncio
import json
import os

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

app = Server("search-server")

_TOOL_NAME = "web_search"
_TOOL_SCHEMA = {
    "type": "object",
    "properties": {
        "query": {
            "type": "string",
            "description": "The search query string",
        },
        "max_results": {
            "type": "integer",
            "description": "Maximum number of results to return (default 5)",
            "default": 5,
        },
    },
    "required": ["query"],
}


@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name=_TOOL_NAME,
            description=(
                "Search the web for up-to-date information. "
                "Returns a JSON array of {title, url, content, score} objects."
            ),
            inputSchema=_TOOL_SCHEMA,
        )
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict | None) -> list[TextContent]:
    if name != _TOOL_NAME:
        raise ValueError(f"Unknown tool: {name}")

    arguments = arguments or {}
    query: str = arguments["query"]
    max_results: int = int(arguments.get("max_results", 5))

    api_key = os.environ.get("TAVILY_API_KEY", "")
    if not api_key:
        return [
            TextContent(
                type="text",
                text=json.dumps({"error": "TAVILY_API_KEY not set"}),
            )
        ]

    try:
        from tavily import TavilyClient

        client = TavilyClient(api_key=api_key)
        response = client.search(
            query=query,
            max_results=max_results,
            include_answer=False,
            search_depth="advanced",
        )

        results = [
            {
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "content": r.get("content", ""),
                "score": round(float(r.get("score", 0.8)), 3),
            }
            for r in response.get("results", [])
        ]

        return [TextContent(type="text", text=json.dumps(results))]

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
