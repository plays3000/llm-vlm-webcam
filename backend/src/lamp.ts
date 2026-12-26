import express from "express";
import { spawn, execFileSync } from "node:child_process";
import { timingSafeEqual } from "node:crypto";
import { readFileSync } from "node:fs";
import { homedir } from "node:os";
import { resolve } from "node:path";
import { createInterface } from "node:readline";
import sharp from "sharp";
import { parse } from "yaml";
import { z } from "zod";
import { errors, jpeg, Problem, question, server, session } from "./http.js";

const root = resolve(
  process.env.RADIANCE_ROOT ?? resolve(homedir(), "src/radiance-2.11.0"),
);
const config = resolve(root, "yaml/lamp-muse.yaml");
const { lamp, models } = parse(readFileSync(config, "utf8"));
const key = readFileSync(
  process.env.RADIANCE_API_KEY_FILE ?? resolve(homedir(), ".radiance-api-key"),
  "utf8",
).trim();
if (!key || lamp.enabled !== true || Object.keys(models).length !== 1)
  throw Error("Check API key and LAMP configuration");
const auth = Buffer.from("Bearer " + key);
const host = process.argv.includes("--tailscale")
  ? execFileSync("tailscale", ["ip", "-4"], { encoding: "utf8" }).trim()
  : "127.0.0.1";
if (!host) throw Error("Tailscale IPv4 unavailable");

class Engine {
  child = spawn(resolve(root, "build/bin/radiance"), ["--config", config], {
    cwd: root,
    env: {
      ...process.env,
      RADIANCE_HOME: resolve(root, "build/radiance_home"),
    },
    stdio: ["pipe", "pipe", "inherit"],
  });
  lines = createInterface({ input: this.child.stdout, crlfDelay: Infinity })[
    Symbol.asyncIterator
  ]();
  done = new Promise<void>((finish) =>
    this.child.once("close", () => finish()),
  );
  constructor(readonly owner: string) {
    this.child.on("error", () => this.child.stdout.destroy());
    this.child.stdin.on("error", () => this.child.kill());
  }
  async read(prefix: string) {
    const timeout =
      prefix === "QA "
        ? undefined
        : setTimeout(() => this.child.kill("SIGKILL"), 225000);
    const output: string[] = [];
    try {
      while (true) {
        const line = await this.lines.next();
        if (line.done) throw Error("Radiance stopped");
        if (line.value.startsWith(prefix)) {
          const stats = Object.fromEntries(
            line.value
              .slice(prefix.length)
              .split(" ")
              .map((part) => part.split("=")),
          );
          if (stats.error)
            throw new Problem(400, "질문이 컨텍스트 한도를 넘었습니다.");
          return { stats, answer: output.join("\n").replace(/^ANSWER /, "") };
        }
        if (prefix === "QA ") output.push(line.value);
      }
    } finally {
      clearTimeout(timeout);
    }
  }
  async close() {
    this.child.stdin.end();
    const timer = setTimeout(() => this.child.kill("SIGKILL"), 10000);
    await this.done;
    clearTimeout(timer);
  }
}

const app = server();
app.use((req, _res, next) => {
  const provided = Buffer.from(req.headers.authorization ?? "");
  if (provided.length !== auth.length || !timingSafeEqual(provided, auth))
    throw new Problem(401, "API 키를 확인하세요.");
  next();
});
app.get("/v1/models", (_req, res) => {
  res.json({
    data: [{ id: Object.keys(models)[0] }],
    lamp: true,
    fps: lamp["sample-fps"] ?? 2,
  });
});
let engine: Engine | undefined;
let busy = false;
let idle: NodeJS.Timeout | undefined;
async function release() {
  clearTimeout(idle);
  await engine?.close();
  engine = undefined;
}
async function decode(input: string) {
  try {
    const image = sharp(Buffer.from(input, "base64"), {
      limitInputPixels: 448 * 336,
    });
    const meta = await image.metadata();
    if (meta.format !== "jpeg" || meta.width !== 448 || meta.height !== 336)
      throw Error();
    return await image.toColourspace("srgb").removeAlpha().raw().toBuffer();
  } catch {
    throw new Problem(400, "448×336 JPEG 영상이 필요합니다.");
  }
}
app.post("/v1/lamp/:op", express.json({ limit: 512000 }), async (req, res) => {
  const op = z.enum(["frame", "ask", "end"]).parse(req.params.op);
  const id = session.parse(req.body?.session);
  if (busy || (engine && engine.owner !== id))
    throw new Problem(409, "카메라 사용 중");
  busy = true;
  clearTimeout(idle);
  try {
    if (op === "end") {
      await release();
      res.json({});
      return;
    }
    if (op === "frame") {
      const rgb = await decode(jpeg.parse(req.body.jpeg));
      if (!engine) {
        engine = new Engine(id);
        await engine.read("LAMP_READY ");
      }
      engine.child.stdin.write(Buffer.concat([Buffer.from("F"), rgb]));
      res.json(await engine.read("FRAME "));
    } else {
      if (!engine) throw new Problem(409, "카메라를 시작하세요.");
      engine.child.stdin.write("Q" + question.parse(req.body.question) + "\n");
      res.json(await engine.read("QA "));
    }
  } catch (e) {
    if (!(e instanceof Problem || e instanceof z.ZodError)) await release();
    throw e;
  } finally {
    busy = false;
    if (engine)
      idle = setTimeout(async () => {
        busy = true;
        try {
          await release();
        } finally {
          busy = false;
        }
      }, 120000).unref();
  }
});
app.use(errors);
const listener = app.listen(18765, host, () =>
  console.log("LAMP API http://" + host + ":18765/v1"),
);
function shutdown() {
  clearTimeout(idle);
  listener.close();
  engine?.child.kill();
}
process.once("SIGINT", shutdown);
process.once("SIGTERM", shutdown);
