# CLI 영상 감시 프로젝트 클린 코드 리팩터링 프롬프트

2026-12-31 · `cli-dashboard-2026-12-31` · `09dad41` 및 검토 시점 작업 트리

**워커 사용법** — 이 문서의 1장과 진행할 단계, 6장 검사를 함께 읽는다. 2장은 실제 파일을 찾기 위한 지도이고 3장은 작업 후 유지할 책임의 경계다. 이전 [서버 설계](./CLI_SERVER_DASHBOARD_PLAN.ko.md)와 [구현 지시서](./PROJECT_REFACTOR_PROMPT_2026-12-31.ko.md)는 제품 동작을 확인할 때만 해당 절을 참조한다. 과거 [검수 문서](./CLI_DASHBOARD_REVIEW_2026-12-31.ko.md)의 행 번호와 실패 결과는 현재 코드에서 다시 확인한다.

## 1. 그대로 전달할 작업 지시

> 너는 이 저장소의 유지보수를 맡은 구현 워커다. 노트북의 CLI 서버 한 개가 카메라·감시·모델 연결·이벤트 기록을 소유하고, 터미널과 웹이 동일한 실행을 제어하도록 중복된 경로를 통합하라. 인증을 거쳐 Z840으로 모델 추론 요청을 전송한다. 파일 작업과 셸 승인은 요청한 터미널에 남긴다.
>
> 기존 동작을 확인하는 테스트를 먼저 만들고, 구현을 한 군데로 옮긴 뒤 모든 호출자를 전환하고 중복 코드를 없앤다. 파일 이동만 하는 변경과 사용자에게 보이는 동작 수정은 분리한다. 각 단계에서 변경 전후 실행 결과와 남은 위험을 기록한다. 같은 책임에 대해 기존 함수·표준 라이브러리·설치된 패키지 순으로 검토한다. 이미 새로 구현된 부분은 검증 후 재사용한다.
>
> 사용자 변경이 있는 작업 트리다. 시작 시 git 상태, 실제 import와 호출부, 테스트, config, 진입점, 공개 심벌를 확인한다. 사용자 파일이나 DB·로그·문서·인증 자료를 정리 대상으로 간주하지 않는다. 운영 프로세스 재시작, 원격 전송, reset/clean, 임의 커밋과 push를 하지 않는다. 가짜 모델·임시 DB·합성 영상·임시 작업 폴더에서 검증한다.
>
> 현재 목표는 실행 경로 단일화, 중복과 불필요한 상태 제거, 예외·취소·자원 회수의 명확화, 재현 가능한 테스트다. 클린 코드 작업과 무관한 새 모델·새 도구·자동 승인·여러 카메라·데이터베이스 교체·대규모 UI 재디자인은 범위에서 제외한다. 계획 전체를 다시 쓰는 데 그치지 말고 지정된 변경과 검사를 완료하라.

### 변경 범위와 순서

- **먼저 검토할 변경** — A의 빌드 사본·패키징 문제를 확인하고 B~D의 회귀 검사를 작성한다. 즉시 재현되는 stop 출력 오류는 E에서 별도 작은 변경으로 먼저 고쳐도 된다.
- **기존 동작을 유지하는 정리** — 카메라 인자 생성, 명령 해석, 출력 변환, 자원 해제의 중복부터 없앤다. 이름만 바꾸는 일괄 리네이밍은 제외한다.
- **이전 설계에서 넘어온 기능 보완** — 실제 감시 루프 연결, 서버 종료, 자동 기동, 대시보드 접속·제어 등은 별도의 동작 변경으로 표시한다. 해당 단계가 미완료인 동안 기존 동작 경로를 삭제하지 않는다. 새 경로로 전환한 후 두 경로를 동시에 실행하지 않는다.

### 먼저 고정할 불변 조건

1. 카메라 한 대, FFmpeg 프로세스 하나, 동시에 활성인 감시 실행 하나다. 미리보기 탭 수가 모델에 전달되는 프레임을 바꾸지 않는다.
2. UI 종료는 구독 해제, `/cancel`은 현재 대화, `stop`은 감시, `shutdown`은 서버 종료다. 감시 중지 후 로컬 미리보기는 유지하고 모델 전송은 끊는다.
3. 판정 한 건을 DB에 한 번 저장한다. 저장된 이벤트의 ID·소유 세션·UTC 시각을 CLI JSONL, 웹, SDK가 공유한다. 이전 실행·규칙의 지연 결과는 저장하지 않는다.
4. 같은 모델을 다시 고르면 세션을 유지한다. 다른 모델 선택은 새 세션을 열고 원본을 보존한다. 대기열을 거쳐도 입력 당시 소유 세션이 바뀌지 않는다.
5. 사용자 직접 입력과 모델이 제안한 파일·셸 작업의 권한 경계를 유지한다. 웹에는 모델 키·전체 RTSP URL·셸·파일 쓰기·서버 종료를 노출하지 않는다. 영상 원본과 프레임은 메모리에서만 다룬다.
6. 설치 명령, 기존 import 경로, `/reasoning`·`/reasinging`·`/thinking`, 도움말, F2/F3, 기존 SQLite 데이터, MCP의 세션 범위와 `watch --json` 형식은 회귀 검사에 포함한다.

## 2. 실제 파일 트리와 진단

분석 대상은 실제 작업 폴더의 추적·미추적 소스다. 아래에서 루트 Markdown, docs, 도구 작업 기록, 캐시, build, dist, 빈 폴더는 생략했다. `third_party`의 라이선스와 이식 기록은 보존한다.

