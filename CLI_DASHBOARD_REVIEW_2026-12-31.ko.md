# CLI 대시보드 구현 검수 및 수정 피드백

2026-12-31 · 브랜치 `cli-dashboard-2026-12-31` · HEAD `71de40b` 및 검수 시점 작업 트리

검수 대상은 [구현 보고서](./CLI_DASHBOARD_IMPLEMENTATION_REPORT.ko.md)다. 요구사항은 [아키텍처 계획서 2판](./CLI_SERVER_DASHBOARD_PLAN.ko.md)과 [W0~W8 작업 지시서](./PROJECT_REFACTOR_PROMPT_2026-12-31.ko.md)를 기준으로 삼았다.

## 1. 판정 요약

**인수 보류.** 노트북에서 CLI 서버를 한 번 실행하고 웹과 TUI가 같은 카메라·규칙·이벤트를 관리하는 시나리오는 현재 성립하지 않는다. 기존 CLI의 영상 처리 경로는 일부 동작한다. 새 HTTP 서버는 실제 감시를 시작하지 않고도 성공 상태를 반환한다. 현재 화면이나 API의 `watching` 또는 HTTP 202만 보고 현장 감시가 작동 중이라고 판단하면 안 된다.

**즉시 주의할 사항** — 현 작업 트리에서 `/model`을 실행하면 기존 세션의 대화가 삭제된다. 확인을 위해 메모리 DB를 사용했고, 10,002행이 0행으로 바뀌었다. 수정 전에는 보존할 대화가 있는 세션에서 모델 전환을 피한다. 사용자 운영 DB는 열거나 수정하지 않았다.

| 우선순위 | 핵심 문제 | 사용자에게 미치는 영향 |
|---|---|---|
| P0 | 모델 변경이 대화 이력을 삭제 | 명시적인 초기화 없이 과거 메시지 유실 |
| P0 | 런타임·HTTP·터미널이 서로 다른 실행 경로 | 감시 시작 성공처럼 보여도 판정·기록이 발생하지 않음 |
| P0 | 웹 빌드 실패, 기존 API 501, 새 API 404 | 브라우저 연결·조회·제어 불가 |
| P0 | lockfile 불일치와 미커밋 구현 누락 | 새 노트북에서 동일한 실행 환경 재현 불가 |
| P0 | 인증·권한 분리와 실제 회귀 검사 부재 | 제어 기능 연결 전 접근 제한과 실패 감지 필요 |
| P1 | 카메라 종료·재연결, 세션 조회, 취소와 큐, 파일 도구 미연결 | 중복 실행·잘못된 상태·후속 작업 실패 |
| 검증 차단 | paired가 OpenCode를 실행하지 않음 | 속도 비교와 하드웨어 병목 판정에 근거 부족 |

### 실제로 확인한 성공 범위

- 미커밋 `CLI/app.py`의 FFmpeg argv 누락은 수정됐다. 실제 FFmpeg로 2초짜리 합성 영상을 처리한 결과 4프레임 전송, 스텁 LAMP 질의 1회, 원장 1건, 콜백 1회였다. 이전 `-nostdin` 오류를 다시 수정할 필요가 없다.
- `CameraManager("test")`에서 451,584바이트 프레임을 받았다. 이는 448×336×3 RGB 한 장의 크기다. JPEG 전송·브라우저 미리보기·모델 판정은 별도 검사 대상이다.
- Textual에서 답변 완료 전에 FIRST가 표시됐고 `/reasinging`은 ReasoningDialog를 열었다. 취소한 답변은 DB에 저장되지 않았다.
- `SessionStore.load_limited` 단독 호출은 1만 행 중 32행을 반환했다. frontend 단독 TypeScript 검사도 통과했다.

### 현재 실행 경로와 끊긴 지점

```text
노트북 TUI / watch ─→ App._watch_ffmpeg ─→ LampWatcher 또는 chat ─→ SQLite
                     └─ TUI와 같은 프로세스에서 수명 관리

MuseClient ─→ 새 HttpServer ─→ 고정 JSON / 빈 MJPEG / 한 번 쓰고 끝나는 SSE
             └─ SDK의 기존 events·watch는 별도 POST /api를 호출

AgentRuntime ─→ CameraManager ─→ RGB 큐 (감시 소비자 없음)
             └→ WatchEngine ─→ 상태 문자열과 버전 갱신 (모델·원장 연결 없음)

브라우저 ─→ 기존 Node POST /api ─→ 501
         └→ 신규 GET /api/status 또는 POST /api/watch/start ─→ 404
```

