# CLI 서버 중심의 실시간 영상 감시 아키텍처 개편

**개정 2판 · 2026-12-31** | 기준 `1651676` 및 검토 시점의 미커밋 변경 | [검토 보고서](./FINAL_REPORT_2026-12-31.md) | [프로젝트 전체 수정 프롬프트](./PROJECT_REFACTOR_PROMPT_2026-12-31.ko.md)

> 이 문서는 구현 목표다. 현재 실행 가능한 기능과의 차이는 2장, 작업 순서는 8장에 정리했다. 보고서의 4.1~10.1 번호는 [기존 성능 지시서](./OPENCODE_PERFORMANCE_PROMPT_2026-12-31.ko.md)의 번호다.

## 1. 목표 아키텍처

현재는 웹 브라우저와 CLI가 각각 독립적으로 카메라를 제어하고 이벤트를 감지한다. 이를 **CLI 서버가 모든 감시 작업을 관리하고 웹 대시보드와 터미널이 동일한 서버를 제어하는 구조**로 통합한다.

노트북에서 CLI 서버와 웹캠을 실행하고 Z840은 모델 추론을 담당한다.

```text
┌──────────────── 노트북 ─────────────────────────┐
│                                                │
│  ┌──────────────────┐  ┌───────────────────┐   │
│  │ Web Dashboard    │  │ Terminal Agent    │   │
│  │ React            │  │ Textual TUI       │   │
│  │ localhost:8765   │  │ ./vlm-agents      │   │
│  │                  │  │                   │   │
│  │ 실시간 미리보기   │  │ 자연어 명령        │   │
│  │ 이벤트 조회       │  │ 감시 조건 설정     │   │
│  │ 감시 시작·중지    │  │ 에이전트 도구      │   │
│  │ 규칙 변경         │  │ 상태 조회          │   │
│  └────────┬─────────┘  └─────────┬─────────┘   │
│           │ HTTP / SSE           │ SDK          │
│           └──────────┬───────────┘              │
│                      ▼                          │
│  ┌─────────────────────────────────────────┐   │
│  │ CLI Agent Server · localhost:8767       │   │
│  │                                         │   │
│  │  Agent Runtime     Camera Manager       │   │
│  │  Watch Engine      Event Manager        │   │
│  │  Session Manager   Model Provider       │   │
│  │  Rule Store        Event Bus            │   │
│  └──────┬───────────────────────┬──────────┘   │
│         │                       │              │
│    ┌────▼─────┐          ┌──────▼──────┐       │
│    │ USB 웹캠 │          │ SQLite DB   │       │
│    │ FFmpeg   │          │ 이벤트·설정 │       │
│    └──────────┘          └─────────────┘       │
└──────────────────────┬─────────────────────────┘
                       │ SSH Tunnel
                       ▼
┌──────────────── Z840 서버 ─────────────────────┐
│                                                │
│  Radiance API · localhost:8000                 │
│  Muse Glimmer 1.5 30B                          │
│                                                │
│  ├── Chat Completions                          │
│  ├── LAMP Frame                                │
│  ├── LAMP Ask                                  │
│  └── LAMP End                                  │
└────────────────────────────────────────────────┘
```

핵심 동작은 다음과 같다.

- 브라우저를 종료해도 감시가 유지된다.
- 터미널 화면을 종료해도 CLI 서버는 계속 실행된다.
- 웹과 터미널에서 동일한 감시 상태와 이벤트를 조회한다.
- 웹에서 감시 조건을 변경하면 터미널에도 반영된다.
- 카메라와 모델 연결은 CLI 서버가 단독 관리한다.
- 작업 폴더·파일 편집·셸·PTY·승인 UI는 명령을 요청한 터미널에 둔다. 상주 서버는 CLI 전용 추론 요청과 감시를 처리한다. 터미널을 닫으면 해당 사용자의 대화와 도구 작업만 회수한다.
- 노트북에서 Z840으로 연결하는 SSH 터널은 브라우저와 별도로 유지한다. 영상 프레임과 질문은 이 터널을 통해 추론 서버에 전달된다. 사용자가 노트북을 절전하거나 터널을 끊으면 모델 추론이 중단될 수 있다.

## 2. 현재 아키텍처에서 수정해야 하는 부분

