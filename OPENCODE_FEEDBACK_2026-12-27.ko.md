# 영상 이벤트 에이전트 3차 검수 보고서와 OpenCode 수정 프롬프트

2026-12-27 · 저장소 `llm-vlm-webcam` · 검수 HEAD `3c2d468` · 이전 기준 `d8c49be`

## 1. 판정과 우선순위

**출시 보류.** 이전 검수에서 지적한 소유 세션 저장, 모델의 이벤트 조회 범위, 추론 팝업은 개선됐다. CLI 감시와 MCP가 실행 단계에서 막히고, 주 감시 경로에서 설정이 무시된다. 웹에서는 감시가 꺼졌는데 켜져 있는 것처럼 보인다. 모델 셸은 등록되지 않았다. 현재 권한 처리 상태에서 셸 도구만 연결하면 안 된다.

검수 기준은 [1차 W01~W11](docs/realtime-event-agent-worker-guide.ko.md)과 [2차 R1~R9](docs/opencode-review-and-terminal-port.ko.md)다. 두 파일은 현재 작업 공간에는 있지만 Git의 `docs/` 제외 규칙 때문에 새 체크아웃에서는 없을 수 있다. 이 문서만으로도 아래 수정 작업을 수행할 수 있다.

**읽는 방법** ‘재현’은 해당 커밋에서 직접 실행한 결과, ‘코드’는 호출 경로로 확인한 사실, ‘목표’는 워커가 새로 만족해야 할 조건이다. 심각도 P0는 실행 불가·잘못된 감시·세션 노출, P1은 운영 안정성·도구 통합, P2는 사용성·정리다. 해당 흐름을 배포하기 전 P0를 먼저 해결한다.

| 순위 | 사용자가 겪는 문제 | 근거 | 담당 작업 |
|---|---|---|---|
| P0 | `watch --json`이 첫 프레임 전에 종료 | 재현. 읽기 전용 rule 대입, 종료 1 | F01 |
| P0 | 유효한 `mcp --session`과 `--all-sessions` 모두 시작 불가 | 재현. argparse에 mcp가 재전달됨 | F01 |
| P0 | 30초 간격, 3회 확인이 5초 후 두 번째 yes에 발화 | 재현. run_watch의 독립적인 기본값 | F02 |
| P0 | /events에서 타 세션 근거가 표시됨 | 재현. 화면도 전체 조회를 사용 | F03 |
| P0 | 웹 검사 형식 오류 뒤 오탐, 카메라 재시작 후 감시 상태 오표시 | Chrome 가상 장치로 재현 | F04 |
| P0 | Ctrl+O 검색 한 글자에 예외 | Textual Pilot에서 DuplicateIds 재현 | F05 |
| P0 | 일반 wheel 설치 시 TUI 스타일 로딩 실패 | 빌드한 wheel에서 StylesheetError 재현 | F09 |
| P0 · 모델 셸 연결 전 | gate 없는 쓰기, 잘못된 JSON 실행, 문자열 거부가 승인 처리됨 | 가짜 핸들러로 재현. 현재 /agent에는 셸 미등록 | F06 |
| P1 | USB 시험과 감시 입력 불일치, 정리 도중 재시작 가능 | 코드. FFmpeg 중복 경로와 수명주기 | F02 |
| P1 | 로컬 기본 키 입력란을 비우면 HTTP 400, 진단에 입력 주소 노출 가능 | 웹 재현과 Python 코드 검토 | F04, F08 |
| P1 | 셸 시간 제한과 출력 경계 오동작, PTY가 이벤트 루프를 멈춤 | 실제 자식 프로세스 시험 | F07 |
| P2 | 도움말·상태·배포 문서와 실제 기능 차이 | 명령 목록, 파일 대조 | F05, F09 |

### 1.1 기존 계획 대비 실제 이행

`c7ea449`는 ignore 변경, `967bf49`는 두 번째 구현, `3c2d468`은 비TTY termios 예외 및 PTY 시험 종료 보완이다. `git diff --stat d8c49be..3c2d468` 기준 32개 파일, 1,189줄 추가, 139줄 삭제다. 커밋 제목의 완료 범위를 그대로 인정하지 않고 사용자 경로별로 대조했다.

| 2차 항목 | 연결된 1차 요구 | 실제로 된 부분 | 남은 부분과 판정 |
|---|---|---|---|
| R1 | W01·W02·W08 | owner_session_id, 세션 인덱스와 count, event_tools 공통 검증, /agent 범위 제한 | 화면 범위·초기 모델·신뢰 대상·진단은 미완. MCP 실행 회귀. 부분 이행 |
| R2 | W03·W04·W05·W09 | App.set_rule, 읽기 전용 rule, F2 일부 필드 전달 | 실행 주기·확인 횟수·재접속·입력 통합·JSONL 미완. 핵심 동작 불합격 |
| R3 | W06 | 직접 입력 세 별칭, 여섯 단계 모달, high 적용·잘못된 값 유지 | 팔레트, 설정 파일 검증, 한 에이전트 턴의 값 고정 누락. 직접 입력 경로 통과 |
| R4 | W06 | CommandSpec, 검색형 HelpDialog, /help 검색어 | 팔레트 예외, /cancel·세션·MCP·셸 명령 라우팅, 자동 완성, 스트리밍 미완 |
| R5 | W07 | 1차 check와 피드 유지. 2차에서 tests/watch.test.mjs 추가 | **2차 변경에 frontend/src와 backend/src 수정 0개**. 제품 코드 보완 요구 미이행 |
| R6 | W01·W10 | 도구별 스키마 전달, event_tools 공유 | 승인·잘못된 인자·실행 한도·저장 후 알림 미완 |
| R7 | W10 | !, /shell, /jobs, /output, /kill, 프로세스 그룹, 메모리 출력, MIT 고지 | 모델 셸 도구·승인창·출력 패널은 실제 앱에 미연결. 시간 제한과 공유 정책 미완 |
| R8 | W10 | F3 바인딩, PTY 열기·직접 write·종료 시험 | /terminal 미연결, 실제 키 전달·비동기 대기·복원 미검증 또는 실패 |
| R9 | W11 | pretest 빌드, 깨끗한 uv와 npm 설치 성공 | wheel 리소스 누락, 문서·테스트 근거 갱신 미완 |

### 1.2 검증 기록

| 환경·방법 | 관찰 결과 |
|---|---|
| 기존 .venv, Python 3.14.4, Textual 8.2.8, 임시 HOME과 VLM_AGENTS_HOME | unittest 126개 통과. SQLite 미종료 ResourceWarning 발생 |
| HEAD를 git archive로 추출한 임시 사본 | uv sync --frozen --all-packages 성공. Python 3.13 환경의 unittest 126개 통과. 동일 종류 경고 |
| Node 24.24.0, 기존 환경 및 임시 사본의 npm ci 후 npm test | 각각 빌드 성공, 5개 통과. 서로 다른 10개 시험으로 계산하지 않는다. |
| 임시 루프백 HTTP 가짜 모델, 4초 FFmpeg 영상, 실제 vlm_agents.py subprocess | watch 실패 지점은 /v1/models 성공 직후. 입력 파일 디코드까지 도달하지 못함 |
| Textual Pilot 80×24, 인메모리 SQLite, 가짜 모델·시계 | 추론 세 별칭과 /help reasoning 작동. 이벤트 조회 범위·주기 오류와 팔레트 예외 재현 |
| Chrome headless + Playwright 가상 카메라 + 실제 빌드한 React와 Express + 임시 루프백 모델 | 빈 키 400, 잘못된 JSON 후 발화, 재시작 후 자동 검사 미실행 재현 |
| 로컬 /bin/sh, 제한된 임시 자식 프로세스, 가짜 쓰기 콜백 | 셸 백그라운드 시간 제한, UTF-8 출력, PTY 지연, 권한 검사 오류 재현 |
| uv build --wheel --package vlm-agents-cli 후 wheel만 풀어 우선 import | theme.tcss 없음. run_test에서 CSS 읽기 예외 |

