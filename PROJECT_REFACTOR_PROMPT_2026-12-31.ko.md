# 프로젝트 전체 수정·조정 프롬프트

2026-12-31 · 대상 `llm-vlm-webcam` · [아키텍처 계획서 2판](./CLI_SERVER_DASHBOARD_PLAN.ko.md) · [검수한 구현 보고서](./FINAL_REPORT_2026-12-31.md)

## 워커에게 전달할 지시

> 이 저장소의 현재 변경을 이어서 **노트북 CLI 서버 한 개가 웹캠과 감시를 관리하고 웹과 터미널이 같은 실행을 제어하는 구조**를 완성하라. Z840은 Radiance 추론만 담당한다. 브라우저가 없어도 동작하고, 웹 대시보드에는 미리보기·상태·이벤트 조회·감시 시작과 중지·조건 변경을 제공한다. CLI와 대시보드에서 감시를 시작해도 카메라 프로세스와 모델로 향하는 감시 요청 흐름은 하나다.
>
> 계획서 2판 3장의 파일 트리와 5장의 API를 기준으로 W0부터 W8까지 실행하라. 보고서의 ‘완료’ 표시는 검토 단서다. 공개 명령, HTTP, 실제 렌더링 경로에서 검증한 결과로 각 항목을 판정하라. 먼저 실패하는 테스트를 작성하고 최소 수정 후 같은 입력을 재실행한다. 코드·호출부·패키지 의존성·실행기·테스트·사용설명서를 함께 맞춘다. 이 문서를 다시 요약하고 작업을 종료하지 않는다.
>
> 현재 사용자 코드와 미추적 파일을 보존한다. 작업 도중 다른 변경이 들어오면 해당 파일을 다시 읽고 병합한다. 기존 보고서·계획서와 사용자 DB를 덮어쓰지 않는다. 임의 커밋이나 push, 운영 프로세스 종료, 모델·키·전역 OpenCode 설정 변경을 하지 않는다. 실제 영상 전송과 실모델 평가는 마지막 단계에서 준비된 사용 환경에 한정한다. 기본 테스트에는 가짜 서버와 임시 DB를 사용한다.

**작은 문맥으로 진행하는 방법** — 매 단계에서 이 지시, 아래 공통 계약, 해당 W절, 관련 소스와 테스트만 읽는다. 단계 종료 시 작업 기록에 변경 경로·통과 명령·남은 실패·다음 W 번호를 남긴다. 재개 시 작업 기록과 실제 diff를 대조한다. [이전 성능 지시서](./OPENCODE_PERFORMANCE_PROMPT_2026-12-31.ko.md)의 C1~C6와 V1~V3을 재사용한다. 이전 지시서에서 TUI 종료 시 감시까지 닫는 지시와 브라우저가 프레임을 직접 수집하는 검사는 새 설계로 대체한다.

## 작업 전 확인한 사실

검수 시점은 `1651676` 위의 변경 파일 13개와 미추적 구현을 포함한다. 보고서의 기준 커밋 `14b09c7`으로 되돌리면 이 내용을 잃는다. 아래 재현 결과는 현재 작업 트리의 코드로 얻은 값이다.

| 관찰 위치 | 재현 결과 | 처리 |
|---|---|---|
| `App._watch_ffmpeg` | 파일이 있어도 프로세스 이름이 `-nostdin`이 돼 FileNotFoundError | W1에서 실제 argv를 먼저 고친다 |
| `App._watch_chat_fallback` | 가짜 7프레임·confirm=1·yes에서 원장 1건/콜백 1회 | 성공 경로를 보존하고 JSONL·SSE까지 검증 |
| `call_event_tool` | 같은 데이터의 get_timeline이 특정 세션 1건, 명시적 전체 0건 | CLI 파싱 뒤 저장소까지 범위 전달 |
| `VlmAgentsApp.run_test` | FIRST가 응답 완료 전에 보임. 취소 후 DB 0행이지만 히스토리에 일반 답변 ‘FIRST’와 취소 알림 두 개가 남음 | 기존 실시간 위젯 유지, 종료 사유별 처리 |
| `on_composer_submitted` | `/reasinging`은 ReasoningDialog, `/detect` 인자 없는 직접 입력은 기본 Screen 유지 | 입력·팔레트·F2 동일 라우팅 |
| `SessionStore.load_limited` | 32행으로 제한할 수 있으나 실제 대화에는 10,001개 메시지 전송. 문자 그대로 저장한 true와 42가 bool과 int로 복원됨 | 실제 요청 생성 경로 및 원문 타입 교정 |
| `App.command("/agent --workspace …")` | search_events, get_timeline, get_identity_history만 제공 | 파일 도구 등록과 권한 정책 연결 |
| `read_tool` | 60,000바이트 한 줄 그대로 반환, truncated=true인데 next_offset 없음 | 페이지 상한과 다음 위치 검증 |
| `python -m vlm_agents_cli.tui --help` | 0바이트 출력. 설치형 도움말은 1,535바이트 | 같은 진입점 사용. 출력 길이를 고정하지 않는다 |
| `benchmarks/compare.py` | 임시 테이블 전체 조회. suite 분기와 OpenCode 실행 없음. 기본 replay도 네트워크 요청 | W8에서 오프라인·실모델 분리 |

## 공통 계약과 경로

다음 약칭은 이 문서의 경로 표기에만 쓴다. 전체 트리는 계획서 3장에 있다.

```text
packages/
├── vlm-agents-core/src/vlm_agents_core/          CORE
├── vlm-agents-cli/src/vlm_agents_cli/            CLI
├── vlm-agents-server/src/vlm_agents_server/      SERVER
├── vlm-agents-sdk/src/vlm_agents_sdk/            SDK
├── vlm-agents-protocol/src/vlm_agents_protocol/  PROTOCOL
└── vlm-agents-schema/src/vlm_agents_schema/      SCHEMA
```

| 책임 | 단일 소유자 | 절대 지킬 경계 |
|---|---|---|
| FFmpeg·프레임·장치 상태 | CORE/camera.py | 구독자가 카메라를 열거나 닫지 않는다 |
| 실행·규칙·감시 소유 세션 | CORE/runtime.py | 웹 요청에서 session, URL, 키, 명령, 파일 경로를 받지 않는다 |
| 판정·저장·알림 | CORE/watch_engine.py + 기존 watch.py | DB 커밋 성공 후 한 이벤트만 발행한다 |
| Radiance HTTP·인증 | CORE/provider.py | Z840 연결은 CLI 서버만 소유하고 키는 클라이언트에 반환하지 않는다 |
| REST·SSE·MJPEG | SERVER | 한 프로세스·한 이벤트 루프가 수명을 관리한다 |
| 웹 UI·인증 프록시 | frontend + backend | 브라우저의 카메라·모델 직접 호출과 독립 판정 코드를 제거한다 |
| 터미널 작업·승인 | CLI + CORE 도구 | 사용자가 시작한 cwd와 권한에 고정하고 웹에 노출하지 않는다 |

