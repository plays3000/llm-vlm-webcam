# OpenCode 방식의 단일 서버 전환 설계

검토 기준은 이 저장소의 `d15145e`에서 `59d5fa7`까지의 변경과 검토 시점 작업 트리, 로컬에서 확인한 OpenCode v2.7.0이다. 아래 명령과 신규 API는 구현 목표다. 실제로 검증한 항목은 2절에 구분했다.

**권장 결정** — 노트북에서는 `vlm-agents serve`가 띄우는 Python aiohttp 서버 하나가 감시와 대시보드 배포를 모두 맡는다. TUI와 React는 같은 서버의 클라이언트다. Z840은 추론만 수행한다. 운영 시 Node 웹 서버를 시작하지 않는다. 기존 [클린 코드 작업 지시](./CLEAN_CODE_REFACTOR_PROMPT_2026-12-31.ko.md)의 E·F에서 Node 프록시를 유지하던 부분은 이 설계를 채택할 경우 아래 3~6절로 대체한다. Node에 맡겼던 인증과 입력 검증은 Python으로 이전한다.

## 1. OpenCode에서 실제로 확인한 구조

| 질문 | v2.7.0에서 확인한 동작 | 적용할 판단 |
|---|---|---|
| 일반 실행 때 서버는 누가 찾는가? | [기본 명령](https://github.com/anomalyco/opencode/blob/v2.7.0/packages/cli/src/commands/handlers/default.ts)은 ServerConnection.resolve를 호출한다. [클라이언트 서비스](https://github.com/anomalyco/opencode/blob/v2.7.0/packages/client/src/effect/service.ts)는 기동 없는 discover와 실행을 보장하는 ensure를 분리한다. | 상태 조회 때문에 카메라가 켜지지 않게 한다. 감시 중 버전이 다르면 무통보 재시작하지 않는다. |
| 사용자가 서버를 직접 관리하려면? | [serve 명령](https://github.com/anomalyco/opencode/blob/v2.7.0/packages/cli/src/commands/handlers/serve.ts)과 [서버 실행부](https://github.com/anomalyco/opencode/blob/v2.7.0/packages/cli/src/server-process.ts)를 보면 서비스 모드와 전경 실행이 공통 실행부를 쓴다. [공식 문서](https://opencode.ai/docs/cli/web/)도 공유 서비스와 전경 서버, `--server` 접속을 구분한다. | 기동 방법은 달라도 서버 생성 함수는 하나만 둔다. 외부 감독자가 있으면 전경 serve를 쓴다. |
| 웹을 위해 별도 서버가 필요한가? | [웹 UI 처리 코드](https://github.com/anomalyco/opencode/blob/v2.7.0/packages/cli/src/services/web-ui.ts)가 API·인증 경로와 웹 파일 요청을 구분한다. 빌드 자산과 API가 같은 HTTP 서버에서 나온다. | Vite는 개발·빌드 시에 쓴다. 제품 실행 시 aiohttp가 index.html과 정적 자산을 직접 반환한다. |
| 웹은 어떻게 로그인하는가? | [pair 명령](https://github.com/anomalyco/opencode/blob/v2.7.0/packages/cli/src/commands/handlers/pair.ts)은 서비스를 확보한 뒤 클라이언트로 일회용 코드를 발급받는다. [API 문서](https://opencode.ai/docs/build/api)에는 코드 교환과 브라우저 세션이 정의돼 있다. | dashboard는 접속 링크만 만든다. 이 프로젝트에서는 감시 제어 권한으로 제한하고 셸과 파일 도구는 터미널에 둔다. |

OpenCode의 내부 프레임워크나 서비스 교체 절차 전부를 이식할 필요는 없다. 이 프로젝트는 진행 중인 촬영·감시가 끊기지 않는 것이 우선이다.

## 2. 현재 요청이 갈라지는 지점

`npm start`의 Express는 이미 `frontend/dist`를 제공한다. `npm run dev`는 5174에서 개발용 Vite를 추가로 띄운다. 운영에 프론트엔드 서버가 반드시 별도로 필요한 구조는 아니다. 실제 문제는 다음과 같다.

| 현재 코드 | 확인한 현상 |
|---|---|
| `frontend/src/camera.ts:31,98,103`와 `main.tsx:90,197` | 브라우저가 `POST /api`, getUserMedia, WatchMachine을 사용한다. 브라우저가 닫히면 이 감시도 끝난다. |
| `backend/src/web.ts:35,62–109` | Express가 8765에서 파일을 제공하고 `/api/`로 시작하는 허용 경로를 8767로 전달한다. `/api`는 앞 조건에서 빠져 안쪽의 `/api` 검사에 도달하지 않는다. |
| `packages/vlm-agents-cli/src/vlm_agents_cli/tui.py:27,98,174,245` | 기본 TUI와 watch는 provider·App을 직접 만든다. serve는 별도 AgentRuntime을 만든다. dashboard는 status를 호출한다. |
| `packages/vlm-agents-cli/src/vlm_agents_cli/app.py:311–459` | 실제 FFmpeg 실행과 LAMP·chat 폴백 판정이 터미널 쪽에 남아 있다. |
| `packages/vlm-agents-core/src/vlm_agents_core/runtime.py:34–66,93` | 서버의 모델 연결은 성공을 고정 반환한다. 감시 루프는 프레임을 읽고 대기한다. 이벤트 목록에는 실행 상태가 들어간다. |
| `packages/vlm-agents-server/src/vlm_agents_server/http_server.py:104–208` | HTTP 계층이 규칙을 직접 바꾸고 별도 이력을 보관한다. SSE는 마지막 항목을 반복한다. 미리보기와 감시가 같은 큐에서 프레임을 제거한다. |

**로컬 재현** — 현재 소스를 임시 폴더에서 다시 빌드했다. 임시 포트의 Express와 aiohttp에 실제 요청을 보냈다. 카메라와 모델을 시작하지 않고 Runtime의 초기 상태로 라우팅만 확인했다.

| 요청 | 현재 Express | 현재 Python | 임시 Python + 정적 경로 2개 |
|---|---|---|---|
| `GET /` | 200 | 404 | 200 HTML |
| `POST /api`, models 요청 | 404 | 404 | 변경 대상에서 제외 |
| `GET /api/status` | 200 | 200 | 200 JSON |
| `GET /assets/<빌드된 JS>` | 미측정 | 미측정 | 200 JavaScript |
| `GET /api/missing` | 미측정 | 미측정 | 404 |

이 결과로 정적 파일 배포를 통합할 수 있음을 확인했다. 실제 브라우저 조작 및 감지 성공은 별도 통합 검사가 필요하다. 프록시 조건만 고쳐도 8767의 aiohttp에는 범용 `POST /api`가 없다. 모델·프레임 요청 자체를 대시보드에서 제거해야 한다.

## 3. 목표 구조와 실행 경험

```text
노트북
  vlm-agents (TUI) ── MuseClient ─┐
  vlm-agents watch/status/stop ───┼─→ 127.0.0.1:8767  Python aiohttp
  브라우저 React ─ HTTP/SSE/MJPEG ─┘      ├─ /, /assets/  빌드된 대시보드
                                         ├─ /auth/       브라우저 세션
                                         ├─ /api/        역할별 명령·조회
                                         └─ AgentRuntime 1개
                                             ├─ CameraManager → FFmpeg 1개
                                             ├─ WatchEngine → RadianceProvider → Z840
                                             └─ EventLedger → SQLite + Bus
```

서버 하나는 감시를 소유하는 서버 인스턴스가 하나라는 뜻이다. FFmpeg 자식 프로세스와 TUI, 브라우저는 별도로 실행될 수 있다. 같은 노트북에서 다른 디렉터리로 이동해도 같은 카메라를 두 번 열지 않는다. 새 작업 폴더에서 찾은 TOML이 현재 감시 설정을 조용히 덮어쓰지 않게 한다.

| 구현 후 명령 | 동작 |
|---|---|
| `./vlm-agents` | 기존 서버를 찾아 붙는다. 없으면 백그라운드 서버 하나를 띄우고 TUI를 연다. 단순 접속은 모델 영상 전송을 시작하지 않는다. |
| `./vlm-agents serve` | 동일 서버를 전경에서 운영한다. 이미 실행 중이면 주소와 접속 방법을 안내한다. |
| `./vlm-agents dashboard` | 서버를 확보하고 제한 권한 일회용 링크를 출력한다. 실행 중인 감시를 바꾸지 않는다. |
| `./vlm-agents watch … --json` | 기존 인자를 파싱하고 규칙을 검증해 서버에 전달한다. 서버가 부여한 run_id와 이벤트 ID로 JSONL을 출력한다. |
| `./vlm-agents status` | 서버를 띄우지 않고 상태만 확인한다. |
| `./vlm-agents stop` | 감시와 모델 전송만 중지한다. 로컬 미리보기는 유지한다. |
| `./vlm-agents shutdown` | CLI 제어 권한으로 서버와 카메라까지 종료한다. |

일반 사용자는 원하는 화면의 명령 하나만 실행한다. 터미널 종료, 웹 탭 종료, 이벤트 구독 취소는 서버의 감시 중지와 분리한다. `watch --json`의 Ctrl+C 동작은 구독 종료로 문서화하고 명시적 stop 방법을 안내한다. 기존 자동화가 종료 시 감시 중지에 의존하는지 전환 전에 확인한다.

## 4. 구현 순서와 파일별 책임

```text
packages/
├── vlm-agents-core/src/vlm_agents_core/
│   ├── camera.py            이미 이동됨. 기존 소스 분류와 FFmpeg 인자 재사용
│   ├── camera_manager.py    카메라 1개, 최신 JPEG와 순번 통지
│   ├── runtime.py           카메라·연결·감시 수명, 스냅샷과 명령
│   ├── watch_engine.py      실행 ID·규칙 버전·검사 주기·중지
│   └── lamp_watch.py, watch.py, memory.py, bus.py   기존 판정과 원장·통지 재사용
├── vlm-agents-server/src/vlm_agents_server/
│   ├── http_server.py       aiohttp 조립과 기존 REST 경로
│   ├── auth.py              신규. 제어 토큰과 대시보드 세션·역할 검사
│   ├── dashboard.py         신규. 정적 파일 등록
│   └── web_dist/            배포 빌드 시 생성. wheel에 포함
├── vlm-agents-sdk/src/vlm_agents_sdk/
│   └── __init__.py          MuseClient의 요청, 구독, 종료
└── vlm-agents-cli/src/vlm_agents_cli/
    ├── service.py           신규. discover, ensure, 전경 serve
    ├── tui.py               하위 명령과 접속 정책
    └── app.py               대화·로컬 도구, 감시는 SDK 위임
frontend/
├── src/api.ts               신규. 상대 URL 요청과 구독
├── src/main.tsx             서버 상태와 초안 표시
├── src/watch.ts             화면 타입과 입력 검증
└── vite.config.ts           개발 시에만 8767로 프록시
```

### ① 서버에서 실제 감지가 되도록 먼저 옮긴다

- `App._watch_ffmpeg`의 FFmpeg 생성 코드를 새로 옮기지 않는다. 이미 있는 CameraManager를 사용한다. `App.run_watch`와 `_watch_chat_fallback`의 프레임 처리와 판정 로직만 WatchEngine으로 옮긴다. `AgentRuntime`에 설정에서 구성한 provider와 EventLedger를 주입한다. 연결 성공을 고정 반환하는 코드를 없앤다.
- 실시간 입력은 완전한 프레임마다 JPEG를 한 번 만든다. 최신 `(seq, jpeg)`를 교체하고 조건 변수로 대기자를 깨운다. 미리보기는 각 탭의 마지막 seq 이후 값만 읽는다. 감시 전용 큐는 분석 작업만 소비한다. 파일 입력의 순차 처리와 EOF는 별도 보존한다.
- 감시 규칙은 엔진 한 곳에서 검증·갱신한다. `PUT /api/watch/rule`에는 `rule`과 `expected_revision`을 받는다. 동시에 같은 버전을 저장하면 한 요청만 성공하고 다른 하나에는 최신 버전과 409를 준다. `POST /api/watch/start`에도 버전을 전달해 저장과 시작 사이의 변경을 검출한다. 다른 실행의 규칙을 조용히 교체하지 않는다.
- `LampWatcher.check`의 모델 응답과 DB 기록을 분리한다. 실행 ID·규칙 버전·소유 세션을 응답 직후 재확인한 뒤 `process_verdict`로 한 번 기록한다. 저장된 ID를 Bus로 전파한다. `GET /api/events?after_id=N`은 같은 owner의 ID가 N보다 큰 감지 기록만 반환한다. 실행 상태 알림은 기록 목록에서 분리한다.

### ② 클라이언트가 같은 서버를 찾게 한다

- `service.py`의 `discover()`는 사용자 전용 런타임 디렉터리의 서버 등록 정보와 인증된 상태 응답으로 제품·인스턴스·API 버전을 확인한다. 기동하지 않는다. 포트에 응답이 있다는 이유만으로 제어 토큰을 보내지 않는다. 등록 파일·소켓의 소유권을 검증하고 다른 서비스가 점유한 포트에서는 실패한다.
- `ensure()`는 발견한 서버를 재사용한다. 없을 때만 사용자별 기동 잠금을 잡고 재확인한 뒤 동일 실행 환경으로 백그라운드 serve를 기동한다. 제한 시간 내 준비 신호를 기다린다. 기동 잠금과 실제 서버의 수명 잠금을 분리해 부모와 자식 간 교착을 막는다. 전경 serve도 카메라를 열기 전에 중복 기동을 차단한다.
- `MuseClient`의 status·get_rule·put_rule·start_watch·stop_watch를 재사용한다. SSE 구독, 이벤트 조회, dashboard 링크 발급, shutdown과 `aclose`를 추가한다. 기존 `events`·`watch`의 범용 `POST /api` 호출은 실제 경로로 옮기면서 세션·필터 호환을 확인한다. 원격 추론 주소 `RADIANCE_URL`과 로컬 제어 주소 `VLM_AGENTS_SERVER_URL`을 혼용하지 않는다.
- `tui.py`의 `_run_watch_cli`와 `app.py`의 감시 명령은 같은 SDK를 사용한다. TUI 종료 경로의 `app.stop()`이 원격 감시까지 중지하지 않도록 로컬 구독 종료와 분리한다. `_run_stop_cli`의 json import 오류를 수정한다. `_run_shutdown_cli`는 stop 호출을 제거하고 실제 서버 종료를 요청한다. SIGTERM과 같은 정리 경로를 쓴다.

### ③ 기존 aiohttp 앱에 정적 파일과 웹 인증을 추가한다

다음은 `dashboard.py`의 정적 파일 등록 예시다. `HttpServer._create_app()`에서 기존 앱에 한 번 호출한다. 인증·Host 검증은 앱 미들웨어에 별도로 적용한다. 루트 전체를 정적으로 노출하거나 알 수 없는 API에 HTML을 보내지 않는다.

```python
from pathlib import Path
from aiohttp import web


def mount_dashboard(app: web.Application, dist: Path) -> bool:
    index = dist / "index.html"
    assets = dist / "assets"
    if not index.is_file() or not assets.is_dir():
        return False

    async def home(request: web.Request) -> web.FileResponse:
        return web.FileResponse(index, headers={"Cache-Control": "no-cache"})

    app.router.add_get("/", home)
    app.router.add_static("/assets/", assets, show_index=False, follow_symlinks=False)
    return True
```

- 출시 빌드에서는 `vite build frontend` 결과를 SERVER의 `web_dist`에 복사하고 `packages/vlm-agents-server/pyproject.toml`의 setuptools package-data에 `web_dist/index.html`과 `web_dist/assets/*`를 포함한다. 생성물은 Git에서 제외한다. 설치된 서버는 `Path(__file__).with_name("web_dist")`를 사용한다. 저장소 실행 시에만 실제 프로젝트의 `frontend/dist`를 선택할 수 있게 한다. 작업 디렉터리에서 임의 HTML을 찾지 않는다.
- UI가 빠지면 `dashboard_available=false`를 알리고 CLI 감시는 계속 작동시킨다. `dashboard`는 빌드 안내와 실패 코드를 반환한다. 운영 중 npm 설치나 빌드를 자동으로 시작하지 않는다.
- 제안하는 신규 `POST /api/dashboard/pair`는 CLI 전용이다. CLI는 서버에서 발급한 짧은 유효기간의 단일 사용 코드를 `/#pair=...` 링크로 출력한다. React는 fragment를 즉시 지우고 `POST /auth/exchange` 본문으로 한 번 교환한 후 HttpOnly·SameSite=Strict 세션 쿠키로 요청한다. 코드, 모델 키, 제어 토큰은 브라우저 저장소·서버 로그에 남기지 않는다.
- Python에서 Host를 검증하고 쿠키 기반 변경 요청의 Origin과 JSON 타입을 검사한다. 정적 파일에는 기존 CSP 등 필요한 응답 헤더를 유지한다. 웹은 상태·이벤트·미리보기·SSE 읽기, 규칙 조회와 갱신, 감시 시작·중지만 허용한다. CLI 종료 명령·기기 제어·모델 키 변경·파일·셸·링크 재발급은 차단한다. 인증 없는 로컬 요청도 제어 권한을 갖지 않는다.

### ④ React를 전환한 다음 Express 의존을 해제한다

`frontend/src/api.ts`는 상대 URL만 사용한다. 현재 React의 intervalSec·cooldownSec과 Python의 interval_sec·cooldown_sec은 이름이 다르다. 아래처럼 API 경계 한 곳에서 변환하고 조회 시에도 역변환한다. 호출자는 409에서 미저장 초안을 보존하고 새 서버 값과 함께 보여 준다.

```ts
import type { WatchRule } from "./watch";

export async function saveRule(rule: WatchRule, revision: number) {
  const response = await fetch("/api/watch/rule", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      rule: {
        prompt: rule.prompt,
        interval_sec: rule.intervalSec,
        confirm: rule.confirm,
        cooldown_sec: rule.cooldownSec,
        severity: rule.severity,
      },
      expected_revision: revision,
    }),
  });
  if (response.status === 409) {
    return { conflict: true, current: await response.json() } as const;
  }
  if (!response.ok) throw new Error("감시 규칙 저장 실패 (" + response.status + ")");
  return { conflict: false, current: await response.json() } as const;
}
```

- `main.tsx`에서 카메라 선택·모델 키 입력·직접 전송을 제거한다. `<img src="/api/camera/preview" alt="실시간 카메라 미리보기" />`와 `new EventSource("/api/stream")`를 쓴다. 인증 완료 후 구독하고 unmount에서는 해당 구독만 닫는다. 상태·규칙·저장 이벤트를 구분하고 재접속 시 마지막 DB ID 이후를 보충한다. 새 탭은 감시를 자동으로 시작하지 않는다.
- `frontend/src/camera.ts`와 `watch.ts`의 감시 상태 기계는 호출자가 모두 전환된 후 제거한다. `frontend/vite.config.ts`의 개발용 프록시를 `/api`와 `/auth` 모두 8767로 바꾸고 개발 Origin 5174 허용은 개발 모드에만 적용한다.
- `package.json`의 기존 `npm start`와 `start-ssh.sh`는 같은 Python 서비스로 접속하게 하거나 변경된 사용법을 명시한다. `backend/src/web.ts`는 호환 전환과 테스트가 끝나면 기본 실행 경로에서 뺀다. `backend/src/lamp.ts`의 `npm run api`는 18765에서 별도로 동작하는 추론 어댑터다. Z840 구성이 이 경로를 사용하는지 확인하기 전 삭제하지 않는다.

## 5. 적용 완료를 판정하는 검사

1. `tests/test_service.py` — TUI와 dashboard가 동시에 실행되어도 감시 서버·FFmpeg가 각각 하나 이하인지 검사한다. 서버가 없는 상태에서 status·stop·shutdown은 새 프로세스를 만들지 않는다.
2. `tests/test_runtime.py` — 모의 모델로 실제 감지 한 건을 만들고 두 SDK와 웹에서 같은 run_id·revision·이벤트 ID를 확인한다. 미리보기 탭 0개와 2개에서 일정한 입력에 대한 분석 수가 같다.
3. `tests/test_dashboard_http.py` — 저장소 밖에서 설치한 wheel로 Node 없이 HTML·JS·CSS·API를 확인한다. 없는 API는 404, 만료·재사용 코드는 거부, 웹 세션의 종료 요청은 403이다.
4. `tests/browser.mjs` — 카메라 권한이 차단된 브라우저 두 탭과 TUI를 연결한다. 웹에서 규칙을 바꾸고 TUI에서 같은 버전을 확인한다. 모든 화면을 닫은 뒤 모의 이벤트를 발생시키고 다시 연결해 정확히 한 건을 확인한다.
5. `tests/test_cli_commands.py` — stop 후 서버와 미리보기는 살아 있고 모델 요청은 멈춰야 한다. shutdown 후 프로세스와 카메라가 회수돼야 한다. Node와 Vite가 실행되지 않는 환경에서 반복한다.

**전환 조건** — 실제 감지와 기존 데이터 호환이 먼저 통과해야 한다. 이후 클라이언트를 전환하고 마지막에 Express 프록시를 기본 배포에서 제거한다. 실장비 승인 검사는 노트북 카메라 한 대와 Z840 하나로 수행하고 연결 단절과 복구도 확인한다.