검수 중 실제 Radiance 키·영상·사용자 이벤트 DB를 시험에 사용하지 않았다. 물리 USB, 실제 RTSP 복구, 모델 정확도, 외부 MCP 앱 3종의 실연결, Windows는 미검증이다. 이전 서버에서 관찰한 외부 OpenCode 메모리 워커의 401은 이 저장소 검증 결과에 합산하지 않았다.

## 2. OpenCode에 전달할 공통 프롬프트

> 이 파일의 F01~F09를 사용자 동작 단위로 구현하라. 시작 전에 git status, HEAD, 변경할 심벌의 호출자와 테스트를 확인한다. 사용자가 편집한 파일과 추적되지 않은 start-ssh.sh를 그대로 보존한다. 이 보고서의 기준 커밋 이후 바뀐 부분은 재현부터 다시 하고 이미 고쳐진 기능은 중복 구현하지 않는다.
>
> 작업별로 아래 실패를 먼저 테스트로 남기고 실제 코드 경로를 고친 뒤 통과시켜라. 명령 자체를 대체하는 mock, 무조건 성공하는 대체 함수, 기존 실패를 허용하도록 약화한 assertion으로 완료 처리하지 않는다. mock은 하드웨어·외부 모델·시계·사용자 결정에 한정한다. 테스트에 임시 HOME, VLM_AGENTS_HOME, 루프백 가짜 서버, 테스트 전용 키를 쓴다. 외부 전송 금지, 원본 영상 미저장, 기존 DB 보존을 유지한다.
>
> F01의 CLI 진입을 먼저 복구하고 F02~03에서 실제 감시 결과와 세션을 연결한다. F04와 F05는 각각 웹과 TUI 회귀를 해결한다. F06의 승인 거부 테스트가 통과하기 전에는 모델 셸 도구를 활성화하지 않는다. F07 종료 검증 후 F08 설정과 F09 배포 확인을 마친다. 각 작업에 수정 파일, 이전 실패, 검증 명령과 결과, 남은 조건을 보고한다.

### 2.1 대상 파일 트리

`M`은 기존 파일 수정, `A`는 새 파일, `=`는 호출 계약을 확인하고 재사용할 파일이다. 아래 약어는 이후 절에 그대로 쓴다.

```text
llm-vlm-webcam/
├── vlm_agents.py                                              = 진입 시험
├── README.md                                                  M F09
├── package.json                                               = pretest 유지
├── packages/
│   ├── vlm-agents-cli/
│   │   ├── pyproject.toml                                    M F09
│   │   └── src/vlm_agents_cli/                                CLI
│   │       ├── app.py                                        M F01 F02 F03 F06 F07 F08
│   │       ├── tui.py                                        M F01 F05 F08
│   │       ├── camera.py                                     M F02
│   │       ├── commands.py                                   M F05
│   │       ├── command_palette.py                            M F05
│   │       ├── state.py                                      M F03
│   │       ├── tui_app.py                                    M F02 F03 F05 F06 F07
│   │       ├── theme.tcss                                    M F05 F07
│   │       ├── dialogs/
│   │       │   ├── __init__.py                               M F06
│   │       │   ├── reasoning_dialog.py                       = F05
│   │       │   ├── help_dialog.py                            M F05
│   │       │   ├── mcp_dialog.py                             M F01
│   │       │   ├── watch_dialog.py                           M F02
│   │       │   └── shell_permission_dialog.py                M F06
│   │       └── widgets/
│   │           ├── composer.py                               M F05
│   │           ├── chat_view.py                              M F05
│   │           ├── event_panel.py                            M F03
│   │           ├── watch_panel.py                            M F02
│   │           ├── status_bar.py                             M F03 F07
│   │           └── terminal_panel.py                         M F07
│   ├── vlm-agents-core/src/vlm_agents_core/                    CORE
│   │   ├── watch.py, lamp_watch.py                           M F02
│   │   ├── memory.py, session.py                             M F03
│   │   ├── mcp.py, event_tools.py                            M F01 F03
│   │   ├── bus.py, plugin.py                                 = 저장 후 이벤트
│   │   ├── tool.py, permission.py, shell_tools.py             M F06
│   │   ├── shell.py, terminal_pty.py                         M F07
│   │   └── config.py, provider.py                            M F08
│   ├── vlm-agents-schema/src/vlm_agents_schema/__init__.py    M 판정과 입력 검증
│   ├── vlm-agents-server/src/vlm_agents_server/handlers.py    M HTTP 시간 필터
│   └── vlm-agents-sdk/src/vlm_agents_sdk/__init__.py          M aclose
├── backend/src/
│   ├── web.ts                                                M F04
│   └── watch.ts                                              A 감지 전용 검증과 응답
├── frontend/src/
│   ├── camera.ts, main.tsx                                   M F04
│   └── watch.ts, style.css                                   M F04
├── third_party/opencode/PORTING.md                            M F09
└── tests/
    ├── test_watch_cli.py, test_mcp_stdio.py                   A F01
    ├── test_review_regressions.py                             A F02 F03
    ├── test_tui_detect.py, test_camera.py, test_cli.py         M F02
    ├── test_w04_lifecycle.py, test_lamp_watch.py              M F02
    ├── fixtures/watch_cases.json, test_w03_fixture.py         M F02 F04
    ├── watch.test.mjs, web.test.mjs                          M F04
    ├── browser-watch.mjs                                     A F04 가짜 서버 포함
    ├── test_command_routes.py                                A F05
    ├── test_reasoning_dialog.py, test_thinking.py             M F05
    ├── test_agent_tools.py                                   A F06
    ├── test_shell.py, test_shell_tui.py, test_terminal_pty.py M F07
    ├── test_w02_connect.py, test_launch.py                    M F08
    └── test_distribution.py                                  A F09
```

## F01 · 실제 실행 파일부터 복구

### F01-A. watch 서브커맨드

**재현** 루프백 서버의 /v1/models가 모델 fake와 lamp=true를 반환하게 하고, 임시 환경에서 `VLM_AGENTS_MODEL=fake`와 영상 경로를 지정했다. `vlm_agents.py watch --prompt demo --interval 3 --confirm 1 --json`은 종료 코드 1, stdout 공백, stderr에 `property 'rule' of 'App' object has no setter`를 출력했다. 요청 목록은 /v1/models 한 건이다.

**수정 순서**