```text
llm-vlm-webcam/
├── backend/
│   ├── src/
│   │   ├── http.ts
│   │   ├── lamp.ts
│   │   ├── watch.ts
│   │   └── web.ts
│   └── tsconfig.json
├── benchmarks/
│   └── compare.py
├── bin/
│   └── vlm-agents
├── frontend/
│   ├── src/
│   │   ├── camera.ts
│   │   ├── main.tsx
│   │   ├── style.css
│   │   └── watch.ts
│   ├── index.html
│   ├── tsconfig.json
│   └── vite.config.ts
├── packages/
│   ├── vlm-agents-cli/
│   │   ├── src/vlm_agents_cli/
│   │   │   ├── dialogs/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── help_dialog.py
│   │   │   │   ├── mcp_dialog.py
│   │   │   │   ├── model_dialog.py
│   │   │   │   ├── reasoning_dialog.py
│   │   │   │   ├── session_dialog.py
│   │   │   │   ├── shell_permission_dialog.py
│   │   │   │   └── watch_dialog.py
│   │   │   ├── widgets/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── chat_view.py
│   │   │   │   ├── composer.py
│   │   │   │   ├── event_panel.py
│   │   │   │   ├── session_panel.py
│   │   │   │   ├── status_bar.py
│   │   │   │   ├── terminal_panel.py
│   │   │   │   └── watch_panel.py
│   │   │   ├── __init__.py
│   │   │   ├── app.py
│   │   │   ├── camera.py
│   │   │   ├── command_palette.py
│   │   │   ├── commands.py
│   │   │   ├── state.py
│   │   │   ├── theme.tcss
│   │   │   ├── tui.py
│   │   │   └── tui_app.py
│   │   └── pyproject.toml
│   ├── vlm-agents-core/
│   │   ├── src/vlm_agents_core/
│   │   │   ├── __init__.py
│   │   │   ├── bus.py
│   │   │   ├── camera_manager.py
│   │   │   ├── config.py
│   │   │   ├── event_tools.py
│   │   │   ├── lamp_watch.py
│   │   │   ├── mcp.py
│   │   │   ├── memory.py
│   │   │   ├── permission.py
│   │   │   ├── plugin.py
│   │   │   ├── provider.py
│   │   │   ├── runtime.py
│   │   │   ├── session.py
│   │   │   ├── shell.py
│   │   │   ├── shell_tools.py
│   │   │   ├── skill.py
│   │   │   ├── snapshot.py
│   │   │   ├── terminal_pty.py
│   │   │   ├── tool.py
│   │   │   ├── watch.py
│   │   │   ├── watch_engine.py
│   │   │   └── workspace_tools.py
│   │   └── pyproject.toml
│   ├── vlm-agents-plugin/
│   │   ├── src/vlm_agents_plugin/
│   │   │   └── __init__.py
│   │   └── pyproject.toml
│   ├── vlm-agents-protocol/
│   │   ├── src/vlm_agents_protocol/
│   │   │   └── __init__.py
│   │   └── pyproject.toml
│   ├── vlm-agents-schema/
│   │   ├── src/vlm_agents_schema/
│   │   │   └── __init__.py
│   │   └── pyproject.toml
│   ├── vlm-agents-sdk/
│   │   ├── src/vlm_agents_sdk/
│   │   │   └── __init__.py
│   │   └── pyproject.toml
│   └── vlm-agents-server/
│       ├── src/vlm_agents_server/
│       │   ├── __init__.py
│       │   ├── handlers.py
│       │   ├── http_server.py
│       │   └── snapshots.py
│       └── pyproject.toml
├── tests/
│   └── test_runtime.py
├── third_party/opencode/
│   ├── LICENSE
│   └── PORTING.md
├── .gitignore
├── package-lock.json
├── package.json
├── pyproject.toml
├── requirements.txt
├── start-ssh.sh
├── uv.lock
├── vlm-agents
├── vlm-agents.toml
└── vlm_agents.py
```

### 변경 우선순위를 정한 근거

| 현재 위치 | 관찰 | 변경 효과 |
|---|---|---|
| `packages/*/src` | 7개 패키지, Python 54개 파일, 4,441행. CLI 24개, Core 22개, Server 4개, 나머지 4개 | 패키지명과 의존 방향을 유지하고 중복 구현부터 정리한다. |
| `packages/vlm-agents-cli/build/lib` | Git 추적 파일 25개 중 src와 동일 16개, 내용 차이 9개 | 생성물과 편집 원본을 혼동하는 문제를 제거한다. |
| `app.py` 459행, `App.command` 185행 | 명령 분기, 모델 호출, 셸 실행, 캡처, 판정, 출력까지 한 객체가 맡음 | CLI에는 입력 의도와 대화·터미널 작업만 남긴다. |
| `tui_app.py` 400행 | 키보드·팔레트 경로와 기존 재귀 실행, 신규 FIFO가 공존 | 제출과 취소, 화면 갱신을 각각 한 번만 수행한다. |
| `tui.py` 347행 | 실행기·REPL·감시·서버 기동·SDK 수명·JSON 변환이 혼재 | 동일한 SDK 생성·오류·종료 처리를 재사용한다. |
| `runtime.py`, `watch_engine.py`, `camera_manager.py` | 실제 CLI 감시와 별개의 서버 감시가 존재하고 새 루프는 프레임을 읽은 뒤 10ms 대기 | 검증된 기존 판정기를 서버 경로로 이전한다. |
| `http_server.py` 221행 | 두 서버 방식, optional runtime, 가짜 응답, 상태와 이벤트 복사본, 스트림 처리 혼재 | aiohttp 하나와 Runtime 한 인스턴스만 사용한다. |
| `frontend/src/main.tsx` 494행, `camera.ts` 255행 | 브라우저가 카메라와 감시 상태를 직접 소유한다. Node는 이미 새 프록시 경로를 제공한다. | 프론트엔드가 서버 스냅샷과 미저장 입력만 소유하게 한다. |

길이는 진단용이다. 함수가 길다는 이유만으로 파일을 쪼개거나 줄 수 상한을 맞추기 위해 코드를 압축하지 않는다.

### 최신 기준선과 이전 검수에서 달라진 점

