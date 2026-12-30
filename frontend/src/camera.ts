export type Connection = {
  url: string;
  key: string;
  model: string;
  lamp: boolean;
  fps: number;
  deviceId?: string;
  reasoning_effort?: string;
};
type Metric = number | string;
export type Stats = { n: Metric; segments: Metric; visual: Metric; ms: Metric };
type Reply = {
  data?: { id: string }[];
  lamp?: boolean;
  chat?: boolean;
  fps?: number;
  error?: string;
  stats?: Stats;
  answer?: string;
  verdict?: { state: string; summary: string };
  invalid?: boolean;
};
import { makeEvent, parseVerdict, WatchMachine, type WebEvent, type WatchRule, type WatchState } from "./watch";

export async function api(
  auth: Pick<Connection, "key" | "url">,
  op: string,
  fields: Record<string, string> = {},
  signal?: AbortSignal,
) {
  const response = await fetch("/api", {
    signal,
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      url: auth.url,
      ...(auth.key ? { key: auth.key } : {}),
      op,
      ...fields,
    }),
  });
  const result: Reply = await response.json();
  if (!response.ok || result.error)
    throw Error(result.error || "응답을 확인하세요.");
  return result;
}

function snapshot(video: HTMLVideoElement) {
  const canvas = document.createElement("canvas");
  canvas.width = 448;
  canvas.height = 336;
  const ctx = canvas.getContext("2d")!;
  const w = video.videoWidth,
    h = video.videoHeight;
  if (!w || !h) throw Error("카메라 입력이 없습니다.");
  const scale = Math.min(448 / w, 336 / h);
  ctx.fillRect(0, 0, 448, 336);
  ctx.drawImage(
    video,
    (448 - w * scale) / 2,
    (336 - h * scale) / 2,
    w * scale,
    h * scale,
  );
  return canvas.toDataURL("image/jpeg", 0.88).split(",")[1];
}

// 한 번에 한 요청만 보내고 다음 프레임보다 질문을 먼저 처리한다.
export class Camera {
  private session = crypto.randomUUID().replaceAll("-", "");
  private stopped = false;
  private controller = new AbortController();
  private watchController = new AbortController();
  private timer?: number;
  private running?: Promise<void>;
  private pending = "";
  private bilingual = false;
  private stream?: MediaStream;
  private watchRule: WatchRule | null = null;
  private watchMachine: WatchMachine | null = null;
  private nextCheckAt = 0;
  private lastFrameOk = false;
  private generation = 0;
  private onWatchEvent?: (event: WebEvent) => void;
  constructor(
    private video: HTMLVideoElement,
    private connection: Connection,
    private onFrame: (stats?: Stats) => void,
    private onAnswer: (text: string, elapsed: number) => void,
    private onError: (e: Error) => void,
  ) {}