1. `CLI/app.py:64–78`은 rule을 watch_rule에서 계산한다. `CLI/tui.py:141`의 `app.rule = rule.prompt`를 제거하고 이미 검증한 WatchRule 한 개를 전달한다. 문자열 setter를 다시 추가하지 않는다. `App.set_rule` 반환 뒤의 도달 불가 초기화 두 줄도 제거한다.
2. `_run_watch_cli`의 별도 session_id와 `_watch_ffmpeg` 직접 호출을 제거한다. TUI와 CLI가 같은 실행 함수 및 finally를 사용하게 한다. 실행을 시작할 때 App.session_id를 소유 ID로 고정하고 run_id를 한 번 생성한다. CLI는 실제 job 종료를 기다리고 예외를 종료 코드로 매핑한다.
3. `App._notice`는 사람이 읽는 출력, `on_event(record)` 또는 기존 Bus의 event.recorded는 저장 성공 통지로 분리한다. JSON 모드의 사람이 읽는 로그는 stderr에만 쓴다. EOF 메시지와 벨 문자도 stdout에 섞이지 않게 한다.
4. 각 JSONL 행에 v, type, at, run_id, session_id를 붙인다. started는 시작당 1회, record는 커밋된 행마다 1회, error는 운영 오류 때, stopped는 시작된 실행의 finally에서 1회다. 오류 전에 시작되지 않았다면 허위 started를 만들지 않는다.
5. 정상 EOF·도움말은 0, 잘못된 인자나 설정은 2, 입력·연결·DB 오류는 1, Ctrl+C는 130이다. 현재 watch와 mcp 모두 --help가 2로 종료됐다. argparse의 정상 SystemExit(0)을 2로 바꾸는 처리부터 지운다.

```json
{"v":1,"type":"event.recorded","at":"2026-12-27T00:00:03Z","run_id":"run-a","session_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","event_id":1,"label":"demo","reason":"test","severity":"warning","source":"lamp"}
```

**test_watch_cli.py**에서 tempdir에 아래 영상을 생성하고 ThreadingHTTPServer를 포트 0에 연다. /models, /lamp/frame, /lamp/ask, /lamp/end 순서를 기록한다. ask는 항상 유효한 yes와 test 근거를 반환한다. 실제 subprocess의 stdin은 DEVNULL로 닫고 최대 20초 안에 회수한다.

```bash
ffmpeg -nostdin -v error -f lavfi -i color=black:s=448x336:r=4:d=4 -c:v mpeg4 input.mp4
```

`--confirm 1 --severity warning`이면 첫 yes에서 이벤트가 한 번 발생한다. 모든 stdout 행을 json.loads로 읽고 DB의 id·session_id·severity와 대조한다. 정상 종료 때 end는 해당 전송 세션에 한 번이다. 시간 간격 검증은 실시간 부하에 따라 흔들리지 않도록 F02 가짜 시계 테스트에 둔다.

### F01-B. MCP stdio

**재현** `CLI/tui.py::run`은 `_run_mcp(sys.argv[1:])`를 호출한다. _run_mcp의 parser에는 옵션만 있다. 올바른 32자리 세션과 --all-sessions 각각에서 `unrecognized arguments: mcp`로 종료 2가 발생했다.

- 두 하위 명령에 공통으로 `sys.argv[2:]`만 넘긴다. 자식 함수에는 이미 잘린 목록이 도착한다. `parse_args(argv)`만 호출하고 `argv or sys.argv[...]`로 빈 목록을 치환하지 않는다. watch도 이 계약에 맞춰 내부 [2:]를 제거한다.
- argparse에서 필수 상호배타 그룹을 유지한다. --session이 빈 문자열이면 오류 2로 거부한다. 현재 조건 `if args.session`과 `args.session if args.session else None`은 첫 오류를 고친 직후 빈 문자열이 전체 조회가 될 수 있다. 명시적인 --all-sessions에서만 None을 전달한다.
- `CORE/mcp.py`에서 params·arguments의 타입을 검증한다. 누락된 arguments와 빈 배열·false·잘못된 객체를 구별한다. 정상 notification에는 응답하지 않고 잘못된 요청은 id와 오류 코드를 보존한다. 지원하지 않는 프로토콜 버전에는 지원 버전 협상 경로를 시험한다.
- `dialogs/mcp_dialog.py`의 ‘세션을 지정하지 않으면 전체 원장’ 안내와 하드코딩 목록을 제거한다. EVENT_TOOLS와 현재 소유 ID로 실행 예시를 만든다. 도구가 등록된 상태와 외부 클라이언트 연결 여부를 구분한다.

**test_mcp_stdio.py**에서 A/B가 섞인 임시 DB로 실제 CLI를 열고 initialize → notifications/initialized → tools/list → tools/call → EOF를 보낸다. 정상 응답 3개, A 요청에 B 행 0건, --all-sessions에서 둘 다 확인, 빈 ID·누락·중복 옵션은 2다. 유효한 인자 시험을 먼저 통과시켜 모든 경우가 같은 argparse 오류로 끝나지 않게 한다.

## F02 · 감시 루프, 카메라, 판정 일치

**재현** App.set_rule로 간격 30초, 확인 3회, warning을 설정했다. 가짜 LAMP가 단조 시각 100·105의 두 프레임에 모두 yes를 반환했다. watcher.rule.confirm은 2, DB는 1건이었다. 계약대로라면 검사는 100에서 한 번만 수행하고 DB는 0건이어야 한다. 소유 세션에 저장하는 수정은 정상이다.

### F02-A. 규칙 전달 경로

| 위치 | 현 구현 | 지시 |
|---|---|---|
| CLI/dialogs/watch_dialog.py | 문구 필드 Enter만 제출. 숫자 오류 때 닫힘. 잘못된 심각도는 info로 바뀜 | 간격, 문구, confirm, cooldown, severity를 현재값으로 채운다. 저장·시험·시작을 구분하고 오류 필드에 초점을 유지한다. |
| CLI/tui_app.py:224–240 | _apply_rule은 문구만 유지. _apply_detect는 간격 누락 | 두 콜백이 동일한 검증 함수를 사용한다. 이미 감시 중이면 규칙 변경 전에 거부한다. 예외를 UI에 표시하고 앱을 유지한다. |
| CLI/app.py:365–382 | 전달된 규칙에서 다시 confirm=2로 구성. 주기는 함수 기본값 5 | 별도 confirm·interval_sec 인자를 없애고 실행 시작 때 고정한 WatchRule을 그대로 넘긴다. tests/test_cli.py:71의 테스트 전용 override도 제거한다. |
| CLI/app.py:384–420 | chat 3초 하드코딩. JSON 오류 때 continue | 동일한 주기 계산과 공통 판정 처리. 7장 중 [0,2,4,6] 선택 유지. 유효하지 않은 응답도 unknown으로 상태 머신에 입력한다. |
| CORE/lamp_watch.py:41–56 | time.time을 쿨다운에 사용, 요청 전 시각 기록, bool 반환 | 응답을 받은 직후 단조 시각과 UTC를 따로 얻는다. process_verdict의 EventRecord 또는 None을 호출자에게 돌려준다. |
| CLI/widgets/watch_panel.py, state.py, tui_app.py:124 | 패널 기본값 2회·60초 | 실제 rule과 machine.hits를 표시한다. 간격·심각도·최근 검사·유효하지 않은 판정 횟수도 확인 가능하게 한다. |

`App.start_watch`는 disabled 규칙을 거부하고 입력·모델·기능 지원을 시작 전에 검증한다. `/detect`와 `/watch` 양쪽 모두 같은 준비 검사를 사용한다. 모델에 보낼 질문은 최신 프레임 또는 최신 사진 기준으로 통일하고 과거에만 보이던 물체가 계속 발화하지 않게 한다. 화면에 보이는 글자는 관찰 대상이다. 응답의 state와 근거를 검증하고 빈 긍정 근거·잘못된 JSON은 unknown으로 처리한다. 파싱 실패와 네트워크 에러는 구분한다.

```python
# 각 경로가 공유할 스케줄의 핵심. now는 단조 시각이다.
if last_check is not None and now - last_check < rule.interval_sec:
    continue
last_check = now
# 성공적으로 수신한 새로운 프레임에서 한 번만 검사한다.
```

