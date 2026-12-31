"""SSE and MJPEG stream helpers."""
from __future__ import annotations
import asyncio
import json
from aiohttp import web

async def mjpeg_preview(runtime, request):
    resp = web.StreamResponse(status=200, headers={
        'Content-Type': 'multipart/x-mixed-replace; boundary=frame',
        'Cache-Control': 'no-cache',
        'Connection': 'keep-alive',
    })
    await resp.prepare(request)
    last_seq = -1
    try:
        while True:
            if request.transport.is_closing():
                break
            seq, jpeg = await runtime.wait_frame(last_seq)
            if not jpeg:
                continue
            last_seq = seq
            await resp.write(b'--frame\r\n')
            await resp.write(b'Content-Type: image/jpeg\r\n')
            await resp.write(f'Content-Length: {len(jpeg)}\r\n\r\n'.encode())
            await resp.write(jpeg)
            await resp.write(b'\r\n')
    except asyncio.CancelledError:
        pass
    except Exception:
        pass
    return resp

async def sse_stream(runtime, request):
    resp = web.StreamResponse(status=200, headers={
        'Content-Type': 'text/event-stream',
        'Cache-Control': 'no-cache',
        'Connection': 'keep-alive',
    })
    await resp.prepare(request)
    try:
        while True:
            if request.transport.is_closing():
                break
            status = runtime.get_status()
            await resp.write(f'data: {json.dumps(status)}\n\n'.encode())
            await asyncio.sleep(1)
    except asyncio.CancelledError:
        pass
    return resp