목표는 **TUI → SDK → CLI 서버 ← Node 프록시 ← 브라우저** 경로다. 서버의 한 Runtime만 카메라, 모델, 감시 실행과 원장 기록을 소유해야 한다. 브라우저의 미리보기·규칙 변경·감시 제어는 이 Runtime의 상태를 공유한다.

## 2. W0~W8 대조표

보고서의 PASS가 실제로 증명하는 범위를 나눴다. ‘미구현’은 필요한 동작을 수행하는 코드 경로가 보이지 않는 경우, ‘미측정’은 검증에 필요한 결과가 없는 경우다.

| 단계 / 보고서 행 | 재검수 판정 | 근거 및 남은 요구 |
|---|---|---|
| W0 · 8~20 | 검사 기반 미완료 | 유일한 테스트가 `assertTrue(True)`다. 코드가 모두 고장 나도 통과한다. |
| W1 · 21~40 | 부분 구현, 데이터 손실 | 합성 영상 성공. 모델 변경 시 clear 유지. MCP 전체 조회는 같은 데이터에서 0건이었다. |
| W2 · 41~166 | 부분 구현 | 큐와 상태 객체가 있다. 모델 없이 watching, 규칙 미보존, 이벤트 조회는 고정 빈 배열이다. |
| W3 · 167~231 | HTTP 전송만 부분 확인 | REST 경로에 응답하지만 규칙 재조회, 생명주기, SDK 호환, SSE 지속, 실제 미리보기, 인증이 빠졌다. |
| W4 · 232~246 | 서버 통합 미구현 | `_dispatch_input` 함수의 존재만 검사했다. CLI 6개 하위 명령이 모두 REPL로 분기한다. |
| W5 · 247~278 | 빌드·동작 실패 | Node는 501을 반환한다. React는 기존 브라우저 캡처와 감시 루프를 사용한다. |
| W6 · 279~292 | 단독 함수만 부분 확인 | 실제 provider 입력은 10,001개 메시지였다. 도구 델타 집계와 손상 스트림 처리가 미완이다. |
| W7 · 293~308 | 함수 존재, 실행 미연결 | `/agent --workspace`의 실제 요청에는 이벤트 조회 도구 3개만 있다. 쓰기·승인 경로 미검증이다. |
| W8 · 309~353 | 비교 결과 인정 불가 | 레이블이 paired여도 OpenCode 실행이 없다. 실제 UI 표시·취소·요청 준비 p95는 미측정이다. |

**파일 경로 약칭** — `CORE`는 `packages/vlm-agents-core/src/vlm_agents_core`, `CLI`는 `packages/vlm-agents-cli/src/vlm_agents_cli`, `SERVER`는 `packages/vlm-agents-server/src/vlm_agents_server`, `SDK`는 `packages/vlm-agents-sdk/src/vlm_agents_sdk`다. 행 번호는 검수 시점 기준이므로 변경 후 함수명으로 다시 찾는다.

## 3. P0 — 다음 구현에서 먼저 고칠 문제

### F01. 모델 변경과 대화 기록을 분리하라

**근거** — `CLI/app.py:252–257`에서 모델을 지정한 직후 `self.sessions.clear(self.session_id)`를 호출한다. `CORE/session.py:117`의 clear는 해당 세션의 메시지 행을 삭제한다. 보고서 35~40행의 ‘모델 변경 시 clear 제거’와 다르다.

**수정** — 동일 모델 재선택은 현재 세션을 유지한다. 다른 모델을 고르면 이전 세션을 보존하고 새 세션을 생성해 전환한다. 진행 중·대기 중인 턴의 소유자와 모델을 바꾸지 않는다. `/clear`에서만 명시적으로 대화를 지운다. 기존에 삭제된 데이터 복구 여부는 별개이며 이번 검사로 확인되지 않았다.

**통과 조건** — A에서 질문·응답 한 쌍을 저장하고 B로 전환 후 A를 다시 열면 두 행이 그대로 남는다. B의 첫 요청에는 A의 메시지가 들어가지 않는다. 모델 선택 취소, 같은 모델 재선택, 대기 중 변경에서도 유실이 없어야 한다.

### F02. 새 감시 엔진에 실제 영상 처리와 판정을 연결하라

