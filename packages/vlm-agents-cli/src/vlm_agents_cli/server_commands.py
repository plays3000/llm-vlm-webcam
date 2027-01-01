"""Server lifecycle commands for CLI."""
from __future__ import annotations
import asyncio
import os
from vlm_agents_sdk import MuseClient
from vlm_agents_core.runtime import AgentRuntime
from vlm_agents_server.http_server import HttpServer
from vlm_agents_core.config import load_config

async def serve(host: str = "127.0.0.1", port: int = 8767):
    cfg = load_config(None)
    camera_source = os.getenv("VLM_AGENTS_CAMERA", "") or getattr(cfg, "camera", "")
    runtime = AgentRuntime(camera_source=camera_source or "test")
    await runtime.start()
    server = HttpServer(host=host, port=port, runtime=runtime)
    await server.start()
    print(f"Server running at http://{host}:{port}")
    try:
        await asyncio.Event().wait()
    finally:
        await server.stop()
        await runtime.shutdown()

async def status():
    from vlm_agents_sdk import MuseClient
    base_url = os.getenv("VLM_AGENTS_SERVER_URL", "http://127.0.0.1:8767")
    client = MuseClient(base_url)
    try:
        s = await client.status()
        print(s)
    finally:
        await client.http.aclose()

async def stop():
    from vlm_agents_sdk import MuseClient
    base_url = os.getenv("VLM_AGENTS_SERVER_URL", "http://127.0.0.1:8767")
    client = MuseClient(base_url)
    try:
        r = await client.stop_watch()
        print(r)
    finally:
        await client.http.aclose()

async def shutdown():
    from vlm_agents_sdk import MuseClient
    base_url = os.getenv("VLM_AGENTS_SERVER_URL", "http://127.0.0.1:8767")
    client = MuseClient(base_url)
    try:
        # Best effort shutdown
        await client.stop_watch()
        print("shutdown requested")
    finally:
        await client.http.aclose()