import express from "express";
import { resolve } from "node:path";
import { z } from "zod";
import { errors, jpeg, Problem, question, server, session } from "./http.js";

const app = server();
const host = "127.0.0.1:8765";
app.use((req, res, next) => {
  res.set(
    "Content-Security-Policy",
    "default-src 'self'; media-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
  );
  if (req.headers.host !== host) return res.sendStatus(403);
  next();
});
app.use(express.static(resolve(import.meta.dirname, "../../frontend/dist")));
const auth = z.object({
  url: z.string().trim().max(2048).url(),
  key: z
    .string()
    .trim()
    .regex(/^[!-~]{1,4096}$/),
});
const operation = z.discriminatedUnion("op", [
  z.object({ op: z.literal("models") }),
  z.object({
    op: z.literal("chat"),
    model: z.string().min(1).max(512),
    question,
    jpeg,
  }),
  z.object({ op: z.literal("frame"), session, jpeg }),
  z.object({ op: z.literal("ask"), session, question }),
  z.object({ op: z.literal("end"), session }),
]);

app.post(
  "/api",
  (req, res, next) => {
    if (
      !["http://" + host, "http://127.0.0.1:5174"].includes(
        req.headers.origin ?? "",
      ) ||
      !req.is("application/json")
    )
      return res.sendStatus(403);
    next();
  },
  express.json({ limit: 600000 }),
  async (req, res) => {
    const { url, key } = auth.parse(req.body);
    const op = operation.parse(req.body);
    const remote = new URL(url);
    const local =
      /^(localhost|127\.\d+\.\d+\.\d+|\[::1\]|100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d+\.\d+)$/.test(
        remote.hostname,
      );
    if (
      remote.username ||
      remote.password ||
      remote.search ||
      remote.hash ||
      !(remote.protocol === "https:" || (remote.protocol === "http:" && local))
    )
      throw new Problem(
        400,
        "HTTPS 또는 로컬·Tailscale HTTP 주소를 입력하세요.",
      );
    const base = remote.pathname.replace(/\/+$/, "");
    remote.pathname = base + (base.endsWith("/v1") ? "" : "/v1");
    let body: unknown;
    if (op.op === "models") remote.pathname += "/models";
    else if (op.op === "chat") {
      remote.pathname += "/chat/completions";
      body = {
        model: op.model,
        messages: [
          {
            role: "user",
            content: [
              {
                type: "image_url",
                image_url: { url: "data:image/jpeg;base64," + op.jpeg },
              },
              { type: "text", text: op.question },
            ],
          },
        ],
        ...(op.model === "muse-glimmer-1.5-30b-pi-agent"
          ? { reasoning_effort: "low" }
          : {}),
        temperature: 0,
        max_tokens: 768,
        stream: false,
      };
    } else {
      const { op: name, ...data } = op;
      remote.pathname += "/lamp/" + name;
      body = data;
    }
    const reply = await fetch(remote, {
      method: body ? "POST" : "GET",
      headers: {
        Authorization: "Bearer " + key,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
      redirect: "error",
      signal: AbortSignal.timeout(240000),
    });
    if (reply.status === 401 || reply.status === 403)
      throw new Problem(401, "API 키 또는 접근 권한을 확인하세요.");
    if (!reply.ok)
      throw new Problem(
        reply.status,
        reply.status === 409
          ? "카메라 세션이 만료됐거나 다른 카메라가 사용 중입니다."
          : "서버 오류 HTTP " + reply.status,
      );
    const data = await reply.json();
    if (op.op === "chat") {
      const answer = data?.choices?.[0]?.message?.content;
      res.json({
        answer:
          typeof answer === "string" && answer.trim()
            ? answer
            : "빈 답변입니다. 모델과 출력 한도를 확인하세요.",
      });
    } else res.json(data);
  },
);
app.use(errors);
app.listen(8765, "127.0.0.1", () => console.log("http://" + host));