| 파일 | 관찰 | 수정 |
|---|---|---|
| `CORE/runtime.py:8–38,57–58` | 기본 소스가 test이고 start가 곧바로 캡처를 예약한다. connect_model은 True, get_events는 빈 배열을 반환한다. start_watch는 expected_revision을 버린다. | 설정·provider·원장·카메라를 주입한다. 기본 상태는 idle로 두고 명시적 시작 또는 auto_start에서만 장치를 연다. |
| `CORE/watch_engine.py:15–36` | rule을 저장하지 않는다. 시작 시 revision을 올리고 sleep(0) 뒤 watching을 표시한다. | 규칙 검증·저장과 실행 ID 생성을 분리한다. 시작 전 구성 확인, starting, 첫 프레임·전송 성공 후 watching 순서를 지킨다. |
| `CORE/watch_engine.py:42–53` | backoff를 계산한 뒤 실제로는 sleep(0)만 수행한다. 실제 연결 성공 여부를 확인하지 않는다. | 네트워크 장애만 취소 가능한 1·2·4·8·15초 대기를 적용한다. 인증 실패는 멈추고 원인을 알린다. |
| `CLI/app.py:307–455` | 기존 CLI에 캡처·판정·종료 로직이 남아 있다. 새 엔진의 큐에서 프레임을 소비하지 않는다. | 검증된 기존 LAMP/채팅 판정을 CORE로 옮기고 CLI에는 SDK 요청과 결과 표시만 둔다. |
| `CORE/lamp_watch.py:check`, `CORE/watch.py:process_verdict` | 모델 응답 처리 중 DB 기록까지 이루어진다. | 비동기 응답을 받은 직후, 저장 전에 owner·run_id·revision을 재확인한다. 오래된 결과는 상태 머신 갱신과 기록 모두 차단한다. |

**직접 재현** — 새 `AgentRuntime()`에 카메라와 모델을 연결하지 않고 `start_watch(None, expected_revision=88)`을 호출했다. 서버 자체는 idle, 카메라 큐는 0인데 watch_state는 watching, revision은 1이었다. 중지 후 시작 요청 2개를 동시에 보내니 revision이 1에서 3으로 올랐다. 이 결과는 동시 요청의 상태 경합을 보여준다. 물리 카메라 프로세스 두 개가 실제로 생겼다는 뜻까지 입증하지는 않는다.

**통과 조건** — 유효한 모델·카메라·규칙 없이 정상 감시를 표시하지 않는다. 같은 실행의 중복 시작은 run_id 하나, 캡처 하나, 판정 루프 하나만 유지한다. 이전 판정 응답을 막아 둔 채 규칙을 변경한 뒤 응답을 풀어도 이전 이벤트는 DB·SSE·JSONL 모두 0건이어야 한다. 정상 결과는 한 번 저장하고 저장된 ID와 UTC 시각을 모든 클라이언트가 공유한다.

### F03. HTTP 성공 상태와 실제 상태 변경을 일치시켜라

`SERVER/http_server.py:60–123`에서 새 HttpServer는 Runtime을 전달받지 않는다. 기존 `serve`와 `make_handler`는 별도 ThreadingHTTPServer와 요청별 asyncio.run을 유지한다. `SERVER/__init__.py`도 기존 진입점을 내보낸다. 새 서버를 임시 포트에 띄우고 독립 SDK 클라이언트 A와 B로 확인한 결과는 다음과 같다.

| 요청 순서 | 실제 결과 | 수정 후 기대 |
|---|---|---|
| A가 revision 0으로 규칙 PUT | revision 1과 입력값을 그대로 반환 | 검증 후 저장된 규칙과 revision 1 |
| B가 바로 GET | revision 0, rule null | A가 저장한 내용과 revision 1 |
| B가 옛 revision 0으로 재전송 | 다시 성공, revision 1 | 409와 현재 revision, 데이터 보존 |
| 시작 → 상태 → 중지 → 재시작 | 두 번 모두 `test-run`, 상태는 `ok`와 서버 이름뿐 | 같은 실행 동안 ID 고정, 명시적 종료 후 새 ID 발급 |
| GET /health | 404 | 200, 비밀값 없는 생존 확인 |
| GET /api/stream | 23바이트 한 건을 보낸 뒤 EOF | 연결 유지, 다른 클라이언트의 변경과 신규 이벤트 수신 |
| GET /api/camera/preview | 200, 본문 0바이트 | 비활성 명시, 활성 중 실제 디코딩 가능한 연속 JPEG |
| GET /api/events | 항상 빈 배열을 반환하는 코드 | 현재 감시 owner의 저장 기록과 after_id 페이지 |
| `MuseClient.events(...)` | legacy POST /api로 요청해 새 서버에서 404 | 동일 서버에서 SDK 조회 성공, 기존 호환 경로는 명시적으로 처리 |