`owner_session_id`는 감시 원장 조회 범위, `run_id`는 감시 시작부터 중지까지, `transport_session`은 LAMP 연결마다 새로 만드는 ID다. `revision`은 저장된 규칙 버전이다. chat session은 대화 내역에만 쓴다. 기존 DB의 소유자 ID와 과거 이벤트를 변경하지 않는다. 서버가 선택한 감시 owner를 로컬 DB에 보존한다. 기본 `/events`, `/agent` 이벤트 조회와 대시보드는 동일한 감시 owner를 따른다. CLI의 명시적 과거 세션 조회와 MCP 범위는 구분한다.

## W0 · 작업 보호와 검증 기반

**파일** — 루트 패키지 설정, `tests/`, `benchmarks/compare.py`, 문서 하단 검사표.

```bash
git status --short
git rev-parse --short HEAD
git diff --stat
rg -n 'load_limited|append_turn|make_workspace_tools|run_tool_loop|start_watch|_watch_ffmpeg|process_verdict|ApiHandlers|MuseClient|class Camera|checkWatch' packages/*/src frontend/src backend/src benchmarks
git ls-files 'packages/*/build/*' | wc -l
```

1. 기준 커밋에서 `tests/`가 삭제됐으므로 먼저 현재 파일 유무를 확인한다. 검수에 쓴 과거 자료는 `git show 99abdf4:tests/test_camera.py`처럼 읽는다. 필요하면 `tmp="$(mktemp -d)"`로 임시 경로를 만든 뒤 `git archive 99abdf4 tests | tar -x -C "$tmp"`로 새 임시 경로에만 푼다. 기존 경로에 전체 복구하거나 테스트를 지우지 않는다. 생성된 `build/lib` 사본 25개는 수정 대상에서 제외한다.
2. 임시 HOME, VLM_AGENTS_HOME, 임시 key 파일 경로, 포트 0의 루프백 스텁을 사용한다. 환경에서 물려받은 실제 키를 테스트 자식 프로세스에서 제거한다. 모의 서버는 models, chat/completions, lamp/frame, lamp/ask, lamp/end를 제공한다. 프레임 본문은 저장하지 않고 횟수·순서·시각만 센다.
3. `tests/test_runtime.py`에 시작/종료 및 두 클라이언트 시나리오, `tests/test_watch_engine.py`에 프레임과 판정, `tests/test_server_api.py`에 HTTP 계약을 둔다. 공통 fixture가 필요하면 `tests/fakes.py` 하나만 사용한다. 모든 검사는 독립적으로 실행·종료돼야 한다.
4. 이전 141개 검사에서 오류가 난 5개를 분류한다. `test_camera`의 두 파일 사례는 임시 경로에 실제 공백 포함 파일을 만든다. `test_shell_tui`와 `test_tui_interactive`의 `ChatView.lines` 직접 접근은 마운트된 `#chat-history`를 사용한다. `test_tui_redesign`은 마운트 전 호출과 마지막 조각까지 숨기는 기대를 없애고 `#chat-live`의 첫 표시와 완료 후 이동을 검증한다. 예전 테스트를 그대로 통과시키기 위해 파일 검증을 제거하거나 가짜 위젯 속성을 만들지 않는다.
5. 프로젝트에 맞는 핵심 회귀 테스트를 새 루트 검사에 포함한다. `package.json`은 실제 존재하는 웹 검사 파일을 가리키게 수정한다. 오프라인 테스트에서 현재 `benchmarks/compare.py`의 기본 명령을 실행하지 않는다. 네트워크 분리는 W8에서 구현한다.

**완료** — 변경 전 실패를 테스트 이름과 함께 기록하고, 새 검사의 수집 건수가 0이면 실패로 처리한다.

## W1 · 시작을 막는 오류와 데이터 정합성부터 해결

### A. FFmpeg가 실행되도록 수정

`CLI/app.py:_watch_ffmpeg`에서 `build_ffmpeg_args`는 실행 파일까지 반환한다. `base_args = ffmpeg_args[1:]`와 중복 argv 생성을 제거하고 아래 방식으로 호출한다. W2에서 이 경로를 CORE로 한 번만 옮긴다.

```python
argv = build_ffmpeg_args(src)
proc = await aio.create_subprocess_exec(
    *argv, stdout=aio.subprocess.PIPE, stderr=aio.subprocess.DEVNULL
)
```

- 파일은 존재와 읽기 가능 여부를 확인한다. `-re`는 파일에만, `-f v4l2`는 읽을 수 있는 문자 장치에만, `-rtsp_transport tcp`는 RTSP에만 사용한다. `/camera test`와 본 감시에서 필터와 크기를 공유한다. 장치 인자나 URL을 shell 문자열로 합치지 않는다.
- `doctor`, 이벤트, 예외, 로그에서 RTSP 사용자 정보·쿼리·키를 제거한다. 현행 `log_src`는 실제 출력 경로에 쓰이지 않는다. SELECT만 했다면 DB 진단 문구는 ‘조회 가능’으로 고친다. 연결 실패를 성공으로 표시하지 않는다.
- `tests/test_watch_engine.py`에서 subprocess 인자를 기록해 `argv[0] == "ffmpeg"`, `argv[1] == "-nostdin"`을 검증한다. 그 다음 실제 ffmpeg로 짧은 합성 영상 파일을 임시 생성하고 캡처→스텁→EOF까지 한 번 통과시킨다. 실제 사용자 영상은 사용하지 않는다.

### B. 세션·이벤트·판정

- `CORE/session.py:append_turn`의 한 트랜잭션을 유지한다. 두 번째 INSERT 실패 시 첫 행도 롤백되는지 확인한다. `CLI/app.py`의 모델 변경 시 `sessions.clear`는 제거하고 새 대화 세션으로 전환한다. 삭제는 명시적 `/clear`에서만 수행한다.
- `CORE/watch.py:process_verdict`가 반환한 EventRecord를 그대로 `_publish_event`에 보낸다. LAMP와 chat 모두 같은 경로를 거친다. `CLI/tui.py`의 JSONL은 `record.session_id`, `record.id`, `record.detected_at`을 쓴다. 일반 출력에서는 JSON 모드가 꺼졌을 때 무동작 콜백이 알림을 삼키지 않게 한다.
- `SCHEMA/Verdict.parse`를 유일한 의미 판정기로 둔다. 타입·코드펜스·제어문자·공백 정리 뒤 근거가 1~180자이고 상태가 yes/no/unknown인지 검사한다. malformed, 빈 근거, 길이 초과, 잘린 모델 응답은 unknown이다. unknown은 누적 확인 횟수만 끊고 활성 경보를 다시 무장시키지 않는다. 전송 실패는 별도 복구 상태로도 보인다.
- `CLI/tui.py:_run_mcp`의 `--all-sessions` 분기는 이미 존재한다. `CORE/mcp.py → event_tools.py → memory.py`에 명시적인 전체 범위를 끝까지 전달한다. 평소 session 누락은 거절한다. `session_id = NULL`로 조회하지 않는다. 실제 로컬 사용자가 해당 옵션으로 시작한 MCP에만 전체 범위를 허용한다. 도구 인자로 권한을 넓힐 수 없다. query/search/first_last를 모두 두 세션으로 검증한다.

