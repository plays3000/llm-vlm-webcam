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

// Proxy allowed CLI API requests to CLI server runtime
const CLI_SERVER_URL = process.env.CLI_SERVER_URL ?? "http://127.0.0.1:8767";
const allowedPaths = new Set([
  "/api/status",
  "/api/watch/rule",
  "/api/watch/start",
  "/api/watch/stop",
  "/api/events",
  "/api/stream",
  "/api/camera/preview",
]);

app.use((req, res, next) => {
  if (!req.path.startsWith("/api/")) return next();
  if (!allowedPaths.has(req.path)) {
    // Model inference requests remain 501
    if (req.path === "/api") {
      return res.status(501).json({ title: "Not Implemented", detail: "모델 추론은 CLI 서버에서 처리합니다. 웹 대시보드는 상태 조회와 감시 제어만 제공합니다." });
    }
    return res.sendStatus(404);
  }
  // Proxy request to CLI server
  const target = new URL(req.originalUrl, CLI_SERVER_URL);
  const isHttps = target.protocol === "https:";
  const options: import("node:http").RequestOptions = {
    hostname: target.hostname,
    port: Number(target.port) || (isHttps ? 443 : 80),
    path: target.pathname + target.search,
    method: req.method,
    headers: (() => {
      const allowed = new Set(['accept','content-type','x-requested-with']);
      const out: Record<string, string> = {};
      for (const [k, v] of Object.entries(req.headers)) {
        const lk = k.toLowerCase();
        if (allowed.has(lk) && typeof v === 'string') out[k] = v;
      }
      out['host'] = target.host;
      return out;
    })(),
  };
  const client = isHttps ? httpsRequest : httpRequest;
  const proxyReq = client(options, (proxyRes) => {
    res.statusCode = proxyRes.statusCode ?? 502;
    Object.entries(proxyRes.headers).forEach(([k, v]) => {
      if (Array.isArray(v)) res.setHeader(k, v.join(","));
      else if (v !== undefined) res.setHeader(k, v);
    });
    proxyRes.pipe(res);
  });
  proxyReq.on("error", () => res.sendStatus(502));
  req.pipe(proxyReq);
});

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