| 현재 파일 | 현재 문제 | 변경 방향 |
|---|---|---|
| `frontend/src/camera.ts` | 브라우저가 직접 카메라를 캡처하고 감시 실행 | CLI 서버의 미리보기와 상태 구독 |
| `frontend/src/watch.ts` | 브라우저에서 이벤트 판정 수행 | 상태 표시용 타입만 유지 |
| `frontend/src/main.tsx` | 감시 상태를 React 내부에서 관리 | 서버 상태를 기준으로 UI 구성 |
| `backend/src/web.ts` | Radiance에 직접 추론 요청 | 정적 파일 제공과 CLI API 프록시 담당 |
| `backend/src/watch.ts` | Python과 중복된 판정 로직 | Python 감시 엔진으로 통합 |
| `vlm_agents_cli/app.py` | UI 명령과 실제 감시 실행이 결합됨 | 감시 실행부를 Core로 이동 |
| `vlm_agents_cli/tui.py` | CLI 종료 시 감시 작업도 종료 | 서버 실행과 클라이언트 실행 분리 |
| `vlm_agents_server/handlers.py` | 감시 규칙만 등록하고 실행하지 않음 | 실제 감시 엔진 제어 |
| `vlm_agents_server/http_server.py` | 요청마다 `asyncio.run()` 실행 | 지속적인 이벤트 루프 사용 |
| `vlm_agents_sdk/__init__.py` | 조회와 규칙 등록만 지원 | 서버 제어 및 상태 구독 지원 |

### 2.1 최신 보고서 대조 결과

보고서 기준은 `14b09c7`이다. 아래는 `1651676`에서 작업 트리의 Python 변경, 신규 `workspace_tools.py`와 `benchmarks/compare.py`까지 포함한 검수다. 수치는 스텁·메모리 DB로 확인했으며 실제 모델 실행 결과는 보고서 인용으로 구별했다.

| 보고서 항목 | 확인한 진척 | 다음 조치 |
|---|---|---|
| 4.1 소유권 | 일반 대화에서 owner/model/effort 고정, `append_turn` 트랜잭션 추가 | 큐 소비자는 text만 읽고 `/agent` 후속 요청은 현재 모델을 다시 참조한다. 대기 시점부터 완료까지 요청별 소유권 유지 |
| 4.2 이벤트 | 채팅 폴백 yes에서 DB 1건·콜백 1회, LAMP 레코드 반환, Python 빈 근거 거절 | CLI JSONL은 현재 세션과 새 시각을 사용한다. 원본 레코드 기준으로 고정. MCP 단일/전체 조회는 같은 데이터에서 1/0건으로 확인돼 전체 범위 전달 보완 |
| 4.3 카메라 | 파일·장치 검증과 interval 입력 추가 | `ffmpeg_args[1:]`에서 실행 파일 누락. `FileNotFoundError: '-nostdin'` 재현. 우선 수정하고 재접속·종료·프레임 적체 검증 |
| 5.1~5.2 화면 | Textual에서 완료 전 FIRST 표시와 `/reasinging` 팝업 확인 | 취소 시 알림 두 번과 부분 답변 확정 표시. 직접 입력한 `/detect`는 대화상자가 열리지 않았다. 입력 경로 통합 |
| 6.1 세션 | 인덱스와 `load_limited` 구현, 기본 제한 32행 | 실제 일반 대화는 `load`를 호출한다. 과거 1만 행에서 새 질문 포함 10,001개, 7,995,034바이트를 provider에 전달 |
| 6.2 스트림 | 공백·주석 처리 추가 | 손상 JSON을 건너뛰어 부분 응답이 성공으로 끝날 수 있음. 완료 신호와 도구 조각 검증 |
| 7.1~8.1 작업 도구 | 파일 도구 5개의 함수가 존재 | `/agent --workspace`에도 이벤트 3개만 전달됨. 읽기 한도·경로 검사·승인을 완료한 순서대로 연결 |
| 9~10 실행·측정 | 설치형 도움말 출력, 벤치마크 스크립트 생성 | 모듈 실행 도움말은 0바이트. 현재 suite 이름은 출력에만 쓰이고 replay도 기본값으로 서버에 접속한다. 실제 비교 기능 필요 |

### 2.2 테스트와 성능 수치 해석