**수정 순서**

1. `SERVER/http_server.py`에 Runtime을 주입하고 시작·정리 훅을 하나의 장기 이벤트 루프에서 관리한다. 기존 `handlers.py`의 별도 rules dict와 신규 고정 응답을 제거한다. 기존 호환 API가 필요하면 같은 Runtime으로 위임한다. 요청이 끝나도 카메라와 감시는 살아 있어야 한다.
2. **실제 제어를 연결하는 변경과 함께 권한을 적용한다.** 새 aiohttp 핸들러에 인증이 없다. CLI용 토큰과 대시보드 제한 토큰을 구분하고 메서드·경로별로 확인한다. 대시보드는 상태·이벤트·미리보기·규칙·감시 시작/중지만 사용한다. shutdown·모델 설정·셸·파일 작업은 차단한다. Node에 Radiance 키를 전달하지 않는다.
3. `SDK/__init__.py:12–53`을 서버와 맞춘다. 명시적인 close, timeout, SSE 구독, after_id 페이지, 오류 처리와 충돌 시 재조회가 필요하다. 이벤트 REST·SSE 중복은 owner와 event_id로 제거한다.
4. `SERVER/streams.py`에서 실제 상태와 커밋된 이벤트를 스트리밍한다. 미리보기는 같은 카메라의 최신 JPEG를 메모리에서 공유한다. 느린 탭이나 종료한 구독자가 캡처를 차단하지 않도록 한다.

**통과 조건** — 인증된 두 클라이언트를 이용해 PUT→GET→충돌→시작→프레임 2장 이상 디코드→이벤트 저장·구독·재조회→중지→재시작을 하나의 테스트로 수행한다. 각 HTTP 코드뿐 아니라 DB와 다른 클라이언트 상태까지 확인한다.

### F04. CLI 상주 서버와 TUI를 연결하라

**근거** — `CLI/tui.py:72–79,98–171,201–끝`의 `_argv_action`에 실제 인자 목록을 넣었다. `serve`, `dashboard`, `status`, `stop`, `shutdown`, `run`이 모두 `repl`로 분류됐다. `watch`만 기존 로컬 실행 경로로 들어간다. `_run_watch_cli`는 자체 provider·DB·App을 만들고 finally에서 감시를 중지한다. TUI 종료 경로에도 `app.stop()`이 남아 있다.

**수정** — 명령 해석과 실행을 분리한다. `serve`가 Runtime과 HTTP 리스너의 수명을 소유한다. 일반 TUI·watch·dashboard는 인증된 서버에 연결하고 필요할 때 기동 락으로 한 번만 시작한다. `status`·`stop`·`shutdown`은 없는 서버를 새로 띄우지 않는다. `watch --json`의 구독 해제와 `/quit`은 클라이언트만 종료한다. `stop`은 감시만, `shutdown`은 장치와 서버까지 종료한다. 알 수 없는 하위 명령을 무조건 REPL로 보내지 않는다.

**통과 조건** — 실제 설치 명령을 서로 다른 프로세스에서 실행한다. TUI에서 시작 → 브라우저가 같은 run_id 확인 → 두 UI 종료 → 별도 status가 같은 실행 확인 → stop 후 미리보기 유지·모델 전송 0회 → shutdown 후 포트와 자식 프로세스 해제 순서로 검증한다.

### F05. 웹 대시보드 빌드와 실제 프록시를 복구하라

**근거** — `backend/src/web.ts:74–87`에서 기존 요청 검증 이후 무조건 501 예외를 던진다. 이후 Radiance 처리 코드가 남아 있다. `npm test`는 pretest의 backend TypeScript 검사에서 TS2339 8건과 TS18048 1건으로 종료 코드 2를 반환했다. 임시 디렉터리에 오류와 함께 생성된 JS를 별도 진단용으로 실행했다. 기존 형식 `POST /api`는 501, `GET /api/status`와 `POST /api/watch/start`는 404였다. 이 진단은 정상 빌드 성공을 의미하지 않는다.