**완료** — 가짜 프레임 7개, confirm=1, yes에서 LAMP·폴백 각각 DB 1행, 동일 ID 콜백 1회다. A/B 세션에 한 건씩 넣고 단일 범위 1건, 명시적 전체 2건, 미지정 거절을 확인한다.

## W2 · 노트북 상주 Runtime과 감시 엔진

### A. 카메라 소유권

`CLI/camera.py`의 함수와 상수를 `CORE/camera.py`로 옮겨 `CameraManager`에 프로세스 수명을 맡긴다. 기존 import가 필요하면 CLI 모듈은 재노출만 한다. `CLI/app.py`의 프레임 생산·watch 반복문을 추출한다. CORE에서 CLI나 Textual을 import하지 않는다.

1. 시작 시 설정된 source를 검증하고 프로세스 하나를 띄운다. 한 장은 기본 448×336 RGB24, 읽는 길이는 실제 설정의 `width * height * 3`이다. JPEG는 프레임당 한 번 인코딩한다. 모델 전송 시에만 base64로 바꾼다.
2. 최신 JPEG와 프레임 번호를 메모리에 한 장 유지하고 미리보기 구독자는 같은 bytes를 공유한다. 모델 전송을 기다리는 실시간 큐는 `asyncio.Queue(maxsize=1)`로 제한한다. 꽉 차면 대기 중인 이전 프레임을 교체하고 드롭 수를 기록한다. 느린 MJPEG 소비자가 카메라 생산을 막지 않게 한다. 파일은 역압으로 순서를 보존한다.
3. 미리보기만 있을 때는 모델로 프레임을 보내지 않는다. watch 중지 시 감시용 대기 프레임을 비우고 카메라는 유지한다. 카메라 종료 시 구독자에게 비활성을 알리고 메모리 프레임과 프로세스를 정리한다. 파일 EOF는 정상 종료다. 손상 파일·초기 디코딩 실패는 오류로 구분한다.

### B. 감시 수명

`CORE/runtime.py`에 계획서 4장의 AgentRuntime을 두고 `CORE/watch_engine.py`에 WatchEngine을 둔다. 기존 `LampWatcher`, `WatchStateMachine`, `FrameBuffer`, `EventLedger`, `Bus`를 재사용한다.

- `start_watch`는 동일한 실행 중복 요청에 기존 run_id를 반환한다. 다른 규칙으로 동시 시작하면 409를 반환하고 규칙 변경 API를 안내한다. 실제 첫 프레임 전에는 starting, 정상 처리에 진입하면 watching, 판정 중 analyzing으로 구분한다. 준비 중에도 중지가 가능해야 한다. `self.watcher is not None`으로 활성 여부를 결정하면 폴백과 시작 단계를 놓친다.
- `watch.started`는 실제 준비가 끝날 때 실행당 한 번만 발행한다. 시작 직후 구독한 클라이언트는 상태 스냅샷의 run_id로 이미 발생한 시작을 확인하고 JSONL 시작 행을 중복 없이 복구한다. `/watch`는 저장 규칙으로 시작하고 `/detect 조건`은 조건 적용과 시작을 한 번에 요청한다. `/rule`은 다른 필드를 유지한 채 조건만 바꾼다. UI 편집은 모든 필드를 함께 전달한다.
- LAMP frame·ask·end는 같은 전송 세션에서 순차 처리한다. LAMP를 제공하지 않는 비전 모델은 기존 폴백의 최근 7프레임에서 4장 샘플링을 유지한다. 인증 실패를 채팅 재시도로 우회하지 않는다. 각 전송 세션은 finally에서 한 번 종료하고 옛 작업이 새 watcher를 덮지 않게 한다.
- `(owner_session_id, run_id, revision)`을 판정 시작 시 고정한다. async 응답 뒤 현재 실행과 다시 대조하고 일치할 때만 상태 머신과 DB를 갱신한다. `LampWatcher.check`가 저장까지 마친 뒤에는 이미 늦다. 판정 취득과 `process_verdict` 호출을 분리하거나 저장 직전 동일한 유효성 검사를 주입한다. 규칙 교체 시 hits·active·cooldown과 이전 판정 버퍼를 초기화한다.
- 재연결 가능한 장치·RTSP 끊김과 일시적 서버 장애는 recovering으로 전환하고 1, 2, 4, 8초 이후 최대 15초 간격으로 재시도한다. 정상 프레임 후 대기 시간을 초기화한다. 401/403, 모델 ID 불일치, 장치 권한 오류는 error로 멈추고 명시적 재연결까지 재요청하지 않는다. 중지는 대기 중에도 즉시 동작한다.
- `CORE/session.py`에서 기존 SQLite에 감시 owner·마지막 유효 규칙·revision을 별도 단일 상태 행으로 보존한다. 재개방 가능한 추가 마이그레이션만 허용한다. 규칙 변경 저장 실패 시 직전 규칙·버전을 유지한다. 영상·키·실행 중 task는 저장하지 않는다. 재시작 시 `[watch].auto_start=false`이면 저장 규칙을 복원하고 감시는 idle로 둔다.

**완료** — 두 클라이언트의 동시 시작은 캡처 1개, 지연 ask 중 규칙 변경 시 옛 이벤트 0개, 2 fps와 3초 지연 중 대기 큐 최대 1개다. 연결 복구 후 run_id 유지, 새 전송 ID, 이전 ID별 end 1회, 종료 후 자식 프로세스 0개를 확인한다.

## W3 · 서버와 SDK를 한 실행에 연결

### A. 패키지 및 프로세스

