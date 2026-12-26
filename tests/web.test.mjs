import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtempSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { session, question } from "../backend/dist/http.js";

test("validate session and stdin record boundaries", () => {
  assert(session.safeParse("b".repeat(32)).success);
  assert(!session.safeParse("user").success);
  for (const input of ["", "ab\0cd", "a\nb", "a\rb", "x".repeat(1001)])
    assert(!question.safeParse(input).success);
});

test(
  "local web server and two API protocols",
  { timeout: 15000 },
  async (t) => {
    const requests = [];
    const mock = createServer(async (req, res) => {
      let body = "";
      for await (const part of req) body += part;
      requests.push({
        path: req.url,
        auth: req.headers.authorization,
        body: body && JSON.parse(body),
      });
      res.setHeader("content-type", "application/json");
      if (req.headers.authorization !== "Bearer good") {
        res.writeHead(401);
        res.end("{}");
        return;
      }
      if (req.url === "/v1/models") res.end('{"data":[{"id":"demo"}]}');
      else if (req.url === "/v1/chat/completions")
        res.end('{"choices":[{"message":{"content":"Green"}}]}');
      else res.end('{"answer":"Blue"}');
    });
    mock.listen(0, "127.0.0.1");
    await once(mock, "listening");
    t.after(() => mock.close());
    const api = "http://127.0.0.1:" + mock.address().port;
    const server = spawn(process.execPath, ["backend/dist/web.js"]);
    t.after(() => server.kill());
    await Promise.race([
      once(server.stdout, "data"),
      once(server, "exit").then(() => {
        throw Error("Stop npm start before tests");
      }),
    ]);
    const origin = "http://127.0.0.1:8765";
    function call(data, from = origin) {
      return fetch(origin + "/api", {
        method: "POST",
        headers: { origin: from, "content-type": "application/json" },
        body: JSON.stringify({ url: api, key: "good", ...data }),
      });
    }
    assert.match(await (await fetch(origin)).text(), /id="root"/);
    assert.equal(
      (await call({ op: "models" }, "http://outside.invalid")).status,
      403,
    );
    assert.equal(
      (await call({ op: "models", url: "http://192.168.1.10" })).status,
      400,
    );
    assert.equal(requests.length, 0);
    assert.equal((await call({ op: "models", key: "bad" })).status, 401);
    assert.equal(
      (await (await call({ op: "models", url: api + "/v1/" })).json()).data[0]
        .id,
      "demo",
    );
    const jpeg = "YWJj";
    const chat = await call({
      op: "chat",
      model: "demo",
      jpeg,
      question: "color?",
    });
    assert.equal((await chat.json()).answer, "Green");
    assert.equal(
      requests.at(-1).body.messages[0].content[0].image_url.url,
      "data:image/jpeg;base64," + jpeg,
    );
    assert.equal(requests.at(-1).body.reasoning_effort, undefined);
    await call({
      op: "chat",
      model: "muse-glimmer-1.5-30b-pi-agent",
      jpeg,
      question: "color?",
    });
    assert.equal(requests.at(-1).body.reasoning_effort, "low");
    await call({
      op: "chat",
      model: "demo",
      jpeg,
      question: "color?",
      reasoning_effort: "high",
    });
    assert.equal(requests.at(-1).body.reasoning_effort, "high");
    assert.equal(
      (await call({ op: "chat", model: "demo", jpeg, question: "x", reasoning_effort: "bogus" })).status,
      400,
    );
    const check = await call({ op: "check", session: "a".repeat(32), prompt: "사람이 보이는가" });
    assert.equal(check.status, 200);
    assert.equal(requests.at(-1).path, "/v1/lamp/ask");
    assert.equal(requests.at(-1).body.max_tokens, 256);
    assert.match(requests.at(-1).body.question, /사람이 보이는가/);
    assert.match(requests.at(-1).body.question, /JSON/);
    const session = "a".repeat(32);
    for (const op of ["frame", "ask", "end"]) {
      const reply = await call({ op, session, jpeg, question: "before?" });
      assert.equal(reply.status, 200);
      const req = requests.at(-1);
      assert.equal(req.path, "/v1/lamp/" + op);
      assert.equal(req.body.session, session);
      assert.equal(req.body.key, undefined);
      assert.equal(req.body.jpeg, op === "frame" ? jpeg : undefined);
    }
  },
);

test(
  "local key file fallback for loopback URLs",
  { timeout: 10000 },
  async (t) => {
    const dir = mkdtempSync(join(tmpdir(), "webcam-key-"));
    const file = join(dir, "key");
    writeFileSync(file, "file-key\n", { mode: 0o600 });
    t.after(() => rmSync(dir, { recursive: true }));
    const mock = createServer(async (req, res) => {
      let body = "";
      for await (const part of req) body += part;
      res.setHeader("content-type", "application/json");
      if (req.headers.authorization !== "Bearer file-key") {
        res.writeHead(401);
        res.end("{}");
        return;
      }
      res.end('{"data":[{"id":"demo"}]}');
    });
    mock.listen(0, "127.0.0.1");
    await once(mock, "listening");
    t.after(() => mock.close());
    const api = "http://127.0.0.1:" + mock.address().port;
    const server = spawn(process.execPath, ["backend/dist/web.js"], {
      env: { ...process.env, NODE_ENV: "test", RADIANCE_API_KEY_FILE: file },
    });
    t.after(() => server.kill());
    const [line] = await Promise.race([
      once(server.stdout, "data"),
      once(server, "exit").then(() => {
        throw Error("Server did not start");
      }),
    ]);
    const origin = new URL(line.toString().trim()).origin;
    const res = await fetch(origin + "/api", {
      method: "POST",
      headers: { origin, "content-type": "application/json" },
      body: JSON.stringify({ url: api, op: "models" }),
    });
    assert.equal(res.status, 200);
    assert.equal((await res.json()).data[0].id, "demo");
  },
);