**경계 시험** 첫 시각 0도 허용한다. `[0, 5, 29, 30, 59, 60, 61]`의 프레임과 interval=30, confirm=3, 지속 yes에서 ask는 0·30·60, 발화는 60 한 번이다. confirm=2이고 yes → 불량 JSON → yes면 발화 0회다. 이때 이전 active와 마지막 발화 시각을 지우지 않는다. `tests/test_tui_detect.py`는 start_watch 전체를 fake_start로 대체하므로 별도로 F2 → 실제 시작 → 가짜 입력 → 모델 → DB → 패널까지 검사한다.

### F02-B. 수명과 입력

1. `CLI/app.py:293–363`에서 command의 watcher 존재 검사와 job 검사를 하나로 합친다. 현재 stop이 job을 None으로 만든 뒤 await하고 나중에 self.watcher를 읽는다. 그동안 새 작업을 만들면 새 세션을 닫을 수 있다. 실행 task의 finally에서 자신이 소유한 입력과 전송 세션만 닫도록 한다. 완료 전까지 job 참조를 유지하고 중지 재호출은 같은 정리를 기다린다.
2. EOF, 취소, 인증 오류, FFmpeg 비정상 종료, RTSP 재연결 때 열린 전송 세션의 end를 각 한 번 시도한다. EOF 뒤 이전 watcher가 남아 /connect를 막지 않아야 한다. close가 실패해도 task·하위 프로세스·HTTP·DB 정리를 계속한다. 로그에 실제로 일어나지 않는 자동 폴백을 약속하지 않는다.
3. `CLI/camera.py`에 공통 argv와 프레임 읽기·회수를 모은다. 현재 `_watch_ffmpeg`는 파일 여부를 직접 검사해 /dev/videoN 문자 장치를 거부하며 시험 경로는 이름 접두어만 분류한다. Linux에서는 정확한 videoN, 실제 문자 장치, 접근 권한 확인 후 V4L2를 지정한다. 파일 -re, RTSP TCP, 오디오 제외, 448×336 패딩을 유지한다. 잘못된 소스는 FFmpeg 실행 전에 거부한다.
4. 실시간 입력은 읽기 task와 최신 프레임 1개를 분리한다. 폐기 횟수·마지막 프레임 경과를 표시하고 종료 및 오류 통지는 덮어쓰지 않는다. 파일 재생은 순차 처리한다. 재연결에서 소유 ID와 active·쿨다운을 유지하고 전송 ID, 미확정 hits, 이전 프레임 버퍼만 교체한다. `reset()`이 active까지 지운다는 점에 주의한다.
5. 401/403은 인증 안내 후 종료한다. 409는 점유와 진행 중 가능성을 표시하고 다른 세션을 해제하지 않는다. 재시도 가능한 전송 오류만 상한을 둔다. 긴 요청 도중 /stop을 누르면 추가 이벤트와 프레임 전송이 없어야 한다.

**시험** `test_w04_lifecycle.py`에 이전 end를 Event로 지연시키고 그 사이 start를 호출한다. 새 시작이 거부되고 이전 end가 해제된 뒤 정상 재시작하는지 확인한다. `test_camera.py`에는 실제 장치 없는 모의 V4L2, 잘못된 장치, EOF와 timeout 구분, 자식 회수, 취소 중 재연결 시험을 추가한다.

## F03 · 세션마다 보이는 기록과 성능

**재현** B에 고유한 라벨을 한 건 저장한 뒤 A에서 /events를 실행하면 B 라벨이 표시됐다. 반면 /agent의 가짜 모델이 get_timeline을 호출했을 때 두 번째 요청에는 B 라벨이 없었다. 이 개선을 유지하면서 화면과 명령에 동일한 범위를 적용한다.

- `CLI/app.py:116–118`에서 `self.ledger.query(session_id=self.session_id, limit=10)`을 사용한다. `CLI/state.py::format_event_rows`는 session_id를 필수 키워드 인자로 받고 limit=20을 SQL에 넘긴다. `widgets/event_panel.py::refresh_from`과 `tui_app.py::_refresh`도 현재 ID를 전달한다. SQL에서 필터를 적용한 후 LIMIT이 수행돼야 한다.
- `tui_app.py:102–125`의 0.1초 len(query())와 0.5초 전체 조회·clear를 제거한다. `CORE/memory.py`에 이미 추가된 count(session_id)와 인덱스를 사용한다. 화면 진입·세션 변경·저장 완료 때만 갱신한다. 외부 프로세스 기록까지 반영하려면 sqlite data_version 또는 세션 최신 ID를 낮은 빈도로 확인한다. 타이머는 상태 표시만 바꾼다.
- `_apply_session`은 긴 응답이 끝나기 전에 대화 ID를 바꾸지 못하게 한다. `App.command:272–276`에서 시작한 대화 ID를 지역 변수로 고정해 읽기와 저장에 동일하게 사용한다. 세션 변경 시 이전 transcript·상세 근거·작업 목록이 새 화면에 보이지 않게 한다. /clear는 해당 대화만 비운다.
- `CORE/event_tools.py`는 이미 UTC 변환과 추가 키 거부를 제공한다. 검색·타임라인에 limit 기본 20, 실제 정수 1..100을 스키마와 핸들러에 함께 적용한다. `CORE/memory.py`의 LIKE 패턴에서 %, _, escape 문자를 리터럴로 처리한다. 빈 세션이 전체 조회로 해석되지 않게 한다. 기존 시간대 오프셋이 있는 행은 문자열 비교와 실제 시각이 다를 수 있어 동일 순간의 서로 다른 오프셋을 테스트한다. `SERVER/handlers.py::events`의 from/to도 같은 유효성 규칙을 사용한다.
- 저장 commit 이후에만 EventRecord.id를 기준으로 event.recorded를 전달한다. 구독자 예외가 저장을 재실행하지 않게 한다. 기존 CORE/bus.py와 plugin.py를 사용하고 외부 알림은 별도 설정이 있을 때만 전송한다.

**시험** A와 B에 같은 라벨, 다른 근거를 넣고 A보다 최신인 B 행을 30건 이상 추가한다. A 기록이 전역 LIMIT에 밀리지 않아야 한다. /events, 사이드바, 상태 수, /agent, MCP, HTTP 각각의 예상 수와 근거를 확인한다. SQL 호출을 기록해 변경 없는 상태바 10틱 동안 전체 행 조회 0회인지 검사한다.

## F04 · 웹 감시 재시작과 잘못된 긍정 방지

### 재현 절차

1. 깨끗한 사본에서 npm ci와 npm test를 실행한다. 루프백 모델 스텁과 `NODE_ENV=test`인 Express를 각각 포트 0에서 시작한다. 테스트 전용 RADIANCE_API_KEY_FILE을 만들고 브라우저 URL 필드에 스텁 주소를 넣는다. 시스템 키 파일은 읽지 않는다.
2. Chrome을 Playwright의 가상 미디어 장치 및 자동 권한 허용 옵션으로 연다. 빈 키로 연결하면 실제 POST /api는 400이었다. 같은 스텁에서 임시 키를 명시하면 연결됐다.
3. lamp=true, chat=true, fps=5로 응답한다. 검사 3초, 확인 2회, 조건 demo로 감시한다. 세 번의 ask에 차례로 유효 yes, 잘못된 JSON, 유효 yes를 반환한다. 약 10초 뒤 이벤트가 한 건 생겼다. 기대값은 0건이다.
4. 감시 중 카메라 종료 → 다시 시작을 누른다. 약 3.7초 동안 새 frame은 18회, 새 check는 0회였다. 버튼은 ‘감시 중지’였고 이전 피드도 남았다. 이 수치는 재현 당시 관측값이며 CI에서 정확히 18회를 요구하지 않는다.