  setWatch(rule: WatchRule | null, onEvent: (event: WebEvent) => void) {
    this.generation++;
    this.watchController.abort();
    this.watchController = new AbortController();
    this.watchRule = rule;
    this.watchMachine = rule ? new WatchMachine(rule) : null;
    this.nextCheckAt = performance.now() + (rule?.intervalSec ?? 5) * 1000;
    this.onWatchEvent = onEvent;
  }
  async start() {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: this.connection.deviceId
        ? { deviceId: { exact: this.connection.deviceId } }
        : true,
      audio: false,
    });
    if (this.stopped) {
      stream.getTracks().forEach((t) => t.stop());
      return;
    }
    this.stream = stream;
    this.video.srcObject = stream;
    stream.getVideoTracks()[0].onended = () =>
      this.onError(Error("카메라 연결이 끊겼습니다."));
    await this.video.play();
    if (this.stopped) return;
    if (this.connection.lamp) this.tick();
    else this.onFrame();
  }
  ask(question: string, bilingual: boolean) {
    this.bilingual = bilingual;
    this.pending = question;
    this.tick();
  }
  private tick() {
    clearTimeout(this.timer);
    if (this.running || this.stopped) return;
    const start = performance.now();
    this.running = this.send(start)
      .catch(this.onError)
      .finally(() => {
        this.running = undefined;
        if (!this.stopped && (this.pending || this.connection.lamp)) {
          const delay = this.pending
            ? 0
            : Math.max(
                0,
                1000 / this.connection.fps - (performance.now() - start),
              );
          this.timer = window.setTimeout(() => this.tick(), delay);
        }
      });
  }
  private async send(start: number) {
    const { connection: c, pending: question, session } = this;
    if (question) {
      const jpeg = c.lamp ? "" : snapshot(this.video);
      const ask = async (text: string) => {
        const result = c.lamp
          ? await api(
              c,
              "ask",
              { session, question: text },
              this.controller.signal,
            )
          : await api(
              c,
              "chat",
              {
                question: text,
                model: c.model,
                jpeg,
                ...(c.reasoning_effort
                  ? { reasoning_effort: c.reasoning_effort }
                  : {}),
              },
              this.controller.signal,
            );
        return result.answer?.trim() || "";
      };
      const prompt = this.bilingual
        ? question +
          " (Answer in Korean first, then give the same answer in Russian. Include both languages.)"
        : question;
      let answer = await ask(prompt);
      if (this.bilingual && answer && !this.stopped) {
        const ko = /[가-힣]/,
          ru = /[А-Яа-яЁё]/;
        const clean = answer.replace(/한국어|Русский|по-русски/gi, "");
        if (!ko.test(clean) || !ru.test(clean)) {
          const missing = !ru.test(clean) ? "Russian" : "Korean";
          const text = answer.replace(/\s+/g, " ");
          const retry =
            text.length <= 900
              ? "Translate this answer into " + missing + " only: " + text
              : question + " (Answer in " + missing + " only.)";
          try {
            const extra = await ask(retry);
            if ((missing === "Russian" ? ru : ko).test(extra))
              answer += "\n\n" + extra;
            else answer += "\n\n[두 번째 언어의 답변을 확인하지 못했습니다.]";
          } catch {
            if (!this.stopped) answer += "\n\n[번역 요청 실패]";
          }
        }
      }
      this.pending = "";
      if (!this.stopped)
        this.onAnswer(
          answer || "빈 답변",
          Math.round(performance.now() - start),
        );
    } else {
      const result = await api(c, "frame", {
        session,
        jpeg: snapshot(this.video),
      }, this.controller.signal);
      this.lastFrameOk = true;
      if (!this.stopped) this.onFrame(result.stats);
      if (this.watchRule && this.watchMachine && performance.now() >= this.nextCheckAt) {
        await this.checkWatch();
      }
    }
  }

  private async checkWatch() {
    const rule = this.watchRule;
    const machine = this.watchMachine;
    if (!rule || !machine || this.stopped || !this.lastFrameOk) return;
    const generation = this.generation;
    this.nextCheckAt = performance.now() + rule.intervalSec * 1000;
    try {
      const result = await api(this.connection, "check", {
        session: this.session,
        prompt: rule.prompt,
      }, this.watchController.signal);
      if (this.stopped || generation !== this.generation) return; // stale: discard
      if (result.invalid || !result.verdict) {
        machine.observe("unknown", performance.now());
        return;
      }
      if (machine.observe(result.verdict.state as WatchState, performance.now())) {
        this.onWatchEvent?.(makeEvent(rule, result.verdict.summary,
          new Date().toISOString(), Date.now()));
      }
    } catch {
      /* transport errors are not "no": keep the machine state unchanged */
    }
  }
  async stop() {
    if (this.stopped) return;
    this.stopped = true;
    this.generation++;
    this.controller.abort();
    this.watchController.abort();
    clearTimeout(this.timer);
    this.stream?.getTracks().forEach((t) => t.stop());
    this.video.srcObject = null;
    await this.running;
    if (this.connection.lamp && this.stream)
      await api(this.connection, "end", { session: this.session });
  }
}
