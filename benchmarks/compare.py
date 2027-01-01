#!/usr/bin/env python3
"""Benchmark harness for OpenCode comparison with Radiance measurement."""
import argparse, json, time, asyncio
import httpx
from vlm_agents_core.provider import RadianceProvider
from vlm_agents_protocol import ChatRequest

async def bench_radiance(url, model, prompt="안녕"):
    http = httpx.AsyncClient(timeout=120)
    prov = RadianceProvider(http, api_key="")
    try:
        await prov.connect(url, model=model)
        req = ChatRequest(model=model, messages=[{"role":"user","content":prompt}], max_tokens=256, stream=True)
        start = time.perf_counter()
        first = None
        total = ""
        async for chunk in prov.stream_chat(req):
            if first is None:
                first = time.perf_counter()
            total += chunk
        total_t = (time.perf_counter() - start) * 1000
        ttfb = (first - start) * 1000 if first else 0
        return {"model": model, "ttfb_ms": round(ttfb,3), "total_ms": round(total_t,3), "chars": len(total)}
    finally:
        await http.aclose()

def bench_session_load():
    import sqlite3, json, time, uuid
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE messages(id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, role TEXT, content TEXT)")
    sid = uuid.uuid4().hex
    rows = [(sid, "user" if i%2 else "assistant", "가"*256) for i in range(10000)]
    db.executemany("INSERT INTO messages(session_id,role,content) VALUES (?,?,?)", rows)
    db.commit()
    start = time.perf_counter()
    cur = db.execute("SELECT content FROM messages WHERE session_id=? ORDER BY id", (sid,))
    data = [r[0] for r in cur]
    msgs = [{"role":"assistant" if i%2 else "user","content":c} for i,c in enumerate(data)]
    size = len(json.dumps(msgs, ensure_ascii=False, separators=(",",":")).encode())
    elapsed = (time.perf_counter()-start)*1000
    return {"rows":10000,"size_bytes":size,"elapsed_ms":round(elapsed,3)}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--suite', default='replay')
    parser.add_argument('--repeat', type=int, default=1)
    parser.add_argument('--model', default='muse-glimmer-1.5-30b-iq8r-dflash')
    parser.add_argument('--opencode-model', default='')
    parser.add_argument('--radiance-url', default='http://127.0.0.1:8000/v1')
    args = parser.parse_args()
    results = []
    for _ in range(args.repeat):
        sess = bench_session_load()
        rad = None
        if args.model:
            rad = asyncio.run(bench_radiance(args.radiance_url, args.model))
        results.append({"session_load": sess, "radiance": rad})
    out = {
        "suite": args.suite,
        "repeat": args.repeat,
        "model": args.model,
        "opencode_model": args.opencode_model,
        "radiance_url": args.radiance_url,
        "results": results,
        "status": "measured"
    }
    print(json.dumps(out, ensure_ascii=False))

if __name__ == "__main__":
    main()