### 파일별 수정

| 파일 | 결함 | 수정과 합격 기준 |
|---|---|---|
| frontend/src/camera.ts::api, backend/src/web.ts:38–45 | 브라우저는 빈 key 문자열을 보낸다. 서버의 optional 정규식은 빈 문자열을 거부한다. | 로컬 기본 키 사용 시 빈 필드 자체를 생략한다. 로컬 자동 키 전달 대상은 신뢰한 모델 주소로 제한한다. SSH ticket, 고정 목적지와 원격 키 필수 규칙을 유지한다. |
| backend/src/web.ts:58,145 이후, 신규 backend/src/watch.ts | check는 일반 질문 검증만 하고 원문 answer를 되돌린다. | 1..500자 단일 행, 접두어 포함 상한 검증, 최근 장면 기준, max_tokens=256 유지. check 전용 응답을 아래 타입으로 반환한다. |
| frontend/src/camera.ts:198–244 | frame/check에 AbortSignal이 없다. 형식 오류를 return으로 건너뛰고 catch가 인증 오류도 무시한다. | 카메라 종료와 감시만 중지를 별도로 취소한다. invalid도 unknown으로 observe한다. HTTP 오류·사용자 취소·판정 불가를 구분한다. |
| frontend/src/main.tsx::stop/start/toggleWatch | 새 Camera 인스턴스에 규칙이 없지만 React watching은 true로 남는다. | 종료 즉시 watching=false, 새 세션에서 이전 피드 초기화, 재시작 후 명시적으로 감시 시작. 연결 해제 시 규칙도 초기화한다. |
| frontend/src/main.tsx, style.css | 기본 warning, confirm 1..3, cooldown 조절 없음 | 기본 info, confirm 1..5, interval 3..60, cooldown 0..600. 최근 성공 검사, 오류 사유, 마지막 프레임 경과를 표시한다. |

```typescript
type CheckResult = {
  verdict: { state: "yes" | "no" | "unknown"; summary: string }
  invalid: boolean
}
```

- 감시 전용 판정에서 빈 긍정 근거는 무효다. 정상 unknown과 파싱 실패를 invalid로 구분한다. 요약은 제어문자 없는 한 줄, 최대 180자다. 일반 채팅과 이중 언어 답변은 기존 응답 형식을 유지한다.
- frame 완료 후 pending, stopped, 감시 세대, 새 프레임 번호를 다시 확인한다. 질문 대기 중이면 check를 앞세우지 않는다. 사용자 질문 뒤 새 프레임이 와야 다시 검사한다. 감시 중지로 진행 중 check만 취소하고 일반 ask를 살린다. end에는 이미 취소된 신호를 넘기지 않는다.
- 오류 발생 시 재시작 전까지 무조건 ‘자동 감시 중’만 표시하지 않는다. 인증 실패는 감시가 중지됐다는 안내와 원인, 점유는 별도 오류를 표시한다. 장치 소실 시 다른 장치를 자동 선택하지 말고 devicechange 리스너를 정리한다. 미리보기 시험 중에는 외부 frame/chat/check 0회다.
- `tests/watch.test.mjs`의 첫 테스트는 이름에 ‘rejects … empty positive’라고 쓰고 실제로는 빈 근거의 state가 yes인지 확인한다. 올바른 결과로 수정한다. 현재 cases 배열은 fixture를 복사해 bad를 미리 unknown으로 바꿨다. `tests/test_w03_fixture.py`도 bad를 직접 Verdict로 만든다. 두 테스트 모두 같은 JSON 파일을 읽고 bad를 실제 파서에 넣는다. 숫자 단위만 Python 초, TypeScript ms로 변환한다.
- `tests/browser-watch.mjs`에 위 재현을 자동화한다. 실서버가 필요한 기존 browser.mjs는 분리한다. 시간 기반 sleep에만 기대지 말고 검사 응답 횟수와 새 세대의 첫 프레임을 기다린다. 새 세션은 ‘감시 시작’ 버튼, 이벤트 0개, 명시 시작 뒤 새 check 발생까지 확인한다.


## F05 · 추론 팝업은 유지하고 명령 경로를 통합

**통과한 기능** Textual 80×24에서 `/reasinging`, `/reasoning`, `/thinking`을 직접 입력하면 모두 ReasoningDialog가 열린다. 기본 low에서 Down 두 번 후 Enter로 high가 적용됐다. `/help reasoning`은 HelpDialog로 연결됐다. 사용자가 요청한 철자 `/reasinging`을 없애지 마라.

**재현한 회귀** Ctrl+O → m 한 글자, 또는 검색창에 ‘추론’ 입력 시 `textual._node_list.DuplicateIds`가 발생했다. `CLI/command_palette.py:22–26`에서 view.clear()의 제거 완료 전에 cmd-0 ID를 재사용한다. 검색어 Enter는 검색 문자열을 그대로 dismiss하므로, 예외만 고치면 한국어 검색어가 일반 대화로 넘어갈 수 있다.

### F05-A. 팔레트와 도움말

1. `CommandPalette`는 항목을 한 번 생성하고 matching_commands 결과에 따라 표시를 제어하거나, 비동기 핸들러에서 `await view.clear()` 후 결과를 한 번에 mount한다. 한 가지 방식만 택한다. 중복되는 index 기반 ID 재생성을 피한다. 사용자가 빠르게 입력해도 마지막 검색의 결과만 남긴다.
2. 선택한 실제 ListItem을 CommandSpec에 매핑한다. 검색어 Enter는 현재 선택 또는 첫 일치 항목을 사용한다. 결과가 없으면 어떤 명령도 실행하지 않는다. 정확한 슬래시 명령에 인자가 있는 경우만 원문 인자를 유지한다. 필수 인자가 빠지면 Composer로 보내 입력을 받는다.
3. `tui_app.py:127–149,189–218`의 직접 입력과 on_pick을 `dispatch_line` 하나로 연결한다. 직접 셸 모드는 명령 파서 전에 명확히 구분한다. `_run_command`와 `_run_line`에서 서로 다른 notice, busy, 오류 처리를 하지 않는다. 긴 대화는 Textual worker가 맡고 /stop·/cancel·/kill·종료는 큐를 우회한다.
4. `commands.py`에는 실제 구현한 /shell, /jobs, /output, /kill, /terminal과 !·F3 안내가 빠졌다. 반대로 등록된 /cancel에는 처리기가 없다. 지원 경로를 표로 관리하고 `completion_words()`를 `tui.py::_legacy_main`에서 사용한다. HELP를 정규식으로 다시 읽지 않는다. `/help reasoning`에는 여섯 단계와 예시, 적용 범위를 표시한다.
5. `widgets/composer.py`는 빈 입력에서 직접 누른 !만 셸 모드로 전환한다. 공백만 있는 입력과 붙여넣기도 구분한다. 현재 Esc는 내용이 비었을 때만 작동한다. 내용이 있을 때 Esc로 실행 없이 나가도록 하고 같은 submit 안의 이중 clear를 제거한다. 셸 문자열을 자동으로 다음 대화의 본문에 넣지 않는다.
6. `widgets/chat_view.py`는 RichLog에 외부 텍스트를 마크업 포함 문자열로 합치지 않는다. Rich Text에 접두어 스타일만 적용한다. 현재 stream_chunk는 버퍼에만 누적되고 flush에서 한꺼번에 출력된다. 실제로 보이는 임시 답변 영역을 갱신하고 완료·실패·취소를 구분한다. 백그라운드 self.out은 화면을 깨지 않도록 UI 수명 동안 유효한 notice로 연결한다.