- Python unittest 6개와 `uv lock --check`는 통과했다. 같은 모델·다른 모델 선택 시 세션 보존 검사도 통과했다. 기존 버전의 테스트 1개, 잠금 파일 누락, 모델 선택 시 이력 삭제라는 판정을 그대로 적용하지 않는다.
- 웹은 임시 복사본에서 TypeScript와 Vite 빌드에 성공했다. `npm test`는 `tests/web.test.mjs`와 `tests/watch.test.mjs`가 없어서, `npm run test:browser`는 `tests/browser.mjs`가 없어서 실패했다.
- 모의 카메라와 실제 로컬 HTTP 서버를 임시 포트로 실행했다. `/health`와 규칙 PUT→GET은 성공했다. `stop`은 실제 상태를 idle로 바꾼 뒤 `json` 이름 오류로 1을 반환했다. `shutdown`은 0을 반환했지만 직후 `/health`가 200이었다. `after_id=900` 요청은 감지 레코드 대신 시작·중지 이력을 반환했다.
- `serve`, `status`, `stop` 등의 분기는 생겼다. `dashboard`는 상태 출력으로 연결되고 `run`은 안내만 출력한다. 현재 `watch`와 TUI는 여전히 독립적으로 App과 provider를 생성한다. 함수 존재와 실제 처리 완료를 따로 판정한다.
- 검수 당시 12개 추적 파일의 변경 및 `workspace_tools.py`, `benchmarks/compare.py` 등 미추적 파일이 있었다. 작업 시작 시 다시 조사한다.

## 3. 작업 후 구조와 의존 방향

다음은 **변경 대상 중심의 목표 트리**다. 여기에 생략한 정상 모듈은 유지한다. 이름이 이미 정의된 클래스와 함수는 호출자 이전 전까지 유지한다. 신규 파일에 옛 코드를 복사해 두 구현을 장기 운영하지 않는다.

```text
llm-vlm-webcam/
├── vlm-agents, bin/vlm-agents, vlm_agents.py       동일한 CLI 진입점으로 위임
├── packages/
│   ├── vlm-agents-cli/src/vlm_agents_cli/
│   │   ├── tui.py                                 공개 run, 인자 해석, REPL/TUI 선택
│   │   ├── server_commands.py                     신규. 서버 기동과 SDK 하위 명령
│   │   ├── app.py                                 사용자 의도 분기와 세션·대화 조율
│   │   ├── commands.py                            명령 이름·별칭·도움말·완성 목록
│   │   ├── command_palette.py                     선택한 CommandSpec만 반환
│   │   ├── tui_app.py                             모달·포커스·입력 큐·구독 수명
│   │   ├── state.py                               표시용 순수 변환
│   │   ├── dialogs/                               검증된 입력 반환
│   │   └── widgets/                               전달받은 값 렌더링
│   ├── vlm-agents-core/src/vlm_agents_core/
│   │   ├── camera.py                              CLI에서 이동. 소스 검증과 FFmpeg argv
│   │   ├── camera_manager.py                      프로세스·프레임·재연결
│   │   ├── runtime.py                             서버 수명과 구성 요소 조율
│   │   ├── watch_engine.py                        실행·규칙 버전·검사 스케줄
│   │   ├── lamp_watch.py                          LAMP 전송과 판정 취득
│   │   ├── watch.py                               연속 확인·쿨다운과 단일 기록 함수
│   │   ├── snapshot.py                            폴백에 쓸 최근 프레임
│   │   ├── provider.py                            모델 HTTP·응답 스트림
│   │   ├── memory.py, session.py                  이벤트 원장과 대화 저장
│   │   ├── bus.py                                 구독자 등록·해제·통지
│   │   └── tool.py, permission.py, shell*.py …    기존 도구 정책·실행
│   ├── vlm-agents-server/src/vlm_agents_server/
│   │   ├── http_server.py                         aiohttp 조립·인증·등록·정리
│   │   ├── handlers.py                            요청 파싱·Runtime 호출·응답 변환
│   │   └── streams.py                             신규. SSE와 MJPEG 전송만
│   ├── vlm-agents-sdk/src/vlm_agents_sdk/         MuseClient와 HTTP 수명
│   ├── vlm-agents-protocol/src/vlm_agents_protocol/ 전송용 요청·응답 타입
│   ├── vlm-agents-schema/src/vlm_agents_schema/   WatchRule·Verdict·EventRecord
│   └── vlm-agents-plugin/src/vlm_agents_plugin/   기존 훅 진입점
├── backend/src/
│   ├── web.ts                                     정적 파일·인증·프록시
│   ├── http.ts                                    공용 HTTP 검증과 오류
│   └── lamp.ts                                    독립 실행용 기존 npm run api 보존
├── frontend/src/
│   ├── main.tsx                                   화면 구성과 서버 스냅샷
│   ├── api.ts                                     신규. REST·SSE·미리보기 URL
│   ├── watch.ts                                   화면용 타입과 입력 변환만
│   ├── components/
│   │   ├── WatchControl.tsx                       규칙 초안·시작·중지·충돌
│   │   ├── CameraPreview.tsx                      미리보기와 연결 상태
│   │   └── EventTimeline.tsx                      이벤트 정렬·표시
│   └── style.css
├── tests/                                         실제 실행 경로별 검사
└── benchmarks/compare.py                           제품 경로 측정 전용
```

**의존성 규칙**

- SCHEMA는 도메인 입력·판정의 검증 규칙을 소유한다. PROTOCOL은 전송용 타입을 소유한다. 단지 비슷해 보이는 DTO를 합쳐 JPEG가 EventRecord에 들어가는 구조를 만들지 않는다.
- CORE는 SCHEMA·PROTOCOL을 사용할 수 있다. Textual, Express, CLI, SERVER, SDK를 import하지 않는다. SERVER는 CORE에 요청을 전달하고 SDK는 공개 HTTP 계약만 사용한다.
- CLI의 서버 기동 코드만 SERVER를 import한다. 사용자 명령과 TUI는 SDK를 통해 상주 서버에 접근한다. 터미널 로컬 도구·세션은 기존 CORE를 직접 사용할 수 있다. SDK가 서버 클래스나 DB를 직접 참조하지 않는다.
- PLUGIN은 기존 HookRegistry를 사용한다. 동작이 단순하다는 이유로 플러그인·스키마·프로토콜 패키지를 합치지 않는다. import 시 장치·서버·DB를 열지 않는다.
- UI → SDK → SERVER → Runtime → 도메인/저장소의 한 방향을 유지한다. 일반 함수 하나로 충분한 곳에 base class·factory·service locator·새 이벤트 프레임워크를 추가하지 않는다.

## 4. 파일별 작업 순서