**추가 문제** — `frontend/src/main.tsx:14,90,281–285`는 주소를 빈 문자열로 설정하고 기존 models 요청을 보낸다. `frontend/src/camera.ts:98–103,206–253`에는 getUserMedia, WatchMachine, frame/check/end 호출이 남아 있다. `backend/src/web.ts`의 SSH 모드에서 이전의 고정 목적지 비교도 빠졌다. 501 한 줄만 지우면 폐기할 기존 경로가 다시 실행되므로 그렇게 고치지 않는다.

**수정**

- `backend/src/web.ts`는 정적 파일과 허용된 CLI API 프록시만 제공한다. 기존 모델 URL·키 수신과 원격 요청 분기를 제거한다. Node가 사용할 목적지를 루프백 CLI 서버로 고정한다. Host·Origin·세션 검사를 유지한다. SSE와 MJPEG는 버퍼링 없이 전달하고 탭 종료 시 구독만 해제한다.
- `frontend/src/api.ts`에 상태·제어·재접속을 모은다. `main.tsx`와 `camera.ts`에서 모델 직접 연결, 브라우저 촬영·업로드와 판정을 제거한다. 서버 스냅샷과 스트림으로 미리보기, 감시 제어, 타임라인, 상태 표시를 갱신한다. 연결이 끊기면 마지막 이미지가 실시간 영상으로 보이지 않게 표시한다.
- `package.json`의 web.test.mjs, watch.test.mjs, browser.mjs가 모두 현재 tests에 없다. 실제 검사 파일과 스크립트를 함께 변경한다. `start-ssh.sh`와 README는 노트북에서 CLI·웹을 실행하고 Z840에는 추론 터널만 연결하도록 맞춘다.

**통과 조건** — clean build, 실제 Node 검사, 브라우저 검사 모두 성공한다. 브라우저 카메라 권한을 차단한 상태에서 두 탭이 같은 영상을 받고, 한 탭에서 바꾼 규칙이 TUI와 다른 탭에 1초 내 반영돼야 한다. 모델 키와 셸 요청은 브라우저에 나타나지 않아야 한다.

### F06. 새 설치에서 재현 가능한 의존성과 검사 기반을 만들라

- `packages/vlm-agents-server/pyproject.toml`에는 aiohttp가 추가됐지만 `uv.lock`에 반영되지 않았다. 기존 .venv에는 aiohttp 3.14.5가 있어 차이가 가려졌다. HEAD 임시 복사본에서 `uv lock --check`가 실패했다. `uv sync --all-packages --frozen --offline`은 성공했지만 새 환경의 `import vlm_agents_server`가 ModuleNotFoundError로 실패했다. 로컬 캐시가 없는 환경에서는 offline 설치도 별도 사유로 실패할 수 있다.
- 서버·SDK를 가져오는 CLI의 직접 의존성, workspace sources, Python fallback과 `requirements.txt`를 맞춘 뒤 lock을 재생성한다. 실제 설치형 실행 파일, 저장소 실행기와 모듈 실행이 같은 진입점을 부르게 한다.
- 검수 시점 HEAD와 작업 트리가 다르다. 추적 파일 13개가 미커밋이고 `workspace_tools.py`와 `benchmarks/compare.py`는 미추적이다. `1651676..71de40b` 변경 10개 파일에는 CLI 앱이 포함되지 않는다. 배포 전 대상 파일을 명시적으로 검토하고 새 체크아웃에서 같은 동작을 재검증한다. 보고서의 ‘생성’은 파일 존재와 버전 관리 포함 여부를 구분해 기록한다.
- `tests/test_runtime.py:3–4`의 유일한 테스트는 `self.assertTrue(True)`다. 보고서가 인용한 `/tmp/test_*.py`는 현재 저장소의 재실행 가능한 테스트가 아니다. 실제 사용자 동작을 검사하는 최소 사례를 아래 6장의 파일로 옮긴다. 0건 수집과 placeholder만 통과한 결과는 인수 실패로 처리한다.

## 4. P1 — 통합 중 함께 고칠 문제

### F07. 카메라·전송 세션 누수와 재접속