| 입력 | 기대 결과 |
|---|---|
| 팔레트에서 추론, /reasinging, /thinking | 세 경우 모두 팝업 한 번, 모델 호출 0회 |
| /reasoning high 또는 /thinking high | 팝업 없이 적용, 진행 중 턴은 기존 값 유지 |
| /model ID, /detect 조건 | 인자를 잃지 않고 즉시 해당 경로로 전달 |
| /model, /rule, /detect, /sessions, /mcp | 모달이 필요한 경우 직접 입력과 팔레트 동작 일치 |
| /help, F1, /help /reasinging | 동일한 도움말과 검색 결과. Enter로 위험 동작을 수행하지 않음 |
| /stop, /cancel, /kill ID | 감시, 대화, 지정한 셸 작업을 각각 독립적으로 중지 |
| /quit, /exit, Ctrl+Q | 동일한 자원 정리 후 종료 |

### F05-B. 추론 설정 일관성

`CORE/config.py`가 병합한 최종값도 parse_reasoning으로 검증한다. 현재 모달은 잘못된 값을 low로 보이게 할 수 있지만 App에는 잘못된 값이 남을 수 있다. `App.set_reasoning` 한 곳에서만 변경하고 모달과 직접 입력이 같은 함수를 사용한다. `/agent` 시작 시 reasoning_effort, model, owner_session_id를 함께 고정한다. 채팅·/image·/agent에는 전달하고 감시 검사와 로컬 셸에는 넣지 않는다. `none`은 명시적 값으로 보존한다.

**시험** `test_command_routes.py`에서 Ctrl+O 검색 → 한글·영문·지우기·연속 입력 → Enter → Esc → 재진입을 80×24와 140×40에서 반복한다. 테스트 중 백그라운드 예외도 실패로 간주한다. `test_thinking.py`는 MockTransport에서 요청 body를 확인한다. `test_reasoning_dialog.py`는 Esc 이후 초점과 상태바를 확인한다. 긴 응답을 Event로 지연시키고 그 사이 /stop이 완료되는지도 확인한다.

## F06 · 승인 경계를 완성한 뒤 모델 셸을 연결

**현재 도달 범위** /agent의 실제 tools는 search_events, get_timeline, get_identity_history 세 개였다. `register_shell_tools`, `ShellPermissionDialog`, `TerminalPanel`은 소스에서 정의만 있고 앱 호출자가 없다. 현재 모델이 무승인으로 PC를 조작하고 있다는 뜻은 아니다. 아래는 직접 호출한 라이브러리에서 확인한 잠재 결함이다.

| 시험 | 관측 | 기대 |
|---|---|---|
| gate가 없는 ToolRegistry에 write=True인 가짜 기록 함수 등록 후 직접 call | 콜백 실행 1회 | 명시적 승인이 없으면 0회 |
| 가짜 모델이 깨진 JSON인 `{`를 arguments로 전달 | 빈 객체로 바뀌어 콜백 실행 | 유효성 오류, 실행 0회 |
| PermissionGate("ask").confirm에 "no" 문자열을 반환하는 콜백 제공 | True | False |
| ShellPermissionDialog만 단독으로 띄움 | 최초 초점 shell-perm-cmd | 거부 버튼. Esc와 닫기도 거부 |

### 구현 순서

1. `CORE/tool.py`에 등록된 도구의 실제 인자 검증을 붙인다. definitions에 schema를 넣는 것만으로는 Python 실행을 보호하지 못한다. tool_calls 배열, 함수 이름, 중복 없는 id, JSON 객체, 필수값·추가 키·타입·한도를 검사한다. 깨진 인자를 {}로 치환하지 않는다. 총 단계 수와 총 호출 수를 별도로 제한한다. 예상된 실패는 짧은 오류 코드로 변환하고 예외 원문을 모델에 전달하지 않는다.
2. `ToolRegistry.call`을 유일한 실행 지점으로 삼는다. 현재 run_tool_loop의 gate.check와 registry의 선택적 gate.check가 분리돼 있다. 하나의 정책으로 검증 → 요청 확정 → 승인 → 동일 요청 실행을 보장한다. 등록 정보에 접근하려고 외부에서 registry._tools를 읽지 않는다. 승인 UI를 제공하지 않는 호출은 쓰기를 기본 거부한다.
3. `CORE/permission.py`의 `bool(await prompt(...))`를 제거한다. UI에서 받은 명시적인 True만 이번 한 번 승인으로 인정한다. deny는 UI를 띄우지 않고 거부, ask는 승인 전 실행 0회다. 취소가 상위 작업을 정상 중단하도록 CancelledError를 삼키지 않는다.
4. `CLI/dialogs/shell_permission_dialog.py`에 정규화한 실행 위치, 실행 주체, 명령 전체, 작업 모드, 제한 시간과 결과 전송 대상을 표시한다. 거부 버튼을 기본 초점으로 둔다. 명령과 결과 공유는 각각 확인한다. 키 입력이나 마우스 실수로 연속 요청이 자동 승인되지 않게 한다. 대화상자 종료·세션 변경·승인 UI 부재 시 실행 0회다.
5. `CORE/shell_tools.py`의 background=bool(…) 강제 변환을 제거한다. timeout, cursor, limit은 bool이 아닌 정수, background는 실제 bool, command는 비어 있지 않은 문자열이다. 상대 workdir은 현재 등록된 기준 cwd에 결합하고 실제 경로를 확인한다. 경로 변경 및 외부 폴더 접근에는 승인 화면을 갱신한다. cwd 지정은 파일 접근을 격리하지 않는다.
6. 테스트 통과 후 `CLI/app.py:143–181`의 /agent에만 register_shell_tools를 연결한다. 셸 실행과 중단은 쓰기 승인, 출력과 명령 원문 공유는 별도 공개 결정이다. 모델이 임의 세션 ID를 넘길 수 없게 한다. shell_list는 원문 대신 승인된 요약을 기본으로 한다. 일반 대화·이미지·감시·MCP에는 셸을 넣지 않는다. UI 없이 모델이 명령을 제안하면 안전하게 거부한다.
7. `CORE/shell.py`와 PTY 자식 환경은 필요한 실행 변수만 명시적으로 전달한다. 부모의 API 키·알림 토큰·SSH 에이전트 자격 정보를 자동 상속하지 않는다. 로컬 사용자 권한의 셸은 여전히 파일과 네트워크에 접근할 수 있음을 화면에 표시한다. 임시 가짜 키로 환경 제외를 확인한다.

**신규 tests/test_agent_tools.py**는 현재 PORTING.md에서 두 번 참조하지만 존재하지 않는다. 가짜 모델 → 도구 목록 검사 → 무해한 임시 디렉터리 명령 제안 → 거부·승인 각각 실제 호출 수 확인 → 공유 거부 시 후속 요청에 결과 0바이트 → 승인 시 같은 tool_call_id로 제한된 결과 전송을 시험한다. 기존 event tools의 세션 격리와 읽기만 허용한 모드도 유지한다.

## F07 · 셸 작업 및 PTY

### F07-A. 비대화형 작업