아래 CLI·CORE·SERVER·SDK·SCHEMA·PROTOCOL은 3장 트리의 해당 Python 소스 디렉터리를 뜻한다. 각 단계에서 먼저 6장의 대응 테스트를 추가한다. **A는 설치·정리, B~D는 감시 동작 교정, E~F는 호출자 전환, G는 정리와 회귀 확인**으로 변경을 구분한다. 동작 교정은 이전 설계의 미완성 부분이다. 순수한 코드 이동과 같은 변경 묶음에 넣지 않는다.

### A. 편집 원본과 실행 경로를 확정한다

1. `git status --short`, `git diff --stat`, `git diff --cached --stat`을 기록한다. `git ls-files packages/vlm-agents-cli/build` 결과를 `src`와 상대경로별로 비교한다. 차이가 있던 파일은 `app.py`, `camera.py`, `command_palette.py`, `commands.py`, `dialogs/watch_dialog.py`, `theme.tcss`, `tui.py`, `tui_app.py`, `widgets/chat_view.py`다. 빌드 사본에만 남은 동작은 테스트와 이력을 확인하고 필요한 부분만 src에 반영한다. 전체 덮어쓰기를 금한다.
2. `.gitignore`에 `/packages/vlm-agents-cli/build/`를 추가한다. 사본의 미보존 작업과 기존 스테이징이 없고 재생성이 확인된 경우에만 `git rm -r --cached -- packages/vlm-agents-cli/build/`로 추적을 해제한다. 실제 파일은 남긴다. 기존 docs 제외 규칙, 미추적 작업 파일, 라이선스는 건드리지 않는다.
3. 루트 `pyproject.toml`의 `muse-cli/server/sdk/plugin` 키를 각 배포 이름 `vlm-agents-*`와 맞춘다. CLI가 직접 import하는 SERVER와 SDK, JPEG 인코더를 소유할 패키지의 Pillow, SERVER의 aiohttp 등 직접 의존성을 각 패키지 선언에서 확인한다. `requirements.txt` 기반 경로도 실제 실행에 필요한 패키지와 맞춘다. 변경이 필요할 때만 `uv lock`을 실행하고 관계없는 버전 변경은 제외한다.
4. `vlm-agents` → `bin/vlm-agents` → `vlm_agents_cli.tui.run`, `vlm_agents.py`, 패키지 콘솔 스크립트가 같은 인자와 종료 코드를 전달하게 한다. `python -m vlm_agents_cli.tui`도 직접 실행 진입점을 갖게 한다. uv 없는 경로에서 SERVER·SDK import가 빠지지 않게 한다. 실행할 때마다 다른 Python에 `pip --user`를 자동 실행하지 않는다. 누락된 경우 정확한 설치 안내와 실패 코드를 준다.
5. 별도 임시 경로에서 wheel을 만들고 `theme.tcss`, dialogs, widgets 포함 및 저장소 밖에서의 `--help` 출력을 확인한다. 개발 폴더의 PYTHONPATH가 패키징 오류를 가리지 않게 한다.

### B. 카메라에서 프레임을 한 번 읽고 여러 곳에 전달한다

- **CLI/camera.py → CORE/camera.py** — 실제 `classify_source`, `build_ffmpeg_args`, 장치 열거와 검증을 옮긴다. `CameraManager._classify_source`와 `_build_args`의 옵션 차이를 소스별 테스트로 기록한 뒤 합친다. 기존 CLI import가 필요한 경우 재수출만 유지한다. test·장치·파일·RTSP 각각의 입력 검증, 크기, FPS, 필터, EOF 동작을 보존한다. 원격 주소 자격 정보와 FFmpeg stderr를 그대로 출력하지 않는다.
- **CORE/camera_manager.py** — 시작·중지·재연결의 주인을 여기로 한정한다. `_run_task`와 `_reader_task`를 생성한 곳에서 종료까지 기다린다. `start()` 반환을 첫 프레임 수신으로 해석하지 않는다. 불완전한 RGB 프레임은 버린다. 입력 크기는 설정된 너비 × 높이 × 3으로 계산한다. 마지막 프레임, EOF, 재시도 가능 장치 오류와 명시적 중지를 구분한다. 재시도 중 stop이 오면 재기동하지 않는다.
- **CORE/runtime.py + SERVER/streams.py** — 현재 `_watch_loop`와 `handle_preview`가 둘 다 `frame_queue.get()`을 호출한다. 감시용 큐의 소비자는 하나로 제한한다. 읽기 성공 시 JPEG를 한 번 만들고 `(seq, jpeg_bytes)` 최신값을 교체한 뒤 `asyncio.Condition.notify_all()`로 알린다. 미리보기는 각자의 마지막 seq 이후 값을 기다린다. 잠금을 놓은 다음 소켓에 쓴다. 종료 시에도 대기자를 깨운다. 느린 탭은 중간 그림을 건너뛰어도 감시를 지연시키지 않는다.
- 실시간 입력은 기존 크기 1 큐에서 오래된 프레임을 교체한다. 파일 분석은 소비자가 준비된 뒤 순서대로 처리하고 마지막 프레임을 처리한 다음 끝낸다. 감시가 멈춘 동안 미리보기까지 큐에서 막히지 않게 한다. `CORE/snapshot.py`의 판정용 버퍼와 `SERVER/snapshots.py`의 저장 형식·시간 단위를 먼저 비교한다. 호출자가 없는 중복 저장소만 제거한다.

**이 단계의 완료 증거** — 합성 프레임마다 순번을 넣는다. 동일한 입력과 제어된 소비 속도에서 미리보기 0개와 2개의 감시 수신 순번이 같다. 느린 구독자 하나를 끊어도 다른 구독자와 감시는 계속된다.

### C. 감시 상태와 판정 저장을 한 경로로 합친다

