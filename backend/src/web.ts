import express from "express";
import { request as httpRequest } from "node:http";
import { request as httpsRequest } from "node:https";
import { json as readJson } from "node:stream/consumers";
import { randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import { homedir } from "node:os";
import { resolve } from "node:path";
import { z } from "zod";
import { errors, jpeg, Problem, question, server, session } from "./http.js";
import { buildCheckQuestion, parseCheckAnswer } from "./watch.js";

const app = server();
const tunnel = process.argv.includes("--ssh");
const port = process.env.NODE_ENV === "test" ? 0 : tunnel ? 8766 : 8765;
let host = "127.0.0.1:" + port;
const ticket = tunnel ? randomBytes(32).toString("hex") : "";
const serverKey = tunnel
  ? readFileSync(
      process.env.RADIANCE_API_KEY_FILE ||
        resolve(homedir(), ".radiance-api-key"),
      "utf8",
    ).trim()
  : "";
if (tunnel && !/^[!-~]{1,4096}$/.test(serverKey))
  throw Error("서버 API 키 파일을 확인하세요.");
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
  // Optional: loopback URLs may fall back to the server key file.
  key: z
    .string()
    .trim()
    .regex(/^[!-~]{1,4096}$/)
    .optional(),
});
const reasoningEffort = z.enum(["none", "minimal", "low", "medium", "high", "xhigh"]);
const operation = z.discriminatedUnion("op", [
  z.object({ op: z.literal("models") }),
  z.object({
    op: z.literal("chat"),
    model: z.string().min(1).max(512),
    question,
    jpeg,
    reasoning_effort: reasoningEffort.optional(),
  }),
  z.object({ op: z.literal("frame"), session, jpeg }),
  z.object({ op: z.literal("ask"), session, question }),
  z.object({ op: z.literal("end"), session }),
  z.object({ op: z.literal("check"), session, prompt: z.string().trim().min(1).max(500).regex(/^[^\0\r\n]+$/) }),
]);

app.post(
  "/api",
  (req, res, next) => {
    if (
      (req.headers.origin !== "http://" + host &&
        (tunnel || req.headers.origin !== "http://127.0.0.1:5174")) ||
      !req.is("application/json")
    )
      return res.sendStatus(403);
    next();
  },
  express.json({ limit: 600000 }),
  async (req, res) => {
    const { url, key: supplied } = auth.parse(req.body);
    // The SSH session can never select a destination for the server credential.
    if (tunnel && supplied !== ticket) {
      throw new Problem(
        403,
        "SSH 터미널에 표시된 최신 링크로 다시 접속하세요.",
      );
    }
    // CLI 서버가 카메라/모델/감시/이벤트를 전담하도록 웹 서버는 모델 직접 호출을 제거함
    throw new Problem(
      501,
      "모델 추론은 CLI 서버에서 처리합니다. 웹 대시보드는 상태 조회와 감시 제어만 제공합니다.",
    );
    const op = operation.parse(req.body);
    const remote = new URL(url);
    const loopback =
      /^(localhost|127\.\d+\.\d+\.\d+|\[::1\])$/.test(remote.hostname);
    let key = tunnel ? serverKey : supplied;
    if (!tunnel && !key && loopback) {
      // Local-only convenience: read the key file on this machine.
      try {
        key = readFileSync(
          process.env.RADIANCE_API_KEY_FILE ||
            resolve(homedir(), ".radiance_api_key"),
          "utf8",
        ).trim();
      } catch {
        key = "";
      }
      if (!key) throw new Problem(400, "API 키를 입력하세요. 로컬 키 파일을 찾을 수 없습니다.");
    }
    if (!tunnel && !key) throw new Problem(400, "API 키를 입력하세요.");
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
        ...(op.reasoning_effort
          ? { reasoning_effort: op.reasoning_effort }
          : op.model === "muse-glimmer-1.5-30b-pi-agent"
            ? { reasoning_effort: "low" }
            : {}),
        temperature: 0,
        max_tokens: 768,
        stream: false,
      };
    } else if (op.op === "check") {
      // Server composes the detection prompt; clients never send raw questions.
      remote.pathname += "/lamp/ask";
      body = {
        session: op.session,
        max_tokens: 256,
        question: buildCheckQuestion(op.prompt),
      };
    } else {
      const { op: name, ...data } = op;
      remote.pathname += "/lamp/" + name;
      body = data;
    }
    // LAMP can spend more than fetch's default header deadline generating one answer.
    const controller = new AbortController();
    res.once("close", () => controller.abort());
    const send = remote.protocol === "https:" ? httpsRequest : httpRequest;
    const reply = await new Promise<import("node:http").IncomingMessage>(
      (accept, reject) => {
        const upstream = send(
          remote,
          {
            method: body ? "POST" : "GET",
            headers: {
              ...(key ? { Authorization: "Bearer " + key } : {}),
              "Content-Type": "application/json",
            },
            signal:
              op.op === "ask"
                ? controller.signal
                : AbortSignal.any([
                    controller.signal,
                    AbortSignal.timeout(op.op === "check" ? 120000 : 240000),
                  ]),
          },
          accept,
        );
        upstream.on("error", reject);
        upstream.end(JSON.stringify(body));
      },
    );
    const status = reply.statusCode ?? 502;
    if (status !== 200) reply.resume();
    if (status === 401)
      throw new Problem(
        401,
        tunnel
          ? "401 · 서버의 API 키 파일과 실행 중인 Radiance 설정을 확인하세요."
          : "401 · Radiance가 API 키를 거부했습니다. 키 값만 입력하세요.",
      );
    if (status === 403)
      throw new Problem(
        403,
        "403 · 서버가 접근을 거부했습니다. 허용된 주소와 접근 권한을 확인하세요.",
      );
    if (status !== 200)
      throw new Problem(
        status,
        status === 409
          ? "카메라 세션이 만료됐거나 다른 카메라가 사용 중입니다."
          : "서버 오류 HTTP " + status,
      );
    const data = (await readJson(reply)) as {
      choices?: { message?: { content?: string } }[];
    };
    if (op.op === "chat") {
      const answer = data?.choices?.[0]?.message?.content;
      res.json({
        answer:
          typeof answer === "string" && answer.trim()
            ? answer
            : "빈 답변입니다. 모델과 출력 한도를 확인하세요.",
      });
    } else if (op.op === "check") {
      res.json(parseCheckAnswer((data as { answer?: unknown }).answer));
    } else res.json(data);
  },
);
app.use(errors);
const listener = app.listen(port, "127.0.0.1");
listener.on("error", () => {
  console.error(
    host + " 포트를 열 수 없습니다. 기존 앱 실행 상태를 확인하세요.",
  );
  process.exitCode = 1;
});
listener.once("listening", () => {
  const address = listener.address();
  if (address && typeof address !== "string")
    host = "127.0.0.1:" + address.port;
  console.log("http://" + host + (tunnel ? "/#session=" + ticket : ""));
});
