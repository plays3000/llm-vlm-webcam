import { useEffect, useRef, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { Camera, api, type Stats } from "./camera";
import "./style.css";

function App() {
  const [url, setUrl] = useState("http://100.126.249.120:8000/v1");
  const [key, setKey] = useState("");
  const [model, setModel] = useState("");
  const [models, setModels] = useState<string[]>([]);
  const [lamp, setLamp] = useState(false);
  const [unified, setUnified] = useState(false);
  const [fps, setFps] = useState(2);
  const [status, setStatus] = useState(
    "신뢰하는 서버에만 연결하세요. 시작 버튼을 누르면 카메라가 켜집니다.",
  );
  const [error, setError] = useState("");
  const [phase, setPhase] = useState<
    "idle" | "connecting" | "starting" | "ready" | "closing"
  >("idle");
  const [stats, setStats] = useState<Stats>();
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState(false);
  const [chat, setChat] = useState<{ text: string; mine: boolean }[]>([]);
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
      setKey("");
      setChat([]);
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
    let first = true;
    const current = new Camera(
      video.current!,
      { url, key, model, lamp, fps },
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
  }
  function ask(e: FormEvent) {
    e.preventDefault();
    const text = question.trim();
    if (!canAsk || !text || !camera.current) return;
    setPending(true);
    setChat((old) => [...old, { text, mine: true }]);
    setQuestion("");
    setStatus("답변 생성 중…");
    camera.current.ask(text);
  }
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
      <section>
        <form className="connection" onSubmit={connect}>
          <label>
            Radiance 서버 URL
            <input
              type="url"
              id="url"
              value={url}
              required
              autoComplete="off"
              disabled={connected || phase !== "idle"}
              onChange={(e) => setUrl(e.target.value)}
            />
          </label>
          <label>
            API 키
            <input
              id="key"
              type="password"
              value={key}
              required
              autoComplete="off"
              placeholder="키 입력"
              disabled={connected || phase !== "idle"}
              onChange={(e) => setKey(e.target.value)}
            />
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
        <section className="chat">
          <div className="row">
            <h2>질문과 답변</h2>
            <button id="clear" onClick={() => setChat([])}>
              화면 지우기
            </button>
          </div>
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