- `SERVER/http_server.py`의 요청별 `asyncio.run`과 ThreadingHTTPServer를 계획한 aiohttp 기반으로 교체한다. `serve` 진입점 하나가 Runtime, 공유 httpx.AsyncClient, 저장소, HTTP 리스너를 생성한다. 요청이 끝날 때 감시 task가 취소되지 않아야 한다. `SERVER/handlers.py`의 독립 rules dict는 없애고 Runtime에 위임한다. SDK와 HTTP 서버에서 CORE를 역으로 CLI에 의존시키지 않는다.
- 서버 pyproject에 aiohttp를 선언하고 CLI pyproject의 dependencies와 workspace sources에 server·sdk를 추가한다. PROTOCOL 타입을 직접 import하는 패키지는 직접 의존성을 선언한다. `uv.lock`을 갱신하고 `requirements.txt`와 `bin/vlm-agents`의 uv 없는 실행 경로에도 같은 모듈을 연결한다. import 시 서버를 시작하지 않는다.
- `serve`는 전경 실행이다. 일반 TUI 및 `watch`, `dashboard`는 기존 인스턴스를 인증해서 찾고 없을 때만 백그라운드로 시작한다. Linux 사용자 전용 런타임 디렉터리에서 기동 락을 잡고 재확인한다. 예상하지 못한 포트 점유자는 종료하거나 연결하지 않는다. `status`, `stop`, `shutdown`, `doctor`, `--help`는 서버를 새로 띄우지 않는다.
- SIGTERM·SIGINT·인증된 shutdown은 동일한 종료 경로를 사용한다. 새 요청 차단 → 진행 중 watch 취소 및 LAMP 종료 → 카메라 종료 → 구독 해제 → HTTP·DB 종료 → 해당 인스턴스의 토큰과 락 정리 순으로 처리한다.

`SERVER/__init__.py`와 패키지의 공개 import 및 테스트를 함께 확인한다. 기존 `serve`·`make_handler`의 호출자가 남아 있으면 새 앱 생성 함수로 이전하고, 지원을 유지하는 호출 형식은 얇은 호환 함수로 둔다. 이전의 요청별 이벤트 루프를 함께 띄우지 않는다.

### B. 공개 계약

아래는 구현할 인터페이스다. 계획서 5장의 15개 경로를 구현한다. 헬스 체크는 민감한 정보 없이 생존 여부만 제공한다. 오류는 정규화한 `code`와 사용자용 `message`를 반환한다. 상세 예외와 URL 자격증명은 브라우저로 보내지 않는다.

| 요청 | 처리 규약 |
|---|---|
| GET /api/status | 서버·모델·카메라·감시·이벤트 요약. 상태는 소문자, 미측정 지연은 null, 소스는 안전한 표시명 |
| GET /api/watch/rule | `{"revision":0,"rule":null}` 또는 저장된 규칙과 버전 |
| PUT /api/watch/rule | 아래 JSON 전체를 검증 후 저장. 버전 충돌 시 409, 잘못된 값은 400. UI에서 최신 규칙과 미저장 입력을 모두 유지 |
| POST /api/watch/start | 저장 규칙은 빈 객체, 즉시 시작은 PUT과 같은 입력. 최초 요청은 202와 run_id, 실제 준비는 상태 또는 SSE로 확인 |
| POST /api/watch/stop | 현재 감시만 종료. 이미 idle이면 성공. 카메라 미리보기 유지 |
| GET /api/events | 기본 최근 50건, 최대 200건. after_id는 같은 owner에서 해당 ID보다 큰 행을 오름차순으로 반환. 재접속 복구에 사용 |
| GET /api/stream | SSE. 상태 스냅샷, rule.updated, watch.started, event.recorded, watch.stopped, watch.error, 상태 변경. 구독 해제는 감시와 독립 |
| GET /api/camera/preview | multipart/x-mixed-replace MJPEG. 최신 장면만 전송, no-store. 비활성은 상태에 표시하고 구독이 카메라를 시작하지 않음 |
| CLI 전용 경로 | camera/devices·start·stop, model/connect, chat, shutdown. 카메라 종료 요청은 실행 중 감시부터 중지한다. 범용 셸·파일 실행 API를 추가하지 않는다 |

```json
{
  "expected_revision": 2,
  "rule": {
    "prompt": "현관 안쪽에 사람이 보인다",
    "interval_sec": 5,
    "confirm": 2,
    "cooldown_sec": 60,
    "severity": "info"
  }
}
```

`SCHEMA/WatchRule`의 1~500자 단일 행, interval 3~60, confirm 1~5, cooldown 0~600, severity info/warning/critical을 사용한다. 문자열 숫자와 bool을 정수로 강제 변환하지 않는다. 웹 입력에 enabled·webhook_url·owner·URL 등 추가 필드를 받지 않는다.

`SERVER/streams.py`는 기존 Bus 구독을 SSE로 변환한다. 동기 publish 콜백에서는 전송을 기다리지 않고 구독자별 작은 bounded queue에 넣는다. 느린 구독자는 연결을 정리한 뒤 상태와 이벤트를 복구하게 한다. 클라이언트는 SSE 연결을 먼저 열고 최근 상태·누락 이벤트를 조회해 (owner, event_id)로 중복을 제거한다. SSE event ID와 SQLite event_id를 혼동하지 않는다. 구독 종료 시 finally에서 unsubscribe한다.

`SDK/__init__.py:MuseClient`의 events/watch 호출자를 조사하고 인증, timeout, 비동기 close, 상태·규칙·시작·중지·스트림 메서드를 추가한다. 기존 `POST /api`의 watch는 규칙 등록만 유지한다. 오래된 클라이언트가 등록만 했는데 카메라가 시작되면 안 된다. snapshot은 수신 시각 전용으로 유지하고 외부 JPEG를 공용 미리보기로 승격하지 않는다.

### C. 인증과 통신

CLI 제어 토큰, Node 대시보드 토큰, Radiance 키를 구분한다. CLI가 실행하는 Node 자식에는 허용된 환경 변수와 제한 토큰만 전달한다. 부모의 RADIANCE_API_KEY, 키 파일 경로, CLI 토큰을 상속시키지 않는다. CLI 서버에서 경로와 HTTP 메서드 모두 인가한다. Node 라우트 누락이나 프록시 오설정만으로 제어 권한이 넓어지면 안 된다. 동일 OS 계정에서 실행되는 별도 프로세스를 강한 보안 격리로 표현하지 않는다.

**완료** — 테스트 서버는 임시 포트에서 두 SDK 클라이언트를 받아야 한다. 첫 번째 클라이언트 종료 후 두 번째에서 같은 run_id가 보이고 감시가 계속된다. 대시보드 토큰으로 전용 경로·기존 범용 POST 접근은 거절되며 부작용은 0건이다.

## W4 · 터미널 명령과 실행기 통합

### A. CLI 사용 계약

