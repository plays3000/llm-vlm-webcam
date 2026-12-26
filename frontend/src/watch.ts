// Pure watch state machine (mirrors vlm-agents-core watch.process_verdict).
export type WatchState = "yes" | "no" | "unknown";
export type WatchRule = {
  prompt: string;
  intervalSec: number;
  confirm: number;
  cooldownSec: number;
  severity: "info" | "warning" | "critical";
};

export type WebEvent = {
  id: number;
  label: string;
  severity: WatchRule["severity"];
  reason: string;
  detectedAt: string;
  source: "lamp";
};

export function parseVerdict(raw: string): { state: WatchState; summary: string } | null {
  const text = raw.trim().replace(/^```(?:json)?\s*|\s*```\s*$/g, "");
  try {
    const d = JSON.parse(text);
    if (!d || typeof d !== "object") return null;
    if (!["yes", "no", "unknown"].includes(d.state) || typeof d.summary !== "string") return null;
    return { state: d.state, summary: d.summary.replace(/[\x00-\x1f]/g, " ").slice(0, 180) };
  } catch {
    return null;
  }
}

export class WatchMachine {
  hits = 0;
  active = false;
  lastFiredAt: number | null = null;
  constructor(private rule: WatchRule) {}
  observe(state: WatchState, now: number): boolean {
    if (state === "yes") this.hits++;
    else if (state === "no") {
      this.hits = 0;
      this.active = false;
    } else {
      this.hits = 0;
      return false;
    }
    if (this.hits < this.rule.confirm || this.active) return false;
    if (this.lastFiredAt !== null && now - this.lastFiredAt < this.rule.cooldownSec * 1000) return false;
    this.lastFiredAt = now;
    this.active = true;
    return true;
  }
}

export function makeEvent(
  rule: WatchRule,
  summary: string,
  detectedAt: string,
  id: number,
): WebEvent {
  return { id, label: rule.prompt, severity: rule.severity, reason: summary, detectedAt, source: "lamp" };
}