- 현재 루트의 `tests/`는 삭제된 상태다. 임시 복사본에서 `99abdf4:tests`를 적용해 Python 141개 중 136개 통과·오류 5개, 웹 5개 통과를 확인했다. 카메라 2건은 존재하지 않는 경로를 쓴 옛 fixture, TUI 3건은 위젯 구조와 마운트 가정이 바뀐 검사다. 검증을 약화시키지 말고 실제 사용 경로 검사로 교체한다.
- 보고서의 66.204 ms는 독립 SQLite 전체 조회와 직렬화 1회다. 1,939.372 ms는 `stream_chat` 첫 텍스트 조각까지, 2,141.302 ms는 완료까지의 보고값이다. UI 첫 표시·실제 예산 적용·OpenCode 동급 여부는 별도 검증한다.
- 보고 모델 `muse-glimmer-1.5-30b-iq8r-dflash`와 저장소 설정 `muse-glimmer-1.5-30b-pi-agent`가 다르다. 사용자 설정을 보존하고 `/v1/models`에서 명시한 ID를 검증한다. API 키 필요 여부도 실제 연결 결과로 확인한다.

## 3. 프로젝트 파일 구조 개편

```text
llm-vlm-webcam/
├── vlm-agents
├── vlm-agents.toml
├── pyproject.toml
├── uv.lock
│
├── packages/
│   ├── vlm-agents-core/src/vlm_agents_core/
│   │   ├── runtime.py           [신규] 서버 실행 상태 관리
│   │   ├── camera.py            [이동] 카메라·FFmpeg 관리
│   │   ├── watch_engine.py      [신규] 감시 작업 실행 및 종료
│   │   ├── lamp_watch.py        [수정] LAMP 감시
│   │   ├── event_tools.py       [수정] 세션 조회 범위 전달
│   │   ├── mcp.py               [수정] 명시적 전체 조회와 기본 거절
│   │   ├── watch.py             [유지] 이벤트 판정 상태 머신
│   │   ├── provider.py          [수정] 모델 연결과 추론
│   │   ├── bus.py               [확장] 상태 변경 이벤트 전달
│   │   ├── memory.py            [확장] 이벤트 조회
│   │   ├── session.py           [확장] 세션과 감시 규칙 저장
│   │   ├── config.py            [확장] 서버 설정
│   │   ├── tool.py              [수정] 도구 검증과 단일 실행 경로
│   │   ├── permission.py        [수정] 명시적 단발 승인
│   │   ├── workspace_tools.py   [보완] 경로·페이지·수정 검증 후 CLI 연결
│   │   ├── shell_tools.py       [수정] 결과 공유 제한
│   │   ├── terminal_pty.py      [수정] 양방향 입력과 터미널 복구
│   │   └── shell.py             [수정] 출력·기한·종료 관리
│   │
│   ├── vlm-agents-server/src/vlm_agents_server/
│   │   ├── __init__.py
│   │   ├── http_server.py       [수정] 비동기 HTTP 서버
│   │   ├── handlers.py          [수정] API 처리
│   │   ├── streams.py           [신규] SSE·미리보기 제공
│   │   └── snapshots.py         [수정] 최신 프레임 메모리 관리
│   │
│   ├── vlm-agents-sdk/src/vlm_agents_sdk/
│   │   └── __init__.py          [확장] 공통 서버 클라이언트
│   │
│   ├── vlm-agents-cli/src/vlm_agents_cli/
│   │   ├── tui.py               [수정] 서버 및 TUI 진입점
│   │   ├── tui_app.py           [수정] 서버 상태 구독
│   │   ├── app.py               [수정] 명령 처리
│   │   ├── commands.py          [수정] 서버 제어 명령
│   │   ├── dialogs/
│   │   │   ├── watch_dialog.py
│   │   │   └── model_dialog.py
│   │   └── widgets/
│   │       ├── event_panel.py
│   │       ├── watch_panel.py
│   │       └── status_bar.py
│   │
│   ├── vlm-agents-protocol/src/vlm_agents_protocol/
│   │   └── __init__.py          [확장] 상태·스트림 데이터 계약
│   └── vlm-agents-schema/src/vlm_agents_schema/
│       └── __init__.py          [확장] 공통 상태·규칙 정의
│
├── backend/src/
│   ├── watch.ts                 [정리] 전환 후 중복 판정 제거
│   ├── web.ts                   [수정] 대시보드 서버·프록시
│   └── http.ts                  [유지] HTTP 검증
│
├── frontend/src/
│   ├── main.tsx                 [수정] 대시보드 구성
│   ├── api.ts                   [신규] CLI 서버 API
│   ├── camera.ts                [수정] 미리보기 구독
│   ├── watch.ts                 [수정] 상태 타입
│   └── components/
│       ├── CameraPreview.tsx    [신규]
│       ├── WatchControl.tsx     [신규]
│       ├── EventTimeline.tsx    [신규]
│       └── ServerStatus.tsx     [신규]
│
├── benchmarks/compare.py        [수정] replay·watch·paired 실행 분리
└── tests/
    ├── test_context_provider.py
    ├── test_agent_workspace.py
    ├── test_interaction.py
    ├── test_shell_lifecycle.py
    ├── test_runtime.py
    ├── test_watch_engine.py
    ├── test_server_api.py
    ├── test_dashboard_sync.py
    ├── dashboard.test.mjs
    └── browser-watch.mjs
```