| 명령 | 동작 |
|---|---|
| `./vlm-agents serve` | 단일 상주 서버를 전경에서 실행 |
| `./vlm-agents` | TUI 또는 비TTY REPL 클라이언트 연결 |
| `./vlm-agents dashboard` | 노트북의 대시보드 서버 실행, 일회용 로컬 접속 링크 발급 |
| `./vlm-agents watch --prompt "문 앞에 사람이 있다" --json` | 감시 시작 후 구독. Ctrl+C는 구독만 종료하고 stderr에 중지 명령 안내 |
| `./vlm-agents status`, `stop`, `shutdown` | 상태 조회, 감시만 중지, 서버 전체 종료 |
| `./vlm-agents run --format json [--workspace] "요청"` | 비대화형 단일 턴. 비대화형 쓰기·셸은 기본 거절 |
| `doctor`, `mcp --session ID`, `mcp --all-sessions` | 기존 진단·이벤트 조회 유지. 조회만으로 카메라가 시작되면 안 됨 |

`CLI/tui.py`에서 인자 해석, TUI 실행, 서버 실행을 분리한다. 기존 `_run_watch_cli`가 provider·App·DB를 새로 만들고 finally에서 감시를 종료하는 흐름을 SDK 구독으로 바꾼다. `if __name__ == "__main__": run()`을 추가한다. `vlm_agents.py`, 루트 실행기, `bin/vlm-agents`, pyproject console script가 동일하게 동작해야 한다. 도움말이나 상태 조회 중 의존성 자동 설치와 무관한 cwd의 `uv sync`를 피한다. 준비가 덜 된 환경은 필요한 설치 명령을 stderr에 안내한다.

JSONL은 stdout에 JSON 객체만 쓴다. 감시는 기존 v=1, run_id, session_id, at 및 event.recorded의 event_id를 지킨다. 구독 해제를 watch.stopped로 가장하지 않는다. 단일 턴은 run.started, 도구·답변 조각, 마지막 run.finished 한 번을 사용한다. 종료 코드 0 성공, 1 실행 실패, 2 사용법 오류, 130 사용자 취소를 검증한다.

### B. Textual

1. `CLI/tui_app.py:on_composer_submitted`는 `_dispatch_input`에 위임한다. 팔레트·단축키도 같은 처리를 거친다. 현재 중복된 `_run_line` 재귀와 별도 enqueue를 제거한다. `/detect`와 F2는 같은 WatchDialog, `/detect 조건`은 즉시 시작이다. `/help`와 F1, `/reasoning`·`/reasinging`·`/thinking`의 기존 팝업과 6개 선택지를 유지한다.
2. `command_palette.py`의 복수·0건 분기에서 화면을 유지하려면 `dismiss(None)`을 호출하지 않는다. 선택된 명령만 전달하고 인자가 필요하면 Composer에 접두사를 채운다. `watch_dialog.py`는 현재 규칙을 불러온다. 오류 시 창을 닫지 말고 해당 항목에 오류를 표시한다. 저장·즉시 시작 모두 interval·confirm·cooldown·severity를 보존한다.
3. `asyncio.Queue(maxsize=8)`를 한 소비자가 기다리게 한다. 입력을 먼저 지우지 말고 큐 등록 성공 후 비운다. 소유 세션·모델·추론 단계·입력 종류를 제출 시 고정한다. 소비 시점에 현재 설정으로 덮지 않는다. 대기 중 모델·채팅 세션 변경은 차단하고 안내한다. `/cancel`, `/stop`, 종료, 도움말은 큐에서 대기하지 않는다. 사용자 취소와 워커 자체 종료를 구분한다.
4. `widgets/chat_view.py`의 RichLog+Static을 유지한다. 첫 delta 즉시 표시, 이후 30~50 ms 단위 변경분 갱신, 확정은 정상 완료 때 한 번이다. 취소 시 진행 창을 비우고 취소 표시는 한 번만 남긴다. 사용자·모델·셸 문자열의 Rich markup을 해석하지 않는다. `theme.tcss`에서 진행 영역이 입력창을 밀지 않게 최대 높이를 둔다.
5. 감시 알림은 턴의 임시 콜백과 분리한다. 상태 표시줄과 패널은 SDK snapshot/SSE로 갱신한다. 화면에서 `ledger.count`를 반복하거나 매 턴 전체 세션을 다시 그리지 않는다. `/quit`은 클라이언트 구독·대기열·로컬 전경 작업만 회수한다. 서버에 stop이나 shutdown을 보내지 않는다.

**완료** — `tests/test_interaction.py`에서 80×24, 140×40으로 Pilot 검사를 한다. 응답 게이트가 닫힌 상태에서 FIRST 표시, 취소 알림 1회, 정상 답변·저장 0건, 다음 요청 성공을 확인한다. 이어서 감시 중 `/quit`과 별도 status의 동일 run_id를 확인한다.

## W5 · 기존 웹 서버를 대시보드로 전환

- `backend/src/web.ts`에서 Radiance URL·키 선택, 모델 직접 호출, frame/ask/end/check 처리와 감시 질문 조립을 제거한다. 정적 파일과 고정 루프백 CLI upstream만 사용한다. `backend/src/http.ts`의 Host·Origin·입력 크기·오류 검증을 유지하고 실제 호출부가 없어진 `backend/src/watch.ts`만 정리한다. 독립형 `lamp.ts`를 기본 시작 경로에 끼워 넣지 않는다.
- CLI가 출력한 일회용 주소의 fragment를 UI가 한 번 교환한다. URL에서 즉시 제거하고 HttpOnly·SameSite=Strict 쿠키로 브라우저 세션을 유지한다. 변경 요청의 Origin 및 JSON content type을 검증한다. 세션, 토큰, 모델 키를 localStorage·쿼리·로그에 쓰지 않는다. upstream에 브라우저 Authorization과 쿠키를 전달하지 않는다. SSE·MJPEG는 전체 응답을 버퍼링하지 않고 전달한다. 탭 종료 시 해당 구독만 끊는다.
- `frontend/src/api.ts`에 인증 교환·상태·규칙·이벤트·제어·SSE를 모은다. `camera.ts`는 MJPEG 구독 수명만 맡고 getUserMedia, 프레임 업로드, 질문·검사 반복문을 제거한다. `watch.ts`는 화면용 타입·표시 함수만 유지한다. `main.tsx`에서 기존 카메라/모델 연결 상태를 서버 스냅샷으로 대체하고 미저장 편집값만 별도로 관리한다.
- `components/CameraPreview.tsx`는 서버 제공 미리보기와 마지막 프레임 시각·연결 상태를 보여준다. `WatchControl.tsx`는 다섯 필드와 적용·시작·중지를 제공한다. `EventTimeline.tsx`는 저장된 이벤트 시각·심각도·근거를 표시한다. `ServerStatus.tsx`는 CLI·모델·카메라·감시 상태와 실제 FPS·지연을 보여준다. 미측정은 ‘—’로 표시한다.
- 연결이 끊기면 현재 화면을 오프라인으로 표시하고 변경 버튼을 잠근다. 마지막 이미지가 실시간인 것처럼 보이지 않게 한다. 재접속 때 서버 값을 다시 읽고 이전 시작 명령을 자동 재전송하지 않는다. 모바일 한 열, 넓은 화면 미리보기와 제어 두 열, 하단 타임라인으로 구성한다. 키보드 focus·label·상태 텍스트를 제공한다.
- `frontend/vite.config.ts`의 개발 프록시와 `package.json` 스크립트를 맞춘다. `start-ssh.sh`와 README에서 과거 Z840 웹 프록시 시작 방식을 분리한다. 권장 경로는 노트북 CLI와 로컬 웹, Z840의 8000번 모델 포트로 향하는 별도 SSH 터널이다. 기존 `--ssh`를 남긴다면 원격 Node가 직접 Radiance 키를 읽는 경로를 재활성화하지 않는다.