- `CORE/camera_manager.py:45–99`에서 start는 내부 task의 핸들을 보존하지 않는다. `CORE/runtime.py:16`의 task는 내부 루프를 예약하고 반환하는 함수만 감싼다. 중복 시작 방지, 실제 task 보관, stop에서 취소와 await가 필요하다.
- `CameraManager("test")`에서 RGB 한 장을 읽고 약 450 ms 후 stop했을 때 ProcessLookupError가 발생했다. 합성 소스가 이미 끝난 경우의 경합이다. 종료 코드 확인과 ProcessLookupError 처리를 하고 종료된 프로세스도 wait한다. Runtime의 포괄적 예외 무시는 정리 실패를 가린다. 카메라 종료 전 감시 소비자와 전송 세션을 먼저 정리한다.
- 기존 로컬 `CLI/app.py:377–396` 경로에서 파일 EOF 직후 watcher가 남고 lamp_end는 0회, 명시적 stop 후 1회였다. 전송 세션을 생성한 작업이 finally에서 그 세션만 한 번 정리해야 한다.
- 새 CameraManager는 EOF 후 파일도 반복 실행하고 프로세스 생성 성공 직후 재시도 횟수를 초기화한다. 파일은 정상 EOF와 손상 오류를 구분한다. 실시간 입력만 재연결하고 첫 정상 프레임을 받은 뒤 백오프를 초기화한다. 크기 1 최신 큐는 실시간 입력에 쓰고 파일은 순서를 유지한다.

### F08. 세션 범위, 큐와 사용자 피드백

- `CORE/memory.py:57–87`은 query·search·first_last에 항상 session_id 동등 비교를 사용한다. `--all-sessions`가 None으로 전달돼도 전체 조회가 되지 않는다. 한 건을 넣고 get_timeline에 owner와 None을 전달한 결과가 각각 1건·0건이었다. CLI의 명시적 로컬 권한을 구분해서 저장소까지 전달한다. 일반적인 세션 누락을 전체 허용으로 바꾸지 않는다.
- `CLI/tui_app.py:147–207,247 이후`는 입력 제출과 팔레트 라우팅이 분리돼 있다. 키보드 `/detect`는 기본 Screen에 남았고 `/reasinging`은 의도한 팝업이 열렸다. 직접 입력·팔레트·단축키를 같은 분기로 통합한다.
- 대기열은 owner와 모델을 기록하지만 소비자는 text만 꺼낸다. 대기 중 세션 변경을 차단하거나 제출 시점의 소유권을 끝까지 전달한다. 취소 후 DB는 비어 있었으나 화면에는 취소 안내 두 줄과 `‹ FIRST`가 정상 답변처럼 남았다. 완료·취소·실패를 분리하고 취소 안내는 한 번만 표시한다.

### F09. 문맥 제한과 도구 연결

- `CLI/app.py:286`에서 일반 대화가 여전히 `load`를 쓴다. ‘가’ 256자씩 1만 행과 next 질문을 넣어 provider에서 10,001개 메시지, UTF-8 JSON 7,995,034바이트를 확인했다. `load_limited`의 32행 단독 결과로 적용 완료를 판단할 수 없다. 전송 직전 전체 텍스트 payload에 64 KiB 제한을 적용하고 완결된 최근 턴과 현재 질문을 보존한다. 입력 한 쌍만 남은 경우도 검사한다.
- `CORE/session.py:68,90`에서 문자열의 복원 타입을 보존한다. `CORE/provider.py`의 손상된 SSE를 조용히 건너뛰는 처리도 수정한다. 불완전한 tool call은 조각을 모두 검증하기 전 실행하면 안 된다.
- `CLI/app.py:151–189`는 `/agent --workspace read note.txt`에도 search_events, get_timeline, get_identity_history만 제공했다. 파일 탐색 경로 정책과 결과 크기 상한을 먼저 검증하고 명시적 workspace 턴에서 읽기 도구부터 연결한다. 기본 이벤트 조회 권한은 유지한다.
- `CORE/workspace_tools.py:27–105`는 탐색 후보마다 경로 정책을 재적용하지 않으며 read는 큰 파일에 잘림 표시만 추가하고 페이지 한도와 다음 위치를 보장하지 않는다. `edit/write`는 미리보기·승인·변경 전 상태 확인·배타적 생성이 필요하다. 쓰기·셸을 먼저 노출하지 않는다. PTY 실제 입력과 명령 결과 공유는 별도 인수 항목이다.

## 5. W8 수치 정정

**보고서의 ‘OpenCode paired p95 약 3,150 ms’와 ‘하드웨어·모델 제약으로 25/100/250 ms 미달’ 결론은 보류해야 한다.** 같은 응답 시간을 서로 다른 세 구간의 판정에 사용했다.