1. **CORE/runtime.py**에서 `AgentRuntime`은 카메라·모델 연결·엔진·원장을 생성하고 정리한다. `connect_model`이 실제 연결 결과를 반영하게 한다. 서버 실행·카메라 준비·모델 연결·감시 중을 서로 다른 상태로 노출한다. 기본값 `test`가 실제 카메라 미연결을 숨기지 않게 설정 출처와 입력 종류를 표시한다. `_watch_loop`의 10ms 대기 코드를 실제 엔진 호출로 바꾼다.
2. **CORE/watch_engine.py**에서 `state`와 `_watching` 중복을 없앤다. 상태·실행 ID·규칙·revision·소유 세션을 여기서만 바꾼다. `start`가 중복되면 같은 실행을 반환하고, `stop`이 중복돼도 새 이벤트나 작업을 만들지 않는다. 연결 복구 시 실제 지연을 적용하되 카메라 재기동은 CameraManager 한 곳에서 한다. 테스트는 가짜 시계로 진행한다.
3. **SCHEMA + WatchEngine**에서 `WatchRule`의 기존 검증을 재사용한다. 웹 편집 허용 필드는 `prompt, interval_sec, confirm, cooldown_sec, severity`다. 누락, 빈 문구, 잘못된 타입·범위, 허용 외 필드를 거부한다. `expected_revision` 비교와 규칙 교체를 같은 잠금 안에서 처리한다. 성공한 규칙 교체만 버전을 한 번 올린다. 저장된 규칙으로 start·stop을 해도 버전은 유지한다. 규칙을 동반한 start도 같은 검증을 거친다. 이전 버전은 409와 현재 규칙·버전으로 복구시킨다. 기존 테스트가 시작 횟수를 revision으로 가정했다면 의미 변경을 명시하고 별도 검사를 추가한다.
4. **CLI/app.py의 기존 감시 처리 → CORE/watch_engine.py, lamp_watch.py, watch.py** 순으로 옮긴다. 전송 세션과 owner 세션을 분리한다. LAMP 프레임 전송, interval 기반 검사, 기존 폴백, 파싱 오류 시 unknown, 연속 확인, 쿨다운을 보존한다. 모델 인증 실패를 다른 경로로 재시도하지 않는다. 대화용 reasoning 설정은 LAMP 판정과 분리한다.
5. **지연 판정 차단** — 현재 `LampWatcher.check`는 `await lamp_ask` 직후 내부에서 저장한다. 바깥 루프에서 반환값만 버리면 이미 DB에 기록된다. 판정 취득과 저장을 분리하고 마지막 검증을 `process_verdict` 앞에 둔다. 다음은 순서 예시다. 실제 객체에 맞춰 기존 함수를 활용한다.

```python
# 네트워크 대기 중에는 중지와 규칙 변경이 가능해야 한다.
async with self._lock:
    token = (self.run_id, self.revision, self.owner_session_id)
    if self.run_id is None:
        return
    watcher = self.watcher
verdict = await watcher.ask_verdict()
async with self._lock:
    if token != (self.run_id, self.revision, self.owner_session_id):
        return
    record = process_verdict(
        self.machine, verdict, monotonic_now=time.monotonic(),
        detected_at=datetime.now(timezone.utc).isoformat(),
        session_id=token[2], source="lamp", ledger=self.ledger,
    )
```

6. 중지 시 먼저 실행을 무효화하고 잠금을 놓은 뒤 task 취소·회수를 기다린다. 규칙 변경 시 이전 연속 확인 횟수를 넘기지 않는다. LAMP와 폴백 모두 같은 `process_verdict`를 거친다. `EventLedger.record` 성공 후 반환된 ID만 통지한다. DB 실패 시 허위 알림을 보내지 않고 실패를 표시한다. LAMP 종료는 소유 경로에서 실행당 한 번 보장한다.
7. **CORE/memory.py, bus.py** — 감지 이력은 SQLite 원장, 실행 상태 알림은 기존 Bus가 맡는다. Runtime·HTTP의 각자 다른 리스트와 임시 ID 생성을 제거한다. `get_events`는 owner 필터 후 `id > after_id` 조건으로 오름차순 반환한다. 최초 조회는 최근 50개, 최대 200개다. 기존 세션 조회, 시간 조건 및 MCP 접근 범위를 유지한다. 스키마 변경 전 임시 복사본으로 과거 데이터를 읽는 검사를 둔다.

### D. 서버와 SDK 사이의 계약을 고정한다

**SERVER/http_server.py**의 실제 실행 경로는 한 이벤트 루프와 주입받은 Runtime을 쓴다. `runtime=None`에서 만들어 내는 성공 응답·`test-run`을 제거한다. 서버가 준비되지 않으면 시작 실패 또는 명시적인 503으로 알린다. `SERVER/__init__.py`가 내보내는 `ApiHandlers`, `make_handler`, `serve`는 호출부와 반환 타입을 조사한다. 기존 동기 호출자를 깨뜨리지 않도록 호환 진입점을 남기되, 요청마다 `asyncio.run`으로 새 감시 상태를 만들지 않는다. 기존 반환 타입까지 대체할 수 없다면 호환 경로를 무리하게 제거하지 말고 미전환 호출자와 이유를 보고한다.

| 경로 | 책임과 검증 | 웹 허용 |
|---|---|---|
| `GET /health` | 프로세스 생존만 확인한다. 설정·키를 반환하지 않는다. | 프록시 목록에서 제외 |
| `GET /api/status`, `GET /api/watch/rule` | Runtime 스냅샷을 읽는다. GET에서 초기화하거나 상태를 바꾸지 않는다. | 허용 |
| `PUT /api/watch/rule` | 본문 `rule`과 `expected_revision`을 검증하고 Runtime을 한 번 호출한다. | 허용 |
| `POST /api/watch/start`, `POST /api/watch/stop` | 현재 실행과 규칙 버전이 응답·SSE에서 같다. | 허용 |
| `GET /api/events` | owner를 서버에서 확정한다. 시간·limit·after_id를 검증한다. | 허용 |
| `GET /api/stream`, `GET /api/camera/preview` | SSE와 MJPEG를 구분하고 각 연결의 자원만 해제한다. | 허용 |
| `POST /api/shutdown` | 제어 권한 확인 후 종료 요청 수락을 응답하고 서버의 종료 신호를 설정한다. | 거부 |
| 기존 `POST /api`, 모델 연결·대화·카메라 제어 | 호환에 필요한 동작만 명시적으로 연결한다. 임의 메서드 호출을 받지 않는다. | 거부 |