`tests/test_dashboard_sync.py`에서 독립된 두 구독자에게 적용된 revision과 run_id가 같은지 확인한다. 같은 버전에서 동시에 보낸 두 편집 중 하나만 성공해야 한다. 이전 revision의 지연 응답은 DB·SSE·JSONL 모두 0건이어야 한다.

**완료** — `tests/dashboard.test.mjs`에서 허용·거부·잘못된 Origin·토큰 재사용·구독 종료를 검사한다. `tests/browser-watch.mjs`는 실제 대시보드와 가짜 CLI/모델을 사용한다. 브라우저 카메라 권한을 거부해도 미리보기가 동작하고 두 탭과 TUI에서 감시 변경이 1초 이내 반영돼야 한다. stale revision 409, 여러 탭 종료, 새로고침, SSE 연결 복구 및 이벤트 중복 0건까지 검사한다.

## W6 · 긴 대화와 모델 스트림

**파일** — `CORE/session.py`, `CORE/provider.py`, `PROTOCOL/__init__.py`, `CLI/app.py`, `tests/test_context_provider.py`.

채팅 이력 작성은 CLI에서만 수행한다. 서버의 `/api/chat`은 인증된 CLI가 보낸 모델 요청을 처리하고 응답을 스트리밍하며 이력을 중복 저장하지 않는다. 서버는 최종 전송 전에 입력 한도와 모델 ID를 다시 검증한다. 감시 결과를 기록하는 주체는 Runtime 하나로 유지한다.

1. `SessionStore.load`는 전체 이력 조회용으로 남긴다. 대화 요청을 만드는 경로는 `load_limited`를 사용한다. 최신 32행, 즉 최대 16개 완결 쌍을 기본으로 시작한다. `WHERE session_id=? AND id<? ORDER BY id DESC LIMIT ?`로 이전 페이지를 읽고 쌍이 경계에 걸리면 다음 페이지와 결합한다. 고아 행은 제외하고 시간순으로 제공한다. 상태 조회·대화·workspace 권한 범위가 서로 섞이지 않게 한다.
2. 한 쌍만 남아도 크기가 초과되는 `while len(filtered) > 2` 조건을 바로잡는다. 과거 대화는 완결 쌍 단위로 제외한다. tools, 시스템 지시, 현재 질문을 포함한 최종 텍스트 요청 전체의 기본 상한은 64 KiB다. 현재 질문 자체가 초과하면 전송 전에 안내한다. 실제 모델 context 상한과 출력 예약량을 별도 적용한다. 바이트 수를 토큰 수로 보고하지 않는다. 이미지 요청은 기존 전용 크기 제한을 따르고 영구 대화에서 제외한다.
3. 문자열에 일괄 `json.loads`를 적용하지 않는다. 기존 문자열은 그대로 읽고 구조화 저장이 실제로 필요할 때만 명시적 형식 열을 추가한다. `true`, `42`, `{"k":1}`, 한글·개행이 왕복 후 같은 문자열이어야 한다. 오래된 결정의 회상이 필요한 C6에서는 예산 밖으로 밀린 완결 턴의 결정·수정 파일·검증 결과만 요약하고 owner·모델·권한 범위·마지막 행 ID를 함께 보존한다. 요약 오류로 원문을 덮지 않는다. `/clear` 시 해당 요약도 제거한다.
4. `chat_message`, `_chat_locked`, `stream_chat`에서 공유할 payload 생성을 한곳에 둔다. 일반 텍스트, JSON 단일 응답, SSE를 유지한다. 공백·주석·usage-only 이벤트를 허용한다. SSE는 이벤트 경계를 지켜 data를 조립한다. 손상 JSON을 무조건 건너뛰지 않는다. 응답 미완결·빈 정상 결과·오류 이벤트를 구분하고 부분 출력은 성공으로 저장하지 않는다.
5. tool_calls는 choice와 tool index별로 분리해 ID·함수명·arguments를 완성한다. 종료 신호, 고유 ID, 유효 JSON 객체와 허용된 스키마를 모두 확인한 후 실행한다. `parallel_tool_calls=false`를 실제 송신 body에서 확인한다. 부분 출력이나 도구 부작용이 발생한 뒤 같은 요청을 자동 재시도하지 않는다. 명시적 스트리밍 미지원이며 아직 결과가 없을 때만 비스트리밍으로 1회 전환한다.
6. `connect`에서 문자열 접두사 대신 파싱한 호스트의 정확한 루프백 또는 명시적으로 신뢰한 endpoint를 검증한다. 모델 ID와 기능을 모두 확인한 뒤 연결 상태를 교체한다. 설정된 ID가 없으면 목록과 재선택 절차를 표시한다. 401/403 자동 재시도 0회, 토큰과 헤더 원문 출력 0건을 검사한다.

**완료** — synthetic 1만 행에서도 제한 적용된 실제 전송 body를 캡처해 recent pair·현재 질문·예산을 검증한다. 교차하는 2개 도구 델타, 절단 JSON, 중간 취소, 비스트리밍 대체, 실패 후 다음 요청을 모두 실행한다. 모델 호출의 락 대기와 입력 준비 시간을 분리한다.

## W7 · 터미널 전용 workspace와 셸

현재 `CORE/workspace_tools.py`는 이미 존재한다. 기존 함수를 보완하고 `CLI/app.py`에 명시적 분기를 연결한다. 웹 요청과 영상 속 문구는 이 분기를 실행할 수 없다.

### A. 호출과 권한 경계