| 현재 보고 | 코드가 측정하는 대상 | 수정한 보고 방법 |
|---|---|---|
| session_load 약 68 ms | `benchmarks/compare.py:27–41`이 별도 SQLite 테이블을 만들어 전체 행을 읽고 JSON 변환 | 실제 SessionStore에서 최종 요청 body 준비까지 측정. p95 목표 25 ms |
| ttfb_ms | `bench_radiance`가 stream_chat의 첫 텍스트 조각을 받기까지의 시간 | first_text_ms로 분리. 네트워크 첫 바이트와 UI 표시 시간은 따로 기록 |
| 첫 화면 목표 100 ms | 현재 스크립트에 TUI 계측이 없음 | 첫 델타 수신부터 Textual 화면 반영까지 측정 |
| 취소 목표 250 ms | 현재 스크립트에 취소 입력이 없음 | 취소 입력부터 busy 해제까지 측정 |
| paired 약 3,150 ms | `compare.py:43–67`은 suite와 opencode_model을 JSON에만 기록. 실행기는 Radiance 호출 하나 | 실제 두 실행기의 독립 원자료가 생길 때까지 OpenCode 결과는 미측정 |
| replay | 모델 기본값이 있어 현재는 실서버에 요청함 | 기본 replay는 루프백 스텁 전용. 실제 측정은 명시적 모드에서만 실행 |

검수에서는 `--suite paired --model '' --opencode-model invalid-local-placeholder`로 추론 호출을 생략했다. 결과는 `radiance: null`인데도 `status: measured`였다. 이 검사는 분기와 성공 판정 문제를 드러낸다. 보고서의 원시 측정값 자체를 재측정한 것은 아니다.

수정 후에는 동일한 모델·도구 권한·입력 fixture에서 두 실행기를 AB/BA로 교대한다. C1~C6의 성공과 실패, 요청 수, 실제 결과 및 소요 시간을 실행별로 남긴다. 영상 V1~V3은 별도 표로 관리한다. 클라이언트가 하나라도 실행되지 않으면 paired는 미실행 또는 실패여야 한다. p95는 같은 측정 구간에서만 계산하고 표본 수·실패 수를 병기한다.

## 6. 워커가 실행할 수정 순서와 인수 검사

**작업 지시** — 현재 수정분과 미추적 파일을 보존하고, W0~W8 전체를 처음부터 다시 구현하지 않는다. 아래 순서에서 각 행의 실패 재현을 먼저 추가한다. 수정 후 해당 검사를 실행하고, 마지막에 새 설치 환경에서 결합 검사를 반복한다. 기존의 `CLI_DASHBOARD_IMPLEMENTATION_REPORT.ko.md`는 당시 기록으로 보존한다.

| 순서 | 대상 검사 파일 | 통과 조건 |
|---|---|---|
| 1 | `tests/test_runtime.py`, `tests/test_context_provider.py` | 실제 테스트로 placeholder 교체. 모델 변경 이후 A의 원문 보존. 새 설치에서 server·sdk·cli import 성공 |
| 2 | `tests/test_watch_engine.py` | 실 FFmpeg 합성 영상 → 가짜 모델 → DB·콜백 같은 ID 1건. EOF·연속 stop·동시 시작·버전 교체·복구 검사 |
| 3 | `tests/test_server_api.py` | 두 SDK 간 규칙 반영, stale 409, 권한 분리, 스트림 지속, 미리보기 디코드, SDK 호환 |
| 4 | `tests/test_dashboard_sync.py`, `tests/test_interaction.py` | 실제 하위 명령과 TUI에서 같은 실행 제어. 종료 후 감시 유지, 취소·세션·MCP 검사 |
| 5 | `tests/dashboard.test.mjs`, `tests/browser-watch.mjs` | 정상 빌드, 허용 프록시·인증·두 탭 동기화·카메라 권한 없이 표시·연결 복구 |
| 6 | `tests/test_agent_workspace.py`, `tests/test_shell_lifecycle.py` | 실제 요청 예산, 읽기 결과 왕복, 허가 전 변경 0건, 셸 종료 및 PTY 복원 |
| 7 | `benchmarks/compare.py` 및 배포 설명서 | 오프라인 replay, watch, 실제 paired 구분. 미측정 항목을 성공으로 내보내지 않음 |