## 4. CLI 서버 내부 설계

### 4.1 Agent Runtime

신규 `runtime.py`에 서버 전체의 수명과 상태를 관리하는 `AgentRuntime`을 구현한다.

```python
class AgentRuntime:
    async def start(self): ...
    async def shutdown(self): ...

    async def connect_model(self): ...
    async def start_camera(self): ...
    async def stop_camera(self): ...

    async def start_watch(self, rule=None, *, expected_revision=None): ...
    async def stop_watch(self): ...
    async def update_rule(self, rule, *, expected_revision): ...

    def get_status(self): ...
    def get_events(self, limit=50, *, after_id=None): ...
```

서버 프로세스에서 Runtime 인스턴스를 하나만 생성한다. 모든 HTTP 요청과 CLI 명령이 동일한 인스턴스를 사용한다.

초기 버전에서는 현재 LAMP 서버의 단일 세션 제약에 맞춰 활성 카메라 1개와 활성 감시 규칙 1개를 지원한다.

감시 소유 세션은 서버가 유지한다. TUI에서 과거 채팅을 열어도 실행 중 감시의 소유자는 바뀌지 않는다. 채팅 세션, 감시 실행 ID, LAMP 전송 세션을 구분한다. 카메라·감시 제어 요청은 한 개의 비동기 락으로 상태 전이만 직렬화한다. 네트워크 추론과 SSE 전송 중에는 이 락을 잡지 않는다.

### 4.2 Camera Manager

기존 CLI의 카메라 코드를 Core로 이동한다.

- USB 웹캠, RTSP, 동영상 파일 지원
- FFmpeg 프로세스 단독 관리
- 기본 입력 해상도 448×336, 초당 2프레임
- 최신 프레임을 메모리에 유지
- 모델 추론과 웹 미리보기가 동일한 프레임을 공유
- 실시간 입력에서 대기 프레임 최대 1개 유지
- 카메라 연결이 끊기면 재연결
- 원본 영상과 JPEG의 디스크 저장 금지
- 장치·RTSP에는 최신 프레임 큐를 적용하고 파일은 순서와 EOF를 보존한다. 프레임 번호·수신 단조 시각·드롭 수를 기록한다. 구독자가 느려도 캡처를 막지 않는다.
- 감시만 중지하면 캡처와 로컬 미리보기는 유지하되 모델 전송과 LAMP 세션은 종료한다. 카메라 종료 시 메모리 프레임도 비운다.

### 4.3 Watch Engine

현재 `app.py`에 있는 다음 메서드의 실행 책임을 `watch_engine.py`로 이동한다.

```python
start_watch()
_watch_ffmpeg()
run_watch()
_watch_chat_fallback()
_watch_done()
stop()
```

감시 상태는 다음과 같이 관리한다.

```text
idle → starting → watching ⇄ analyzing
starting / watching / analyzing → recovering → watching
실행 중 상태 → stopping → idle
복구 불가 → error → 명시적 재시작 또는 중지
```

복구할 수 없는 오류는 `error`로 전환하고 원인을 대시보드와 CLI에 전달한다.

감시 규칙 변경은 서버에서 검증한 뒤 다음 검사부터 원자적으로 적용한다. 변경 시 이전 규칙의 연속 감지 횟수와 쿨다운 상태를 초기화하고, 이전 규칙으로 진행 중이던 응답은 폐기한다. 특히 기존 `LampWatcher.check` 내부에서 DB 저장까지 이루어진다. 응답 수신 후 `process_verdict`를 호출하기 직전에 실행 ID와 규칙 버전을 재확인한다. 저장된 `EventRecord` 하나로 SQLite, SSE, JSONL, 화면의 ID와 시각을 맞춘다.