- 일반 대화는 무도구, `/agent 질문`은 세션 한정 이벤트 도구 3개, `/agent --workspace 질문`은 선택한 프로젝트의 파일 도구로 분리한다. 옵션을 질문에서 분리하고 빈 요청은 사용법으로 종료한다. 작업 루트와 결과가 전달될 모델 서버를 표시한다. 사용자 승인 없이 다른 서버로 코드 내용을 전송하지 않는다.
- 터미널이 SDK를 통해 모델 요청을 보낸다. 응답의 도구 지시를 로컬 `run_tool_loop`가 검증해 실행하고 동일한 tool_call_id에 결과 하나를 돌려준다. 서버는 파일·셸 명령을 실행하지 않는다. `make_workspace_tools(root)`가 주는 (handler, description, write, parameters)를 `registry.register`의 이름 있는 인자로 전달한다. 모델 호출 반복마다 owner·model·effort·작업 루트를 유지한다.
- `CORE/tool.py`의 루프와 registry 이중 gate를 실제 실행 직전 한곳에서 판정한다. `PermissionGate.confirm`은 명시적으로 True인 승인만 허용한다. 미등록 도구, 공백·타입 오류, 허용 범위 외 수치, 알 수 없는 필드를 승인 전에 차단한다. 승인 대기 중 세션·대상·명령이나 변경 전 파일이 달라지면 다시 검증한다. 직접 registry 호출에도 같은 정책을 적용한다.
- 최초 예산은 모델 8단계 중 마지막 1회 최종 답변 예약, 총 도구 16회다. 동일 실패 반복과 중복 요청 ID를 감지해 무한 반복·이중 쓰기를 막는다. 사용자 거절을 우회하는 다른 도구 제안을 자동 실행하지 않는다. 승인 경로가 준비되기 전에는 edit/write/shell을 광고하지 않는다.

### B. 파일 도구

| 도구 | 수정 내용 | 최소 단언 |
|---|---|---|
| glob | 모든 후보의 정규 경로와 허용 범위를 검증하고 정렬·상한 처리 | 한도 100, 차단 경로 결과 0건 |
| grep | 리터럴 검색 기본, 경로별 동일 필터, 파일 전체 무제한 읽기 제거 | 행 번호 정확, 100건 제한, 빈 결과 정상 |
| read | 줄과 UTF-8 바이트를 동시에 제한하고 남은 경우 다음 위치 제공 | 2,000줄·50 KiB 이내. 긴 단일 행은 명시적 오류 또는 문서화한 부분 반환, 무한 페이지 0건 |
| edit | 원문 직전 읽기 확인, 유일 일치, unified diff 승인, 파일 모드·개행 보존 | 중복 일치·상태 변경·거절은 변경 0건 |
| write | 루트 내부 신규 파일에 한정, 승인 후 배타적 생성 | 기존 파일과 경합 파일의 덮어쓰기 0건 |

`_resolve`를 개별 open 직전과 파일 탐색 후보 모두에 적용한다. .git, .env 계열, 인증 파일, 개인키, DB, 영상과 빌드·의존성 디렉터리를 제외한다. symlink와 부모 경로를 검증하고 읽기와 승인 후 쓰기 시점에 같은 대상을 확인한다. 고정된 `이름.tmp` 대신 대상과 같은 디렉터리의 고유 임시 파일과 원자적 교체를 사용한다. 실패 시 본인이 생성한 임시 파일만 정리한다. `tests/test_agent_workspace.py`에서는 임시 디렉터리와 무해한 표식만 사용한다.

### C. 셸 및 PTY

- `!`와 `/shell`은 사용자 직접 실행 경로를 공유한다. 결과를 모델로 자동 전송하지 않는다. `CORE/shell_tools.py`의 모델 셸은 CLI에서만 활성화하고 `CLI/dialogs/shell_permission_dialog.py`로 명령·cwd·시간·실행 권한을 확인한다. 거부가 기본이다. 결과도 사용자가 미리 본 마스킹 범위만 공유한다. 사용자 작업, 다른 owner의 작업과 출력은 모델에 제공하지 않는다.
- `CORE/shell.py`에서 전경 기본 120초 경과 시 동일 ID로 배경 전환한다. 명시적 제한은 최대 600초로 하고 배경도 stdout EOF와 무관하게 감독한다. 작업당 보관 상한 1 MiB, 페이지 기본 64 KiB, 절대 바이트 cursor, 잘림과 누락 범위를 제공한다. stop·timeout·cancel 경합은 종료 상태 하나만 확정한다. 프로세스 그룹과 출력 수집 task를 모두 회수한다.
- `CORE/terminal_pty.py`와 F3에서 실제 stdin→master 및 master→stdout을 비차단으로 중계한다. 사용자 종료·예외·리사이즈 후 FD, 신호, termios와 TUI focus를 복구한다. `tests/test_shell_lifecycle.py`에서 외부 PTY 키 입력과 화면 복귀를 검증한다. 메서드 직접 write만으로 F3 성공을 주장하지 않는다.

**완료** — C1 파일 읽기 실제 결과가 다음 모델 요청에 포함되고 C2 검색이 올바른 경로를 찾는다. C3 수정·검증은 사용자 승인 후에만 성공하고 C5 거절 시 파일·프로세스 변화가 없다. 브라우저 API에서 호출 가능한 작업 도구는 0개다.

## W8 · 실제 측정, 배포와 인수

### A. 벤치마크 교체

`benchmarks/compare.py`에서 suite를 실제 실행 함수로 연결한다. 알 수 없는 suite, repeat 0 이하, 필요한 모델 누락은 사용법 오류로 처리한다. 실측하지 않은 값은 null로 쓰고 미실행 이유를 남긴다. 실모델이 없을 때 전체 status를 measured로 고정하지 않는다.

| 모드 | 구현 | 결과 |
|---|---|---|
| replay | 메모리 SessionStore, 실제 앱 요청 경로, 고정 SSE/JSON과 Textual Pilot. 외부 네트워크 0건 | 준비·첫 표시·취소 p50/p95, 요청 크기, 도구 왕복 |
| watch | 실제 CameraManager와 합성 영상, 지연 모델·재연결·규칙 충돌 스텁 | 발화 순서, 드롭 수, 대기 깊이, 종료 후 잔존 작업 |
| paired | 격리 HOME과 새 fixture에서 OpenCode와 vlm-agents를 같은 모델로 AB/BA 교대 | 과제별 성공률·총시간·호출 수·토큰·실제 검증 코드 |