**재현** background=True, timeout=30ms인 0.5초 대기 작업이 160ms 뒤에도 running이었다. ‘한글’ 6바이트 출력을 4바이트 경계에서 읽어 이어 붙였더니 ‘한���’가 됐다. 현재 `test_timeout_background_transition`은 이름과 달리 전경 작업이 timeout으로 종료되어야 한다고 검증한다. 2차 지시서의 일반 모드 목표와 정반대다.

- `CORE/shell.py:70–129`에서 프로세스 생성·출력 수집·대기 정책을 분리한다. 현재 _collect는 stdout EOF를 먼저 기다리므로 시간 제한이 늦게 시작된다. 타이머는 시작 시점부터 동작해야 한다. 일반 모델 전경 대기는 기본 120초·최대 600초, 기한 경과 시 같은 ID로 background로 전환한다. 명시적 background=true와 timeout 조합은 기한에 중단한다. 사용자 직접 명령은 별도 실행 주체로 구분한다. timeout=0의 의미를 정하고 테스트와 도움말도 맞춘다.
- 종료와 수집이 동시에 발생해도 상태와 완료 이벤트는 한 번만 확정한다. 소유 프로세스 그룹 종료, 제한 시간 후 필요 시 강제 종료, wait, reader task 회수, 종료 코드·signal 갱신을 보장한다. PID를 외부 도구 인자로 받지 않는다. 종료된 그룹 리더와 남아 있는 자식이 다른 경우도 시험한다.
- `ShellInfo._buffer`는 무제한으로 늘고 output 호출 때 전체를 복사한다. 출력 보관 상한 및 완료 작업 정리 정책을 두고 초과분은 계속 읽어 파이프가 막히지 않게 한다. 미리보기와 다음 cursor, 전체 크기, 잘림 여부를 반환한다. 현재 생성만 하고 사용하지 않는 증분 디코더를 실제로 사용한다. UTF-8 문자가 페이지 경계에 걸리면 다음 페이지에 온전하게 전달한다. limit이 한 문자보다 작을 때도 무한 반복하지 않게 정책을 명시한다.
- 청크별로 뒤늦게 적용하는 정규식은 경계를 가로지른 비밀값을 놓친다. 모델 공유 전과 표시 전에 제어문자·ANSI/OSC와 민감값을 처리한다. 결과 원본을 로그나 DB에 남기지 않는다. /jobs의 명령 원문과 /output의 첫 페이지 반복도 고친다.
- `CLI/app.py:182–225`와 `tui_app.py:151–165`가 중복 생성하는 경로를 App 소유 ShellManager 하나로 합친다. 시작 즉시 job ID를 표시하고 작업 중 /jobs·/kill·/output을 받을 수 있게 한다. TerminalPanel을 compose에 연결하고 긴 셸 출력이 입력창과 감시 알림을 덮지 않게 한다. TTY와 REPL 종료 시 모두 manager.aclose()를 호출한다.

### F07-B. 대화형 터미널

**재현** 별도 /bin/sh 하위 PTY에 시험 코드로 0.45초 대기와 종료를 직접 전송했다. 함께 예약한 50ms 타이머가 약 457ms에 실행됐고, 자식에서 제어 터미널이 없어 job control이 꺼졌다는 경고가 나왔다. `test_terminal_pty.py`는 직접 write로 exit를 미리 넣고 종료 코드만 확인한다. F3에서 사용자가 실제로 입력하는 경로는 검증하지 않는다.

- `CLI/tui_app.py:258 이후`는 suspend → open → wait만 수행한다. 사용자의 stdin을 master에 쓰는 연결이 없다. `CORE/terminal_pty.py:59–70`은 async 함수에서 blocking os.read와 Popen.wait를 호출한다. F3와 /terminal을 동일한 핸들러로 연결하고, 지원하지 않는 비TTY 환경은 열기 전에 명시적으로 안내한다.
- 로컬 대화형 셸 하나만 필요하면 Textual suspend 동안 실제 제어 터미널을 상속하는 자식과 비동기 대기를 우선 검토한다. 별도 PTY를 유지한다면 자식의 제어 터미널 설정, 입력과 출력 양방향 전달, 비동기 fd 준비 감시, 부분 쓰기, 창 크기 변경을 모두 구현한다. 한 방향의 echo 시험만 통과시키지 않는다.
- 앱의 터미널 속성과 신호를 먼저 복구한 뒤 Textual이 다시 그리도록 정리 순서를 고친다. spawn 실패와 취소 시 master/slave를 모두 닫고 kill 이후 wait까지 한다. 입력 키와 대화형 화면은 모델에 보내지 않는다.
- `tests/test_terminal_pty.py`는 외부 PTY에서 실제 앱을 시작해 F3 진입, 입력 왕복, 크기 변경, exit 후 Composer 초점과 Ctrl+Q 종료를 확인한다. 별도 타이머가 자식 대기 완료 전에 실행되고 감시 이벤트가 보존돼야 한다. 테스트 전체에 외부 타임아웃을 걸어 실패 시 CI가 멈추지 않게 한다.


## F08 · 로컬 연결과 진단의 신뢰성

1. `CORE/provider.py:46–77`의 문자열 startswith 검사를 제거한다. 주소를 파싱해 scheme, 정규화된 hostname, 실효 포트와 API base path를 비교한다. 키가 있는 최초 연결은 내장 기본 주소 또는 명시한 RADIANCE_URL에만 자동 전송한다. 프로젝트 TOML에서 새 주소를 발견했을 때 승인 전에는 인증 헤더를 보내지 않는다. 최초 바인딩 후 다른 목적지로 재사용하지 않는다.
2. provider.connect가 새 url, ids, lamp, chat, fps, _bound를 저장한 뒤에야 명시 모델을 검사한다. 값을 임시 변수에서 전부 검증하고 최종 선택이 확정된 경우만 상태를 한 번에 갱신한다. 서버에 없는 모델, 잘못된 fps, 연결 실패 후 이전 모델과 새 서버 주소가 혼합되지 않게 한다. 미제공 chat 능력은 미확인으로 구분한다.
3. `CLI/tui.py`의 _legacy_main, _launch, _run_doctor_cli는 `app.command("/connect " + cfg.url)` 경로에서 cfg.model을 잃는다. watch는 model을 전달한다. 초기 접속 함수를 공유하고 /models 갱신은 같은 서버의 정상 선택을 유지한다. `App.doctor`는 _source를 조회하지만 Config에 해당 출처가 없다. 실제 적용된 환경·파일·기본값 출처만 표시한다.
4. `CLI/app.py:88–103`에서 카메라 원문 대신 입력 종류, 설정 여부, 디코드 시험 가능 여부를 보여준다. `camera.py::test_one_frame` 오류도 원본 src를 출력하지 않는다. 단순 SELECT 성공은 읽기 가능으로만 표현한다. doctor 진입에 영구 대화 세션이 생성되지 않도록 분리하고, 연결 실패를 조용히 무시한 뒤 정상 코드 0으로 끝내지 않는다. 임시 DB와 가짜 주소로 진단한다.
5. `tests/test_w02_connect.py`에는 MockTransport로 미승인 목적지에서 송신 0회, 동일 목적지의 명시 모델 선택, 잘못된 모델 후 상태 불변을 넣는다. `test_launch.py`에는 TTY·REPL·doctor·watch에서 선택 결과 일치, 진단 로그에 가짜 비밀값·RTSP 사용자명·경로 없음, doctor 전후 sessions 행 수 불변을 추가한다.

## F09 · 설치 산출물과 완료 증거

### F09-A. wheel 리소스 오류와 확인한 수정안