- **SERVER/handlers.py**에서 입력 파싱과 응답 변환을 수행한다. `self.rules`, `runtime.watch.rule = ...` 같은 우회 갱신은 없앤다. JSON 오류·권한 부족·버전 충돌·모델 미연결을 구분하고 내부 예외 원문을 브라우저에 내보내지 않는다. CLI 제어 토큰, Node용 제한 토큰, 모델 키를 서로 별도로 취급한다. Python 서버도 메서드와 경로를 직접 인가한다.
- **SERVER/streams.py**에서 Bus 구독을 등록하고 `finally`에서 같은 핸들러를 해제한다. 한 구독자의 느린 쓰기로 전체 발행을 막지 않는다. 대기 중에는 heartbeat만 보낸다. 마지막 이벤트를 반복 전송하지 않는다. 재연결은 최신 상태와 마지막으로 저장한 ID 이후의 원장 조회로 복원한다. 먼저 구독하고 조회와 실시간 데이터는 ID로 합쳐 그 사이 기록을 놓치지 않는다.
- **SDK/__init__.py**의 `MuseClient`에 비동기 컨텍스트 관리와 `aclose`를 제공한다. transport 타입은 실제 AsyncClient와 맞춘다. JSON 요청의 인증·상태 코드·오류 변환은 공통으로 처리하고 스트리밍은 별도로 닫는다. 공개 `events(session, **filters)`와 `watch(session, prompt, **kwargs)`의 기존 인자·반환·필터 의미를 확인한다. 현재 `POST /api`와 새 REST 간 차이는 호환 검사로 고정한다. 과거 세션 조회를 현재 owner 조회로 몰래 치환하지 않는다.

### E. CLI와 TUI의 중복 실행을 제거한다