### 4.4 통신 방식

| 용도 | 방식 |
|---|---|
| 상태 조회·감시 제어 | HTTP REST |
| 실시간 이벤트·상태 변경 | SSE |
| 웹캠 미리보기 | MJPEG |
| 모델 추론 | 기존 Radiance HTTP API |
| 터미널과 서버 통신 | Python SDK |

기존 `ThreadingHTTPServer`의 요청별 `asyncio.run()` 구조를 제거한다. `aiohttp` 기반의 단일 비동기 HTTP 서버로 전환하고 Runtime과 이벤트 루프를 공유한다.

## 5. CLI 서버 API 설계

기본 주소는 `http://127.0.0.1:8767`로 유지한다.

| Method | Endpoint | 기능 | 웹 허용 |
|---|---|---|---|
| GET | `/health` | 서버 생존 확인 | O |
| GET | `/api/status` | 전체 상태 조회 | O |
| GET | `/api/camera/preview` | 실시간 미리보기 | O |
| GET | `/api/camera/devices` | 카메라 목록 | X |
| POST | `/api/camera/start` | 카메라 시작 | X |
| POST | `/api/camera/stop` | 카메라 종료 | X |
| GET | `/api/watch/rule` | 현재 규칙 조회 | O |
| PUT | `/api/watch/rule` | 감시 조건 변경 | O |
| POST | `/api/watch/start` | 감시 시작 | O |
| POST | `/api/watch/stop` | 감시 중지 | O |
| GET | `/api/events` | 이벤트 기록 조회 | O |
| GET | `/api/stream` | 실시간 상태·이벤트 구독 | O |
| POST | `/api/chat` | 모델 질의 | X |
| POST | `/api/model/connect` | 설정된 서버 연결·모델 선택 | X |
| POST | `/api/shutdown` | CLI 서버 정상 종료 | X |

웹에서 감시 시작을 요청하면 서버가 설정된 카메라를 자동으로 활성화한다. 감시 중지 후에는 기존 미리보기를 유지하고, 카메라 자체 종료는 CLI에서 수행한다.

기존 SDK의 `POST /api` 규칙 등록과 이벤트 조회는 인증된 CLI 호환 경로로 유지한다. 기존 snapshot 메타데이터는 감시 입력과 분리한다. 브라우저에서 범용 `POST /api` 경로를 사용할 수 없다.

- 규칙은 `prompt, interval_sec, confirm, cooldown_sec, severity` 다섯 필드를 공유한다. 첫 버전에서는 다른 설정을 웹으로 변경할 수 없다. `PUT`은 전체 규칙과 `expected_revision`을 받는다. 적용 성공 시 revision을 1 증가시키고 양쪽 UI에 알린다. 구버전 요청은 409와 현재 버전을 반환한다.
- `start`는 저장된 규칙을 쓰거나 요청에 담긴 검증된 새 규칙을 한 번에 적용한다. 중복 시작으로 새 프로세스를 만들지 않는다. `stop`은 반복 호출해도 안전하다. 최초 프레임을 받기 전에는 `starting`으로 표시한다.
- `/api/stream`은 상태, 규칙 변경, 감시 시작·중지, 이벤트 저장, 오류를 SSE로 제공한다. 재연결은 최신 상태 및 마지막 DB 이벤트 ID 이후 내역으로 복구한다. SSE와 HTTP가 중복으로 전달한 레코드는 ID로 합친다.
- 브라우저용 경로는 위 O 항목만 허용한다. CLI 전용 `/api/chat`은 모델 입력과 스트림을 중계한다. 파일·셸 도구 실행과 승인 자체는 TUI 내부에서 처리한다.

### 상태 조회 응답 예시

```json
{
  "server": {
    "status": "running",
    "uptime_sec": 3600
  },
  "model": {
    "id": "muse-glimmer-1.5-30b-pi-agent",
    "connected": true,
    "lamp": true
  },
  "camera": {
    "source": "/dev/video0",
    "status": "streaming",
    "fps": 2
  },
  "watch": {
    "status": "watching",
    "run_id": "run-example",
    "revision": 3,
    "prompt": "사람이 화면에 등장한다",
    "interval_sec": 5,
    "confirm": 2,
    "cooldown_sec": 60,
    "severity": "info"
  },
  "events": {
    "count": 12
  }
}
```