`uv sync --frozen --all-packages`, `npm ci` 및 npm test는 깨끗한 사본에서 성공했다. 기존 개발 환경에서는 CSS 파일이 보인다. 하지만 CLI의 일반 wheel에는 `vlm_agents_cli/theme.tcss`가 없다. wheel을 풀어서 해당 패키지를 우선 import하고 실제 VlmAgentsApp.run_test를 실행하면 `textual.css.errors.StylesheetError: unable to read CSS file`이 발생했다.

**검증한 최소 수정** 아래 내용을 `packages/vlm-agents-cli/pyproject.toml`에 추가한다. 임시 소스 사본에서만 이 변경을 적용한 뒤 wheel을 새로 빌드하고 같은 시험을 반복했다. 파일 포함과 최초 초점 input을 확인했다. 현재 작업 트리의 설정은 변경하지 않았다.

```toml
[tool.setuptools.package-data]
vlm_agents_cli = ["theme.tcss"]
```

`tests/test_distribution.py`는 빌드된 wheel의 zip 멤버, entry point, 실제 설치 경로에서의 CSS_PATH 존재와 TUI mount를 검증한다. editable 소스가 먼저 import되어 거짓 양성이 나오지 않도록 모듈 경로도 확인한다. 테스트마다 인터넷 설치를 하지 말고 빌드 검증 단계에서 산출물을 입력으로 준다. third_party/opencode/LICENSE와 배포 고지의 포함 위치는 별도로 검증한다.

### F09-B. 문서와 운영 정리

- `third_party/opencode/PORTING.md`는 현재 없는 tests/test_agent_tools.py를 두 행에서 참조한다. 실제 테스트 함수와 결과를 연결하고 파일만 있는 도구·미연결 승인창·미검증 플랫폼을 완료 행과 구분한다. OpenCode v2.6.6에 대한 2차 지시서의 범위를 유지하되 실제 버전과 비교한 기능만 동등하다고 기록한다.
- `README.md`에서 CLI 실행 예시, MCP의 필수 범위, 추론 3개 이름, F2·F3, /help, 셸 실행과 결과 공유의 차이, JSONL 종료 코드, 감시와 대화 중지의 차이를 갱신한다. `<32자리 세션>`처럼 셸에서 리다이렉션으로 읽히는 예시는 실제 형식의 가상 ID로 바꾼다. 웹 이벤트는 현재 탭 메모리, 터미널은 로컬 SQLite라는 보관 차이를 명시한다.
- `CORE/memory.py`, `CORE/session.py`에 close, SDK의 MuseClient에 aclose를 제공한다. CLI 진입점은 감시·셸·HTTP·SQLite 중 하나가 실패해도 나머지를 정리한다. 테스트는 addCleanup, addAsyncCleanup 또는 finally를 적용한다. 경고 필터로 SQLite ResourceWarning을 숨기지 않는다.
- `.gitignore`의 `docs/` 때문에 1·2차 문서가 현재 HEAD의 git archive에 없다. 이번 보고서는 루트에 두었다. 기존 문서도 배포할 경우 필요한 파일만 추적하도록 하고 사용자 문서 전체를 무더기로 추가하지 않는다. `start-ssh.sh`도 현재 추적되지 않으므로 README의 SSH 진입을 배포본에서 검증한다. 기존 스크립트와 사용자 설정을 일괄 수정하지 않는다.

## 3. 워커 최종 검수 절차

### 실행 순서

아래에서 기본 회귀는 현재도 실행 가능하다. F01~F09 신규 검증 파일은 해당 작업의 구현 결과에 포함해야 한다. uv sync와 npm ci는 새 임시 체크아웃에서 실행한다. 기존 작업 디렉터리를 초기화하지 않는다. 실제 키나 운영 DB를 요구하는 기본 테스트가 있으면 가짜 의존성을 주입한다.

```bash
uv sync --frozen --all-packages
npm ci
.venv/bin/python -m unittest discover -s tests
npm test
uv build --wheel --package vlm-agents-cli
git diff --check
```

```bash
# 신규 회귀 모듈을 추가한 다음 실행한다.
.venv/bin/python -m unittest tests.test_watch_cli tests.test_mcp_stdio
.venv/bin/python -m unittest tests.test_review_regressions tests.test_tui_detect
.venv/bin/python -m unittest tests.test_command_routes tests.test_reasoning_dialog
.venv/bin/python -m unittest tests.test_agent_tools tests.test_shell tests.test_shell_tui tests.test_terminal_pty
.venv/bin/python -m unittest tests.test_distribution
node tests/browser-watch.mjs
```

깨끗한 사본에 변경분이 포함됐는지 먼저 확인한다. git archive HEAD는 커밋되지 않은 수정과 새 테스트를 포함하지 않는다. 패키지 테스트를 실행하기 전에 이번 변경을 담은 작업 사본에서 wheel을 생성한다. 기존 npm 웹 테스트가 8765를 사용하므로 서비스가 있는 환경에서는 우선 동적 포트 방식을 적용한다.

### 통과 기준표

| 검수 번호 | 이전 결과 | 최종 통과 조건 |
|---|---|---|
| A01 | CLI watch 종료 1 | 정상 0, 모든 줄 JSON, 기록 1건, DB·MCP·JSONL ID 일치 |
| A02 | 유효 MCP 옵션도 종료 2 | 세션 지정 성공, 전체는 명시 시에만, 누락·빈 값 거부, 도움말 0 |
| A03 | 3회 설정에 2회 발화 | F2·/detect·CLI 모두 실제 규칙대로 동작, 검사 간격과 등급 일치 |
| A04 | /events 타 세션 노출 | 명령·패널·카운트·모델·HTTP·MCP가 같은 세션을 표시 |
| A05 | 웹 yes/bad/yes에 1건 | 0건, unknown 진단 증가, 다음 유효 yes와 새 연속 관찰 가능 |
| A06 | 웹 재시작 후 허위 감시 표시 | 새 세션은 꺼짐 표시, 피드 초기화, 명시 시작 후 검사 재개 |
| A07 | 빈 키 로컬 400 | 신뢰한 로컬 설정에서 키 파일 사용 성공, 원격·SSH 검증 유지 |
| A08 | Ctrl+O 검색 DuplicateIds | 한글·영문 검색, 취소, 재검색, 팝업 경로 통과. 검색어 외부 전송 0회 |
| A09 | 직접 write와 불량 JSON 콜백 실행 | 거부·취소·검증 오류는 0회, 승인한 요청만 1회, 결과 공개 동의 분리 |
| A10 | background timeout 무시와 한글 손상 | 시간 제한·작업 ID·상태 전이·UTF-8·메모리 상한·종료 회수 통과 |
| A11 | 50ms 타이머가 자식 종료까지 지연 | PTY 사용 중에도 독립 타이머와 감시 진행, 키 입력 왕복 및 복원 확인 |
| A12 | wheel CSS 로딩 실패 | 일반 설치 후 프로젝트 바깥에서 TUI mount와 input 초점 확인 |

**최종 보고 양식** 작업 번호별로 변경한 파일과 심벌, 실패 테스트 이름, 수정 전 관측값, 수정 후 관측값, 실행 환경, 미검증 항목을 적는다. 가짜 모델 시험은 실제 인식 정확도와 분리한다. 실물 장비 시험은 장치명·입력 종류·측정 시간·실제 검사 주기·발생에서 기록까지의 지연·누락과 중복을 기록한다. 운영 DB 삭제, 키 재발급, 외부 서비스 재시작을 회귀 검증의 전제로 삼지 않는다.