첫 번째 통합 시연은 **실제 사용자 장비 없이도** 가능하다. 임시 루프백 서버, 합성 영상, 모델 스텁, 두 SDK와 웹 클라이언트를 사용한다. 모델 응답 하나를 보류하고 웹에서 규칙을 바꾼 뒤 옛 응답을 풀어 기록 0건을 확인한다. 새 응답은 웹과 TUI에서 같은 ID로 보이고 브라우저 두 탭과 TUI를 종료해도 서버가 유지돼야 한다. 이 흐름이 통과하기 전에는 실제 장비나 모델 성능을 통합 실패 원인으로 확정하지 않는다.

## 7. 재현 명령과 확인 범위

### A. 현재 서버의 상태 연속성 확인

저장소 루트에서 aiohttp가 설치된 검수 환경으로 실행한다. 아래 코드는 검수 버전의 API용이다. 임시 루프백 포트에서 제품 서버를 직접 생성하고 실제 장치나 운영 서버를 사용하지 않는다. 인증을 추가한 뒤에는 테스트 전용 자격증명과 스텁 Runtime을 주입하는 방식으로 검사에 옮긴다.

```bash
.venv/bin/python - <<'PY'
import asyncio
from vlm_agents_server.http_server import HttpServer
from vlm_agents_sdk import MuseClient

async def check():
    server = HttpServer(port=0)
    await server.start()
    url = f"http://127.0.0.1:{server.runner.addresses[0][1]}"
    a, b = MuseClient(url), MuseClient(url)
    try:
        rule = dict(prompt="door", interval_sec=5, confirm=2,
                    cooldown_sec=60, severity="info")
        saved = await a.put_rule(rule, 0)
        fetched = await b.get_rule()
        print("PUT", saved, "GET", fetched)
        print("start", await a.start_watch(), "status", await b.status())
        print("stop", await b.stop_watch(), "restart", await a.start_watch())
        for path in ("/health", "/api/stream", "/api/camera/preview"):
            async with a.http.stream("GET", url + path) as r:
                chunk = await asyncio.wait_for(anext(r.aiter_bytes(), b""), 2)
                print(path, r.status_code, len(chunk))
        if fetched.get("rule") != rule or fetched.get("revision") != saved["revision"]:
            raise AssertionError("두 클라이언트의 규칙이 일치하지 않습니다")
    finally:
        await a.http.aclose()
        await b.http.aclose()
        await server.stop()

asyncio.run(check())
PY
```

검수본에서 위 검사는 마지막 AssertionError로 실패해야 한다. 고정 문자열을 변경해 맞추지 말고 서로 다른 규칙을 번갈아 저장하고 연결을 다시 열어도 상태가 유지되는지 확인한다.

### B. 설치·빌드·테스트 검사

다음은 각각의 실패를 독립적으로 확인하는 명령이다. 설치와 빌드는 폐기 가능한 작업 사본에서 실행한다. 검수에서는 HEAD를 임시 폴더에 풀고 웹 의존성은 기존 node_modules를 사용했다. 제품 소스에서 직접 실행한 CLI 검사는 미커밋 변경까지 포함한다.

```bash
git status --short
git diff --stat 1651676..71de40b
git ls-files tests benchmarks
uv lock --check
uv sync --all-packages --frozen
.venv/bin/python -c 'import vlm_agents_server, vlm_agents_sdk, vlm_agents_cli'
.venv/bin/python -m unittest discover -s tests -v
npm test
npm run test:browser
```

### C. 검증 결과를 기록할 때

- 검수 환경은 기존 Python 3.11.16, aiohttp 3.14.5, Node 24.24.0이다. 임시 clean sync는 Python 3.13.18을 사용했다. 새 설치에서의 누락은 `uv lock --check`의 aiohttp 차이로도 확인했다.
- 직접 확인한 항목은 합성 영상과 모델 스텁을 통한 기존 CLI 감시, 새 CameraManager 프레임과 종료, Runtime 상태, 두 SDK의 aiohttp 요청, Node 응답, TypeScript 빌드, Textual 입력, 메모리 DB, 벤치마크 분기, 임시 설치다.
- 실제 USB·RTSP 장치, Z840 실모델, 30분 연속 운용, 실제 OpenCode 비교는 미실행이다. 웹 브라우저 자동화는 진입 파일이 없어 시작하지 못했다. 기존 보고서가 언급한 임시 스크립트는 이번 검수의 증거로 사용하지 않았다.
- 후속 보고서는 대상 커밋과 포함한 미커밋 변경, 테스트 명령, 종료 코드, 통과/실패/미실행 수, 실제 기대값과 관측값을 적는다. 테스트가 색인한 함수 이름이나 HTTP 200만으로 기능을 완료 처리하지 않는다.