### 보안 및 권한

- Radiance API 키는 CLI 서버에서만 관리한다.
- 브라우저에 모델 API 키를 전달하지 않는다.
- CLI 서버와 웹 서버는 기본적으로 루프백 주소에만 바인딩한다.
- CLI 제어용 토큰과 대시보드용 제한 토큰을 구분한다. 서버 시작 때 로컬 사용자 전용 권한으로 발급한다. Node 프로세스에는 대시보드 권한만 전달한다. 브라우저는 일회용 접속 링크를 교환해 동일 출처 전용 세션 쿠키를 사용한다.
- 웹 프록시는 허용된 API만 전달하고 임의 목적지 요청을 차단한다.
- 터미널 셸 실행, 파일 수정, 모델 변경 기능은 대시보드에 노출하지 않는다.
- 감시 세션은 서버가 관리하며 웹과 TUI가 동일 세션에 연결된다.

## 6. 웹 대시보드 UI 구성

웹 브라우저의 `getUserMedia()` 호출과 모델 직접 호출을 제거한다.

```text
┌─────────────────────────────────────────────────────┐
│ VLM Agents Dashboard                              │
│ ● CLI Online   ● Model Online   ● Camera Online    │
├─────────────────────────────────┬───────────────────┤
│                                 │ 감시 제어         │
│                                 │                   │
│                                 │ 상태  ● 감시 중   │
│       실시간 카메라 미리보기      │                   │
│                                 │ 감지 조건         │
│                                 │ [사람이 등장한다] │
│                                 │                   │
│                                 │ 검사 주기   5초   │
│                                 │ 확인 횟수   2회   │
│                                 │ 쿨다운     60초   │
│                                 │                   │
│                                 │ [적용] [감시 중지]│
├─────────────────────────────────┴───────────────────┤
│ 이벤트 타임라인                                      │
│                                                     │
│ 14:32:05  WARNING  사람이 화면에 등장함              │
│ 14:28:12  INFO     현관문이 열림                     │
│ 14:20:31  INFO     차량이 주차장에 진입함             │
├─────────────────────────────────────────────────────┤
│ FPS 2.0 │ 추론 지연 1.2s │ 이벤트 12건 │ 실행 1h     │
└─────────────────────────────────────────────────────┘
```

대시보드 접속 시 서버 상태와 최근 이벤트를 조회하고 이후 SSE로 갱신한다. 연결이 끊어지면 오프라인 상태를 표시하고 자동 재접속한다.

새로고침이나 브라우저 종료가 실제 감시 작업을 변경하지 않도록 한다.

## 7. 실행 명령어 개편

아래 명령어는 개편 완료 후 제공할 인터페이스다.

### CLI 서버 실행

```bash
./vlm-agents serve
```

### 터미널 에이전트 연결

```bash
./vlm-agents
```

기존 서버가 실행 중이면 자동으로 연결한다. 실행 중인 서버가 없으면 로컬 백그라운드 서버를 한 번만 시작한 뒤 연결한다.

### 웹 대시보드 실행

```bash
./vlm-agents dashboard
```

노트북에서 기존 Node 웹 서버를 실행하고 터미널에 표시되는 일회용 링크를 연다. 아래는 인증 후 사용하는 기본 주소다.

```text
http://127.0.0.1:8765
```

### 감시 즉시 시작

```bash
./vlm-agents watch \
  --prompt "사람이 카메라 화면에 등장한다" \
  --interval 5 \
  --confirm 2 \
  --cooldown 60
```

`watch`는 CLI 서버에서 감시를 시작하고 이벤트를 구독한다. `--json`은 기존 JSONL 형식을 보존한다. 터미널을 닫거나 Ctrl+C로 구독을 종료해도 감시는 계속된다. 감시 중지 명령을 시작 시 명확히 안내한다.

### 서버 상태 및 종료

```bash
./vlm-agents status
./vlm-agents stop
./vlm-agents shutdown
```

`stop`은 감시 중지, `shutdown`은 CLI 서버 전체 종료로 구분한다.

TUI에서 `/quit`을 입력하면 클라이언트만 종료한다.

### 설정 파일

기존 `vlm-agents.toml`을 확장한다.