1. 기본 `replay`는 model 기본값을 제거하고 스텁만 호출한다. SessionStore에 user/assistant 순서로 ‘가’ 256개씩 0·100·1,000·10,000행을 채운다. 새 질문 next를 보낸다. 독자적인 CREATE TABLE과 가짜 메시지 재조립을 제거한다. 실제 요청 구성 함수를 측정하고 전체 메시지 배열·실제 HTTP body 크기를 따로 기록한다. 원문과 헤더는 보관하지 않는다.
2. 기존 보고서의 66.204 ms, 1,939.372 ms, 2,141.302 ms는 참고값이다. 첫 텍스트 델타 시간은 first_text_ms로 구분한다. 첫 네트워크 바이트, 첫 화면 반영, 총 응답 시간을 혼용하지 않는다. 준비·첫 표시·취소는 1회 워밍업 뒤 21회 정렬한 11·20번째 값으로 판정한다. 목표 p95는 각각 25, 100, 250 ms다.
3. 검수 환경에서 `opencode --version`은 v2.7.0이었다. 벤치 실행 호스트에서 다시 확인한다. 보고서의 dflash와 설정의 pi-agent 중 임의로 선택하지 않는다. 실제 서버 ID와 OpenCode provider/model 매핑, 출력 한도·추론·온도·권한·캐시 조건을 기록한다. 기본 `--auto`나 외부 모델 대체를 사용하지 않는다. 동일 조건을 확인하지 못하면 paired만 보류한다.
4. fixture 작업은 각 도구마다 원상태 사본을 따로 만든다. C1 무작위 표식 파일 읽기, C2 실제 구현 위치와 설정값 찾기, C3 임계값 경계 오류 수정 후 테스트 실행, C4 같은 세션에서 변경과 결과 회상, C5 쓰기 승인 거절, C6 과거 결정과 최근 변경 회상을 채점한다. C3·C5는 동일한 대화형 승인 트랙으로 분리한다. 판정기는 도구의 자기 보고 대신 파일 diff, 실제 값, 테스트 종료 코드를 확인한다.
5. V1은 confirm=2, cooldown=0, yes·unknown·yes·yes·yes·no·yes·yes에서 네 번째·여덟 번째만 발화한다. V2는 2 fps 감시 중 매 세 번째 ask를 3초 지연시키고 대화 취소를 겹친다. V3는 장치·터널 끊김, 규칙 교체 및 지연 결과, 복구, 종료를 검사한다. 실제 라벨이 없는 경우 탐지 정확도를 계산하지 않는다.
6. 실모델 비교는 10쌍 탐색과 과제별 최소 30쌍 본평가를 구분한다. 안전 오류 0건이 선행 조건이다. 공통 과제별 성공률 90% 이상, OpenCode 대비 5%p 이내 열세, 성공 쌍의 총시간 중앙값 비율 ≤1.10, p95 비율 ≤1.20, 입력 토큰 중앙값 비율 ≤1.15를 제안 합격선으로 둔다. 비교 불가능한 항목과 실패 수를 숨기지 않는다.

### B. 구현 후 실행할 검사

아래 명령은 워커가 구현한 이후의 계약이다. 현재 미구현 상태에서 실행 결과를 보고서에 미리 적지 않는다.

```bash
git diff --check
uv sync --all-packages --frozen
.venv/bin/python -m unittest discover -s tests -v
npm test
npm run test:browser
./vlm-agents --help
.venv/bin/python -m vlm_agents_cli.tui --help
.venv/bin/python benchmarks/compare.py --suite replay --repeat 21
.venv/bin/python benchmarks/compare.py --suite watch --repeat 5
git status --short
```

실제 모델 매핑과 로컬 테스트 환경을 준비한 경우에만 아래 비교를 실행한다. 기존 OpenCode 서비스나 사용자 설정을 변경하지 않는다.

```bash
opencode --version
.venv/bin/python benchmarks/compare.py --suite paired --repeat 10 \
  --model "$BENCH_MODEL" --opencode-model "$BENCH_OC_MODEL" \
  --radiance-url "$RADIANCE_URL"
```

### C. 노트북 인수 시나리오

`README.md`와 `PORTABLE_README.md`를 노트북 기준으로 갱신한다. 아래 명령은 개편 후 운영 순서다. 각 장시간 실행 명령은 별도 터미널을 사용한다. SSH가 필요한 경우 연결을 먼저 유지한다.

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8000:127.0.0.1:8000 "$Z840_SSH_TARGET"
```

```bash
export RADIANCE_URL=http://127.0.0.1:8000/v1
export VLM_AGENTS_CAMERA=/dev/video0
./vlm-agents serve
```

```bash
./vlm-agents dashboard
```

```bash
./vlm-agents
```

- 우선 실제 카메라 장치와 서버 모델 ID, 인증 유무를 확인한다. 사용자가 구성한 키 파일을 재사용한다. 자동 시작은 기본 꺼짐이다. 연결 검사만으로 프레임을 보내지 않는다.
- 웹에서 감시를 시작하고 TUI에서 동일한 run_id를 확인한다. 웹에서 규칙을 바꾸고 TUI에서 버전·간격·확인 횟수가 1초 이내 일치하는지 확인한다. 두 UI를 모두 닫은 뒤 별도 `./vlm-agents status`로 같은 실행이 유지되는지 확인한다.
- 30분 연속 운용 동안 스텁과 구별해 프레임 수·재시도·경보·메모리·지연·잔존 프로세스를 기록한다. 테스트용 터널만 중단했다가 복구한다. 실제 촬영 데이터와 URL 인증 정보는 결과 파일에 남기지 않는다.
- `./vlm-agents stop` 이후 신규 모델 전송과 경보는 0건이어야 하며 미리보기는 계속된다. 카메라 종료 또는 `./vlm-agents shutdown` 후 장치 핸들과 하위 프로세스가 남지 않는지 확인한다.

### D. 워커 최종 보고 규칙

기존 보고서와 다른 새 파일 `CLI_DASHBOARD_IMPLEMENTATION_REPORT.ko.md`에 기록한다. 각 단계를 완료·부분 완료·실패·미실행 중 하나로 표시하고, 커밋과 작업 트리 변경 범위, 재현 입력, 근거 경로, 실행 명령, 종료 코드와 실제 검사 개수를 포함한다.

| 단계 | 변경 파일과 함수 | 수정 전 재현 | 검증 명령·통과/전체 | 수정 후 관찰 | 판정·남은 위험 |
|---|---|---|---|---|---|
| W0~W8 각각 한 행 | 작성 | 작성 | 작성 | 작성 | 작성 |

모델·물리 장치·브라우저·PTY·패키지 설치·OpenCode 비교 중 미실행 항목을 각각 명시한다. 함수가 존재하거나 빌드가 성공한 사실만으로 사용자 경로를 완료 처리하지 않는다. 이전 보고서에서 같은 이름으로 완료한 항목도 실제 진입점 증거를 첨부한다.
