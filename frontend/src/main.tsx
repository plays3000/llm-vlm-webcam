import { useEffect, useRef, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { Camera, api, type Stats } from "./camera";
import type { WebEvent, WatchRule } from "./watch";
import "./style.css";

const ticket =
  location.host === "127.0.0.1:8766"
    ? /^#session=([a-f0-9]{64})$/.exec(location.hash)?.[1]
    : undefined;
if (ticket) history.replaceState(null, "", location.pathname);
function App() {
  const [url, setUrl] = useState(
    ticket ? "http://127.0.0.1:8000/v1" : "http://100.126.249.120:8000/v1",
  );
  const [key, setKey] = useState(ticket ?? "");
  const [model, setModel] = useState("");
  const [models, setModels] = useState<string[]>([]);
  const [lamp, setLamp] = useState(false);
  const [unified, setUnified] = useState(false);
  const [fps, setFps] = useState(2);
  const [status, setStatus] = useState(
    ticket
      ? "SSH 연결 준비 완료 · 연결 버튼을 누르세요."
      : "신뢰하는 서버에만 연결하세요. 시작 버튼을 누르면 카메라가 켜집니다.",
  );
  const [error, setError] = useState("");
  const [phase, setPhase] = useState<
    "idle" | "connecting" | "starting" | "ready" | "closing"
  >("idle");
  const [stats, setStats] = useState<Stats>();
  const [bilingual, setBilingual] = useState(true);
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState(false);
  const [chat, setChat] = useState<{ text: string; mine: boolean }[]>([]);
  const [watchRule, setWatchRule] = useState<WatchRule>({
    prompt: "", intervalSec: 5, confirm: 2, cooldownSec: 60, severity: "warning",
  });
  const [watching, setWatching] = useState(false);
  const [events, setEvents] = useState<WebEvent[]>([]);
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [deviceId, setDeviceId] = useState("");
  const [thinking, setThinking] = useState(
    () => localStorage.getItem("vlm-thinking") ?? "low",
  );
  const [cameraInfo, setCameraInfo] = useState("");
  async function refreshDevices() {
    try {
      const all = await navigator.mediaDevices.enumerateDevices();
      setDevices(all.filter((d) => d.kind === "videoinput"));
    } catch {
      /* enumeration is best-effort; default camera still works */
    }
  }
  const video = useRef<HTMLVideoElement>(null);
  const camera = useRef<Camera | null>(null);
  const log = useRef<HTMLDivElement>(null);
  const connected = models.length > 0;
  const active = phase === "starting" || phase === "ready";
  const canAsk = phase === "ready" && !pending;
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [chat]);
  useEffect(() => {
    const hide = () => void stop();
    window.addEventListener("pagehide", hide);
    return () => {
      window.removeEventListener("pagehide", hide);
      hide();
    };
  }, []);
  async function connect(e: FormEvent) {
    e.preventDefault();
    setError("");
    if (connected) {
      setModels([]);
      setModel("");
      setKey(ticket ?? "");
      setChat([]);
      setEvents([]);
      setWatching(false);
      setQuestion("");
      setStats(undefined);
      setStatus("연결을 해제했습니다.");
      return;
    }
    setPhase("connecting");
    setStatus("모델 목록 확인 중…");
    try {
      const result = await api({ url, key }, "models");
      const names = result.data
        ?.map((m) => m.id)
        .filter((id) => typeof id === "string" && id);
      if (!names?.length) throw Error("사용 가능한 모델이 없습니다.");
      const rate = result.fps || 2;
      setFps(rate);
      setModels(names);
      setModel(names[0]);
      setUnified(result.lamp === true && result.chat === true);
      setLamp(result.lamp === true);
      setStatus(
        result.lamp
          ? "시작하면 초당 " +
              rate +
              "장을 전송합니다. 종료하면 영상 기억을 지웁니다."
          : "질문할 때만 현재 화면 한 장을 보냅니다. 이전 장면은 기억하지 않습니다.",
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPhase("idle");
    }
  }
  async function stop(failure?: Error) {
    const current = camera.current;
    if (!current) return;
    camera.current = null;
    setWatching(false);
    setEvents([]);
    setPhase("closing");
    setPending(false);
    setStatus("카메라를 껐습니다.");
    setError(failure?.message || "");
    try {
      await current.stop();
    } catch (e) {
      if (!failure) setError((e as Error).message);
    } finally {
      setPhase("idle");
    }
  }
  async function start() {
    setPhase("starting");
    setStats(undefined);
    setError("");
    setStatus("카메라 권한을 확인하고 있습니다.");
    setWatching(false);
    setEvents([]);
    let first = true;
    const current = new Camera(
      video.current!,
      { url, key, model, lamp, fps, deviceId: deviceId || undefined,
        reasoning_effort: thinking },
      (s) => {
        setStats(s);
        if (first) {
          first = false;
          setPhase("ready");
          setStatus(
            lamp
              ? "영상 분석 중 · 이전 장면에 대해서도 질문할 수 있습니다."
              : "카메라 준비 완료 · 질문을 입력하세요.",
          );
        }
      },
      (text, elapsed) => {
        setChat((old) => [...old, { text, mine: false }]);
        setPending(false);
        setStatus("응답 시간 " + elapsed + " ms");
      },
      (e) => {
        if (camera.current === current) void stop(e);
      },
    );
    camera.current = current;
    try {
      await current.start();
      if (first && camera.current === current)
        setStatus(
          unified
            ? "첫 프레임 분석 중…"
            : "모델 로딩 중 · 첫 프레임은 1분 이상 걸릴 수 있습니다.",
        );
    } catch (e) {
      if (camera.current === current) void stop(e as Error);
    }
    void refreshDevices();
    const track = video.current?.srcObject as MediaStream | null;
    const settings = track?.getVideoTracks()[0]?.getSettings();
    if (settings?.width && settings?.height)
      setCameraInfo(
        `${devices.find((d) => d.deviceId === deviceId)?.label || "기본 카메라"} · ${settings.width}×${settings.height}`,
      );
  }
  function toggleWatch() {
    if (!camera.current || !lamp) return;
    if (watching) {
      camera.current.setWatch(null, () => {});
      setWatching(false);
      setStatus("감시를 중지했습니다. 미리보기와 질문은 유지됩니다.");
      return;
    }
    if (!watchRule.prompt.trim()) {
      setError("감지할 이벤트를 입력하세요.");
      return;
    }
    camera.current.setWatch(watchRule, (event) => {
      setEvents((old) => [...old.slice(-99), event]);
    });
    setWatching(true);
    setStatus("자동 감시 중 · LAMP 검사로 이벤트를 기록합니다.");
  }
  function ask(e: FormEvent) {
    e.preventDefault();
    const text = question.trim();
    if (!canAsk || !text || !camera.current) return;
    setPending(true);
    setChat((old) => [...old, { text, mine: true }]);
    setQuestion("");
    setStatus("답변 생성 중…");
    camera.current.ask(text, bilingual);
  }
  if (location.host === "127.0.0.1:8766" && !ticket)
    return <main>SSH 터미널에 표시된 전체 링크를 다시 열어 주세요.</main>;
  return (
    <main>
      <header>
        <h1>
          <b>◉</b> Radiance <small> / 카메라</small>
        </h1>
        {connected && unified ? (
          <select
            aria-label="영상 분석 방식"
            id="mode"
            value={lamp ? "lamp" : "chat"}
            disabled={phase !== "idle"}
            onChange={(e) => {
              const remember = e.target.value === "lamp";
              setLamp(remember);
              if (remember) setModel(models[0]);
              setStats(undefined);
              setError("");
              setStatus(
                remember
                  ? "시작하면 초당 " +
                      fps +
                      "장을 전송합니다. 종료하면 영상 기억을 지웁니다."
                  : "질문할 때만 현재 화면 한 장을 전송합니다.",
              );
            }}
          >
            <option value="lamp">LAMP · 영상 기억</option>
            <option value="chat">일반 API · 현재 장면</option>
          </select>
        ) : (
          <span id="mode">
            {!connected
              ? "연결 전"
              : lamp
                ? "LAMP · 영상 기억"
                : "일반 API · 현재 장면"}
          </span>
        )}
      </header>
      <section className="dashboard" aria-label="대시보드">
        <div className="card">
          <small>서버</small>
          <strong>{connected ? url : "미연결"}</strong>
          <span>{connected ? (lamp ? "LAMP · 영상 기억" : "일반 API") : "연결 버튼을 누르세요"}</span>
        </div>
        <div className="card">
          <small>카메라</small>
          <strong>{active ? cameraInfo || "연결 중…" : "꺼짐"}</strong>
          <span>{active ? `초당 ${fps}장 · 세션 ${phase}` : "카메라 시작을 누르세요"}</span>
        </div>
        <div className="card">
          <small>모델</small>
          <strong>{model || "—"}</strong>
          <span>생각 단계: {thinking}</span>
        </div>
        <div className="card">
          <small>프레임</small>
          <strong>{stats ? `${stats.n} · 구간 ${stats.segments}` : "—"}</strong>
          <span>{stats ? `영상 토큰 ${stats.visual} · ${stats.ms} ms` : "아직 프레임 없음"}</span>
        </div>
      </section>
      <section>
        <div className="row presets">
          <span>빠른 연결</span>
          <button type="button" disabled={connected || !!ticket || phase !== "idle"}
            onClick={() => { setUrl("http://127.0.0.1:8000/v1"); setKey(""); }}>
            로컬 서버
          </button>
          <button type="button" disabled={connected || !!ticket || phase !== "idle"}
            onClick={() => setUrl("http://100.126.249.120:8000/v1")}>
            Tailscale
          </button>
          <small>로컬 서버는 키를 비워 두면 서버의 키 파일을 사용합니다.</small>
        </div>
        <form className="connection" onSubmit={connect}>
          <label>
            Radiance 서버 URL
            <input
              type="url"
              id="url"
              value={url}
              required
              autoComplete="off"
              disabled={!!ticket || connected || phase !== "idle"}
              onChange={(e) => setUrl(e.target.value)}
            />
          </label>
          <label>
            {ticket ? "인증 방식" : "API 키"}
            <input
              id="key"
              type={ticket ? "text" : "password"}
              value={ticket ? "SSH · 서버 키 사용" : key}
              autoComplete="off"
              placeholder="키 입력 (로컬 서버는 비워 둘 수 있음)"
              disabled={!!ticket || connected || phase !== "idle"}
              onChange={(e) => setKey(e.target.value)}
            />
          </label>
          <label>
            생각 단계
            <select
              id="thinking"
              value={thinking}
              disabled={phase !== "idle"}
              onChange={(e) => {
                setThinking(e.target.value);
                localStorage.setItem("vlm-thinking", e.target.value);
              }}
            >
              <option value="none">꺼짐 (빠른 답변)</option>
              <option value="minimal">최소</option>
              <option value="low">낮음</option>
              <option value="medium">보통</option>
              <option value="high">높음</option>
              <option value="xhigh">최고</option>
            </select>
          </label>
          <label>
            카메라
            <select
              id="camera-device"
              value={deviceId}
              disabled={phase !== "idle"}
              onChange={(e) => setDeviceId(e.target.value)}
            >
              <option value="">기본 카메라</option>
              {devices.map((d, i) => (
                <option key={d.deviceId} value={d.deviceId}>
                  {d.label || `카메라 ${i + 1}`}
                </option>
              ))}
            </select>
          </label>
          <label>
            모델
            <select
              id="model"
              value={model}
              disabled={!connected || phase !== "idle" || lamp}
              onChange={(e) => setModel(e.target.value)}
            >
              {connected ? (
                models.map((name) => <option key={name}>{name}</option>)
              ) : (
                <option value="">연결 후 자동 조회</option>
              )}
            </select>
          </label>
          <button className="primary" id="link" disabled={phase !== "idle"}>
            {connected ? "연결 해제" : "연결"}
          </button>
        </form>
        <p id="status" className={error ? "err" : ""} role="status">
          {error || status}
        </p>
      </section>
      <div className="grid">
        <section>
          <h2>내 카메라</h2>
          <div className="preview">
            <video ref={video} muted autoPlay playsInline />
            {!active && <span>카메라가 꺼져 있습니다</span>}
          </div>
          <div className="row">
            <button
              className="primary"
              id="start"
              disabled={!connected || phase !== "idle"}
              onClick={start}
            >
              카메라 시작
            </button>
            <button id="stop" disabled={!active} onClick={() => void stop()}>
              {phase === "closing" ? "종료 중…" : "종료"}
            </button>
          </div>
          <div id="stats">
            {stats
              ? "프레임 " +
                stats.n +
                " · 구간 " +
                stats.segments +
                " · 영상 토큰 " +
                stats.visual +
                " · " +
                stats.ms +
                " ms"
              : "영상과 API 키는 파일로 저장하지 않습니다."}
          </div>
        </section>
        <section className="watch">
          <h2>자동 감시</h2>
          {!lamp && <p className="err">일반 API 모드에서는 자동 감지를 사용할 수 없습니다. LAMP 모드를 선택하세요.</p>}
          <form className="row" onSubmit={(e) => { e.preventDefault(); toggleWatch(); }}>
            <input
              id="watch-prompt"
              aria-label="감지할 이벤트"
              placeholder="예: 현관 안쪽에 사람이 보인다"
              value={watchRule.prompt}
              disabled={!lamp || phase !== "ready" || watching}
              onChange={(e) => setWatchRule({ ...watchRule, prompt: e.target.value })}
            />
            <select aria-label="검사 간격" value={watchRule.intervalSec}
              disabled={watching}
              onChange={(e) => setWatchRule({ ...watchRule, intervalSec: Number(e.target.value) })}>
              {[3, 5, 10, 30].map((s) => <option key={s} value={s}>{s}초마다</option>)}
            </select>
            <select aria-label="확인 횟수" value={watchRule.confirm}
              disabled={watching}
              onChange={(e) => setWatchRule({ ...watchRule, confirm: Number(e.target.value) })}>
              {[1, 2, 3].map((n) => <option key={n} value={n}>{n}회 확인</option>)}
            </select>
            <select aria-label="심각도" value={watchRule.severity}
              disabled={watching}
              onChange={(e) => setWatchRule({ ...watchRule, severity: e.target.value as WatchRule["severity"] })}>
              <option value="info">info</option>
              <option value="warning">warning</option>
              <option value="critical">critical</option>
            </select>
            <button className="primary" disabled={!lamp || phase !== "ready"}>
              {watching ? "감시 중지" : "감시 시작"}
            </button>
          </form>
          <div className="row">
            <h3>이벤트</h3>
            <button id="clear-events" onClick={() => setEvents([])}>이벤트 지우기</button>
          </div>
          <div id="events" role="log" aria-live="polite">
            {events.length === 0 && <p>아직 감지된 이벤트가 없습니다.</p>}
            {events.map((e) => (
              <p key={e.id}><b>{e.severity}</b> {new Date(e.detectedAt).toLocaleTimeString()} · {e.label} — {e.reason}</p>
            ))}
          </div>
        </section>
        <section className="chat">
          <div className="row">
            <h2>질문과 답변</h2>
            <button id="clear" onClick={() => setChat([])}>
              화면 지우기
            </button>
          </div>
          <label className="bilingual">
            <input
              type="checkbox"
              checked={bilingual}
              disabled={pending}
              onChange={(e) => setBilingual(e.target.checked)}
            />
            한국어와 러시아어로 답변
          </label>
          <div id="log" ref={log} role="log">
            {chat.map((m, i) => (
              <p key={i} className={m.mine ? "mine" : ""}>
                {m.text}
              </p>
            ))}
          </div>
          <form className="row" onSubmit={ask}>
            <input
              id="q"
              aria-label="질문"
              placeholder="지금 무엇이 보이나요?"
              required
              maxLength={900}
              disabled={!canAsk}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
            <button id="send" className="primary" disabled={!canAsk}>
              질문
            </button>
          </form>
        </section>
      </div>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