```toml
[server]
url = "http://127.0.0.1:8000/v1"
model = "muse-glimmer-1.5-30b-pi-agent"
reasoning_effort = "low"

[agent]
host = "127.0.0.1"
port = 8767

[dashboard]
host = "127.0.0.1"
port = 8765

[camera]
source = "/dev/video0"
width = 448
height = 336
fps = 2

[watch]
auto_start = false
prompt = "사람이 화면에 등장한다"
interval_sec = 5
confirm = 2
cooldown_sec = 60
severity = "info"
```

카메라 선택은 `VLM_AGENTS_CAMERA` → `[camera].source` → `[server].camera` 순이다. API 주소·모델·키는 기존 환경 변수 우선순위를 유지한다. `auto_start`는 앱 재시작 정책이고 `WatchRule.enabled`는 규칙 유효 상태다. 위 설정은 예시이며 실제 장치 경로와 모델 ID를 확인한다. 서버 재시작 후에는 마지막 감시 규칙을 복원하고 사용자가 명시적으로 자동 시작을 활성화한 경우에만 감시를 재개한다.

## 8. 개발 순서 및 완료 기준

| 단계 | 작업 | 완료 기준 |
|---|---|---|
| W0 | 현재 작업 보호와 테스트 재구성 | 로컬 임시 환경에서 실패 사례가 재현되고 실모델 호출 0건 |
| W1 | FFmpeg·판정·세션 안정화 | 실제 argv, 한 건 한 알림, 취소·소유권·MCP 검증 |
| W2 | Camera·WatchEngine·Runtime 추출 | 프레임 적체 방지, 규칙 변경 경합, 종료·재연결 통과 |
| W3 | 비동기 서버·SDK·실행기 | 두 클라이언트가 같은 서버를 제어하고 종료 시 자원 회수 |
| W4 | TUI·CLI 전환 | 초기 표시·취소·명령 라우팅 및 독립 감시 유지 |
| W5 | 웹 대시보드 전환 | 모델 직접 요청·브라우저 캡처 0건, 양방향 동기화 |
| W6 | 세션 예산·추론 스트림 | 실제 요청 크기 제한, 손상 응답으로 쓰기 0회 |
| W7 | 터미널 전용 작업 도구 | 읽기·승인·편집·셸·PTY, 웹 접근 차단 |
| W8 | 통합·성능·배포 | 합성 비교와 실제 모델·장비 결과를 분리해 보고 |

### 필수 통합 테스트

- 웹에서 감시를 시작한 후 브라우저를 종료해도 감시가 지속된다.
- CLI에서 감시를 시작하면 웹에서 1초 이내에 상태가 변경된다.
- 웹에서 규칙을 변경하면 CLI에 동일한 규칙이 표시된다.
- 브라우저를 여러 개 열어도 카메라 캡처 프로세스는 하나만 존재한다.
- 웹과 CLI에서 동시에 감시 시작을 요청해도 감시 작업이 중복 생성되지 않는다.
- Z840 연결이 끊어지면 복구 중 상태를 표시하고 연결 복구 후 감시를 재개한다.
- 잘못된 모델 응답은 이벤트로 기록하지 않는다.
- 서버 종료 시 FFmpeg, HTTP 연결, LAMP 세션을 모두 정리한다.
- 대시보드에서 셸 실행과 파일 수정 API에 접근할 수 없다.

### 성능 및 인수 기준

- 실제 요청 준비 p95 25 ms, 첫 텍스트 델타부터 첫 화면 반영 p95 100 ms, 취소 입력부터 busy 해제 p95 250 ms를 초기 목표로 한다. 동일 환경의 1회 예열 후 21회 측정한다. 목표를 충족하지 못하면 결과와 병목을 남긴다.
- OpenCode와의 공통 작업 C1~C6, 영상 전용 작업 V1~V3을 분리한다. 실제 모델·권한·입력이 맞지 않으면 동급 판정은 보류한다.
- 합성 검사 통과 후 실제 노트북 웹캠과 Z840에서 30분 연속 실행, 터널 중단·복구, UI 종료·재접속을 확인한다. 미실행 항목은 완료로 표시하지 않는다.

구현 절차와 테스트별 기대 결과는 [전체 수정 프롬프트](./PROJECT_REFACTOR_PROMPT_2026-12-31.ko.md)를 따른다. 현 문서는 계획이며 실행 파일의 새 명령과 API는 아직 구현 대상이다.