1. **CLI/tui.py → CLI/server_commands.py** — `_run_serve`와 서버 관련 하위 명령만 옮긴다. URL·인증·타임아웃·SDK 종료는 한 경로를 사용한다. `_run_stop_cli`에서 `json`이 다른 함수의 지역 import에 의존하는 오류를 고친다. 기계 판독 출력은 stdout, 진단은 stderr로 분리한다. 성공 메시지는 실제 응답과 일치시킨다.
2. `serve`의 대기 이벤트를 shutdown 핸들러·SIGINT·SIGTERM과 공유한다. `shutdown`은 `stop_watch`를 호출하고 예외를 삼키던 코드를 제거한다. 요청 수락 후 신규 작업 차단 → 감시·LAMP 종료 → 카메라 회수 → 구독·HTTP·DB 정리 순서를 보장한다. 시작 중 포트 바인딩이 실패해도 이미 연 자원을 닫는다. `status`, `stop`, `shutdown`, `doctor`, `--help`는 새 서버를 실행하지 않는다.
3. `watch`, TUI, `dashboard`는 동일 인스턴스에 접속한다. 기존 설계의 자동 기동 경로는 사용자별 락을 잡은 뒤 재확인한다. 다른 프로세스가 포트를 점유하면 명확히 실패한다. `dashboard`는 실제 제한 권한의 Node 서버를 연결하고 `run`은 기존 단일 대화 처리를 재사용한다. 비대화형 파일 변경·셸 요청은 기본 거절한다. 미지원 동작에 성공 코드 0을 돌려주지 않는다.
4. **CLI/app.py**의 `App.command`에서 `split_command`로 한 번 해석하고 세션·모델·감시·터미널별 기존 메서드에 위임한다. 카메라 열기·DB 감지 기록·별도 watch 루프를 SDK로 모두 전환한 뒤 삭제한다. 대화 이력 조회는 `SessionStore.load_limited`를 이용한다. 기존 전체 이력 열람과 원본 저장은 보존한다. 대화 내용이 JSON으로 보인다는 이유만으로 도구 실행을 승인하지 않는다.
5. **CLI/commands.py, command_palette.py, dialogs/** — `COMMANDS`에서 별칭, 도움말 필터, 팔레트, 자동 완성 후보를 만든다. 도움말 문자열을 정규식으로 다시 읽지 않는다. `/reasoning`, `/reasinging`, `/thinking`은 인자가 없으면 같은 ReasoningDialog를 열고, 인자가 있으면 `parse_reasoning` 한 곳에서 검증한다. Esc는 이전 값과 입력을 보존한다. `/help 검색어`와 HelpDialog의 후보가 같아야 한다.
6. **CLI/tui_app.py** — `on_composer_submitted`, 팔레트, 단축키가 `_dispatch_input`으로 합류하게 한다. 실행 중에도 cancel·상태 조회는 즉시 처리한다. 대화는 기존 8개 한도를 지키고, 텍스트·owner·모델·effort를 제출 시점에 묶어 `_process_item`이 실제 사용하게 한다. 50ms 폴링과 재귀적인 `_run_line` 대신 단일 FIFO 작업자가 `await queue.get()`으로 대기하게 한다. 취소된 대화의 완료 알림이나 이전 세션 응답이 새 화면에 붙지 않게 한다.
7. **CLI/state.py, widgets/, theme.tcss** — 화면 표시용 함수에 DB 연결 대신 조회된 행을 전달한다. 스트림 청크와 최종 텍스트가 두 번 표시되지 않게 하고 모델 출력의 대괄호를 마크업으로 해석하지 않는다. `_run_command`, `_tick_status`, `TerminalPanel` 삭제 전 Textual action, CSS selector, 동적 조회, export까지 찾는다. F2/F3와 터미널 복귀 포커스를 확인한다.

### F. 대시보드에서 감시 로직을 걷어낸다

- **backend/src/web.ts** — 정적 파일, 브라우저 인증, D의 허용 목록 프록시만 남긴다. CLI가 검증한 `VLM_AGENTS_SERVER_URL`을 Node의 `CLI_SERVER_URL`로 명시적으로 전달한다. 사용자 입력으로 upstream을 바꾸지 않는다. `...req.headers` 복사를 제거하고 필요한 헤더만 복사한다. 브라우저 쿠키·Authorization은 upstream으로 전달하지 않는다. `--ssh`와 `start-ssh.sh`의 모델 키 의존성도 검사한다.
- **backend/src/http.ts, watch.ts, lamp.ts** — Host·Origin·본문 크기·JSON 검증을 유지한다. 일회용 접속 코드 교환 후 HttpOnly·SameSite=Strict 세션을 사용한다. 자식 프로세스에 모델 키나 키 파일 경로를 상속하지 않는다. `npm run api`를 사용하는 독립 경로의 import를 확인한 다음 사용되지 않는 감시 질문 조립·스키마·키 읽기만 제거한다.
- **frontend/src/api.ts** — 같은 origin의 REST, SSE 연결·종료, 미리보기 주소를 담당한다. 연결 시 상태·규칙·이벤트를 읽고 SSE 재연결 시 마지막 ID 이후를 보충한다. 이벤트 수가 페이지 한도를 넘으면 마지막 ID를 갱신하며 이어 읽는다. React effect 정리에서 EventSource와 진행 중 fetch를 해제한다.
- **frontend/src/main.tsx, watch.ts** — 기존 `POST /api`의 models/frame/check 경로, `getUserMedia`, 타이머, 브라우저 WatchMachine과 확인 횟수 계산을 제거한다. 새 경로의 통합 테스트가 통과하고 다른 호출자가 없을 때 `camera.ts`를 제거한다. 서버 연결이 끊기면 마지막 상태와 연결 끊김을 구분해 표시한다. 재접속 자체로 start를 보내지 않는다.
- **components/WatchControl.tsx** — 입력 중 초안과 서버 적용값을 구분한다. 저장 중 연속 제출을 막고 409에서는 초안을 보존하며 최신 버전과 다시 적용할 선택지를 제공한다. **CameraPreview.tsx**는 MJPEG와 연결 상태만 표시한다. **EventTimeline.tsx**는 owner 변경 시 목록을 분리하고 동일 ID를 한 번만 표시한다. 레이블·키보드 이동·현재 포커스·오류 안내를 유지한다.

### G. 남은 중복과 죽은 코드를 제거한다

- **CORE/provider.py, session.py** — 요청 생성 및 SSE 파싱의 동일한 부분만 합친다. 일반 텍스트·스트리밍·도구 호출의 종료, 타임아웃, 잘못된 응답, 인증 실패를 구분한다. 새 대화의 요청 크기는 제한하되 도구 결과가 요청과 분리되지 않게 한다.
- **CORE/tool.py, permission.py, workspace_tools.py, shell_tools.py, terminal_pty.py** — `run_tool_loop`와 실제 실행기가 같은 요청에 권한 확인을 중복 수행하는지 테스트한다. 공개 조회 메서드가 있다면 `registry._tools` 접근을 없앤다. 최종 실행 직전에 권한 확인을 강제하고 거절·취소 시 부작용이 없게 한다. 단순 중복 제거를 이유로 직접 호출하는 경로의 검사를 없애지 않는다.
- **benchmarks/compare.py** — 제품 동작을 흉내 내는 측정값은 실제 CLI·SDK를 통과한 결과와 구별한다. 외부 모델을 호출하는 기본 명령은 오프라인 회귀 검사에 넣지 않는다. 호출 횟수·중복 저장·유실·자원 회수 등 재현 가능한 지표만 보고한다.

## 5. 변경을 검토하는 기준

각 변경 묶음에서 아래 질문에 코드 경로와 테스트 이름으로 답한다.

| 질문 | 통과 기준 |
|---|---|
| 상태를 누가 바꾸는가? | 규칙 버전은 WatchEngine, FFmpeg는 CameraManager, 감지 기록은 process_verdict → EventLedger, 사용자 선택은 TUI/웹 초안으로 소유자가 명확하다. |
| 한 번의 입력이 몇 번 실행되는가? | 제출 1회당 큐 등록 1회, 감시 1회당 실행 ID 1개, 판정 확정 1회당 INSERT 1회다. 화면을 추가해도 모델 요청 수가 늘지 않는다. |
| 실패 시 무엇이 남는가? | 시작 도중 실패, 요청 취소, EOF, 종료 신호가 발생해도 생성자가 연 자원을 회수한다. 취소 예외는 정리 후 상위로 전파하고 정상 종료로 처리할 경계에서만 소비한다. |
| 데이터의 형태가 명확한가? | 외부 입력은 경계에서 검증한다. 내부에는 기존 WatchRule·Verdict·EventRecord를 전달하고 HTTP·JSONL 변환은 출력 지점에서 한다. 여러 계층에서 같은 dict의 필드를 수정하지 않는다. |
| 삭제 근거가 있는가? | 호출부, 공개 심벌, 동적 action, 설정·테스트·패키징에서 더 이상 참조하지 않는다는 근거가 있다. 같은 기능을 새 이름으로 복제하지 않는다. |
| 변경을 독립적으로 검토할 수 있는가? | 이동, 동작 수정, 스타일 변경의 차이를 설명할 수 있다. 무관한 포맷 변경·잠금 파일 재생성·신규 프레임워크가 없다. |

### 작성 규칙

- 프로젝트의 기존 Python·TypeScript 스타일을 따른다. 외부 경계와 반환값에 구체적인 타입을 쓴다. 새 추상화는 실제로 반복하는 규칙이 있을 때만 도입한다. 단순 위임 전용 파일이나 `utils.py`, `common.ts`에 서로 다른 책임을 모으지 않는다.
- 오류 대응이 달라지는 위치에서 필요한 예외만 잡는다. `except Exception: pass`, 빈 오류 응답, 임의의 성공 fallback을 없앤다. 사용자에게는 실패한 동작과 복구 방법을 알려 준다. 로그에는 키·원본 영상·개인 경로·인증 헤더를 남기지 않는다.
- 런타임 상태 동기화에 고정 sleep을 쓰지 않는다. 대기에는 종료 조건·취소 경로가 있어야 한다. 연결·큐·task·파일·프로세스마다 닫을 책임을 한 곳에 둔다.
- 주석은 규칙 변경 도중 도착한 판정을 버리는 이유처럼 코드만으로 알기 어려운 제약을 적는다. 검증되지 않은 성능 개선 수치나 구현체와 다른 설명은 제거한다.

## 6. 테스트와 완료 보고

### 검증할 파일과 최소 시나리오

현재 루트 `tests/test_runtime.py`는 유지한다. 아래 이름은 신규 검사 위치다. 같은 목적의 검사가 이미 생겼다면 그 파일을 확장한다. 테스트 기대값에 제품 코드를 복사하지 않는다. 임시 포트·임시 HOME·임시 DB·합성 입력과 가짜 모델 응답으로 실제 CLI → HTTP → Runtime → DB가 이어지는 통합 검사도 포함한다.

| 단계 | 파일 | 반드시 검증할 내용 |
|---|---|---|
| A | `tests/test_entrypoints.py` | 래퍼·콘솔·모듈의 help 출력과 종료 코드, 다른 작업 경로, 잘못된 인자 거절, help 중 카메라·네트워크 호출 0회 |
| B | `tests/test_camera_manager.py` | 소스별 argv, 짧은 read, 파일 EOF, 재연결 중 stop, 두 번 시작·중지, 구독자 0/2개, 종료 후 남은 자식 0개 |
| C | `tests/test_runtime.py` | 기존 모델 선택·세션 보존, 실제 준비 신호, 시작 실패의 정리, 시작·중지와 규칙 버전 분리. `_camera_task` 존재나 `AsyncMock.called`만으로 준비 완료를 판정하지 않는다. |
| C | `tests/test_watch_engine.py` | confirm=2에서 yes→unknown→yes는 0건, 다음 yes에 1건, 연속 yes 중 중복 0건, no와 쿨다운 이후 재감지, DB 실패 시 가짜 성공 통지 0건 |
| C·D | `tests/test_dashboard_sync.py` | SDK 두 개가 같은 run_id 관찰, 같은 revision 변경 2개 중 성공 1개·409 1개, 유효 판정 기록과 이전 버전의 늦은 판정 폐기, owner가 다른 데이터 노출 0건 |
| D | `tests/test_server_sdk.py` | 인증 누락·제한 토큰·허용 경로, 잘못된 JSON과 범위, 기존 SDK 호환, after_id=900보다 큰 행이 없으면 빈 결과, SSE 재연결·중복 제거와 구독 해제 |
| E | `tests/test_cli_commands.py` | 실제 stop 후 종료 코드 0·JSON 유효·서버 생존, shutdown 후 제한 시간 내 서버 프로세스 종료와 포트 해제, 연결 실패 시 비정상 종료. `watch --json`의 각 줄을 독립 파싱 |
| E | `tests/test_tui.py` | Textual `run_test`로 별칭 3개·도움말·키보드 선택·Esc·F2/F3·큐 8개와 초과 입력·취소·모델 전환 직후 대기 입력 소유권 확인 |
| F | `tests/web.test.mjs` | 실제 Node 프록시의 허용·거부, Origin·일회용 코드 재사용·자격 정보 미전달, SSE·MJPEG 연결 해제. 거부 요청은 upstream 호출 0회 |
| F | `tests/watch.test.mjs` | 가짜 Runtime 응답을 사용해 규칙 저장·충돌 복구, owner별 이벤트 병합과 중복 제거, 잘못된 응답에서 상태 보존 확인 |
| F | `tests/browser.mjs` | Playwright로 브라우저 카메라 권한을 거부하고도 미리보기 확인. 두 탭에서 규칙 변경, 새로고침, 모든 탭 종료 후 SDK로 같은 run_id 및 감시 지속 확인 |
| G | `tests/test_tool_permissions.py` | 승인·거절 호출 횟수, 비대화형 거절, 경로 경계, 취소 후 자식 회수, 승인 없는 파일 변경 0건 |
| G | `tests/test_provider_session.py` | 가짜 transport에서 401 반복 요청 0회, 분할 스트림, 취소 시 닫힘, 대용량 이력에서 완결된 최근 대화만 전송하고 원본 이력 유지 |

**가장 먼저 작성할 동시성 검사** — `asyncio.Event` 두 개로 가짜 모델의 응답을 제어한다. 정상 판정이 한 번 저장되는 대조군을 먼저 확인한다. 다음 검사에서 가짜 모델이 요청 수신 신호를 보낸 뒤 응답을 보류한다. 규칙을 변경하고 응답을 풀어 이전 판정을 전달한다. 새 revision의 상태·hits·DB·SSE·JSONL에 이전 결과가 없음을 확인한다. 같은 검사를 중지 후 재시작으로 반복한다. 요청이 아예 실행되지 않아 0건이 되는 거짓 통과를 막는다.

### 실행 명령

소스 변경이 모두 반영된 별도 작업 복사본에서 실행한다. 추적 파일만 가져오면 미추적 소스와 신규 검사가 빠질 수 있다. 사용자 환경의 `node_modules`나 `.venv`를 덮어쓰지 않는다. Python 3.11 이상, Node는 `package.json`의 engines 조건을 따른다.

```bash
set -eu
uv lock --check
uv sync --all-packages --frozen
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m vlm_agents_cli.tui --help
./vlm-agents --help
npm ci
npm test
npm run test:browser
git diff --check
git diff --cached --check
```

`npm test`는 `pretest`에서 빌드한다. 빌드 성공과 테스트 성공을 구분한다. 설치된 `playwright-core`가 사용할 브라우저 실행 경로를 확인한다. 브라우저가 없거나 장비가 필요한 경우 실행하지 못한 항목과 사유를 적는다. 테스트를 삭제하거나 빈 테스트로 통과시키지 않는다. Git 검사 두 개는 실제 변경 워크트리에서 수행하고 미추적 신규 파일은 별도로 확인한다.

### 최종 보고 양식

1. **변경 요약** — 이전 호출 흐름과 변경 후 호출 흐름을 각각 한 줄로 적고 실제 수정·이동·삭제 파일을 트리로 제시한다.
2. **동작 차이** — 사용자에게 달라진 명령·응답·오류·버전 규칙, 보존한 공개 API·DB 호환성, 남아 있는 호환 코드의 호출자를 밝힌다.
3. **검증 결과** — 명령, 성공·실패·미실행 수, 실패 원인과 재현 절차를 기록한다. 카메라 수, 모델 전송 횟수, DB 기록 ID, 열린 구독 수, 종료 코드 등 관찰값을 포함한다.
4. **남은 위험** — 임시 환경에서 검증한 범위와 실제 노트북 웹캠·Z840에서 확인할 범위를 구분한다. 미완료 항목은 해당 파일과 다음 검사까지 남긴다. 기존 사용자 변경과 워커의 변경을 분리해 보고한다.
