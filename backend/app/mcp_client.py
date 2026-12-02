"""Bounded MCP calls; only read operations get a retry."""

import json
import os
from datetime import timedelta

import httpx
from fastapi import HTTPException
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def call_tool(name: str, arguments: dict, delegation: str, *, read_only: bool = True) -> dict:
    url = os.getenv("MCP_URL", "http://mcp:8001/mcp")
    attempts = 2 if read_only else 1
    for attempt in range(attempts):
        try:
            async with (
                httpx.AsyncClient(headers={"Authorization": f"Bearer {delegation}"}, timeout=5) as http_client,
                streamable_http_client(url, http_client=http_client) as (reader, writer, _),
                ClientSession(reader, writer) as session,
            ):
                await session.initialize()
                result = await session.call_tool(name, arguments, read_timeout_seconds=timedelta(seconds=5))
                if result.isError:
                    raise HTTPException(status_code=409 if not read_only else 502, detail="MCP tool rejected the request")
                if result.structuredContent is not None:
                    return result.structuredContent
                for block in result.content:
                    if getattr(block, "type", None) == "text":
                        return json.loads(block.text)
                raise ValueError("Missing MCP tool result")
        except HTTPException:
            raise
        except Exception as exc:
            if attempt + 1 == attempts:
                raise HTTPException(status_code=503, detail="MCP service unavailable; the action was not retried" if not read_only else "MCP evidence service unavailable") from exc
    raise AssertionError("Unreachable")
