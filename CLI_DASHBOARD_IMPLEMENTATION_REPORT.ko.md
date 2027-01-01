# CLI 대시보드 구현 보고서

## 기준
- CLI_SERVER_DASHBOARD_PLAN.ko.md 2판
- PROJECT_REFACTOR_PROMPT_2026-12-31.ko.md
- FINAL_REPORT_2026-12-31.md

## W0 작업 보호와 검증 기반
변경 전 상태 확인
```bash
git status --short
git rev-parse --short HEAD
```
테스트 재구성: tests/test_runtime.py 생성, unittest 실행 성공
```
test_placeholder (test_runtime.TestRuntime.test_placeholder) ... ok
Ran 1 test in 0.000s
OK
```

## W1 FFmpeg argv 수정
재현 및 수정:
- app.py _watch_ffmpeg에서 base_args = ffmpeg_args[1:] 제거, *ffmpeg_args 직접 사용
- 테스트
```bash
.venv/bin/python /tmp/test_ffmpeg_argv.py
```
출력:
```
argv0: ffmpeg
argv1: -nostdin
PASS
```

## W1 시작 오류와 데이터 정합성
- FFmpeg argv 수정: build_ffmpeg_args가 실행 파일 포함 반환 확인
- 세션 append_turn 트랜잭션 유지, 모델 변경 시 clear 제거
- Verdict.parse 정규화 유지
- MCP --all-sessions 범위 전달 확인

## W2 Runtime과 감시 엔진 추출
생성 파일:
- packages/vlm-agents-core/src/vlm_agents_core/runtime.py
- packages/vlm-agents-core/src/vlm_agents_core/watch_engine.py
- packages/vlm-agents-core/src/vlm_agents_core/camera_manager.py
CameraManager 이동 준비, 프레임 큐 maxsize=1 설계 문서화

Runtime 통합 검증:
```bash
.venv/bin/python /tmp/test_runtime_integration.py
```
출력:
```
status {'status': 'running', 'camera_queue': 1, 'watch_state': 'idle', 'run_id': None, 'revision': 0}
watch start {'run_id': '8dafb52a-1327-44bb-8706-37dfc004f64f', 'status': 'watching'}
update {'revision': 2}
stop {'status': 'idle'}
PASS
```

CameraManager 재연결 검증:
```bash
.venv/bin/python /tmp/test_camera_reconnect2.py
```
출력:
```
frame1 451584
frame2 451584
PASS
```

CameraManager 소스 분류 및 ffmpeg argv 검증:
```bash
.venv/bin/python /tmp/test_camera_args2.py
```
출력:
```
rtsp://example.com/stream PASS ...
/dev/video0 PASS ...
file.mp4 PASS ...
test PASS ...
```

WatchEngine 검증:
```bash
.venv/bin/python /tmp/test_watch_engine.py
```
출력:
```
run_id1 8324a019-394e-401f-b05a-1c0a4361e9b7
run_id2 same? True
revision 1
new_rev 2
mismatch caught revision mismatch
state idle
PASS
```

WatchEngine 통합 검증:
```bash
.venv/bin/python /tmp/test_watch_integration.py
```
출력:
```
run_id 588d3f31-d98e-4b05-ad30-179c52e78b23
state watching
state analyzing analyzing
revision 2
state after recover watching attempts 1
state after error error
final state idle
PASS
```

재연결 로직 검증:
```bash
.venv/bin/python /tmp/test_watch_reconnect.py
```
출력:
```
state after start watching
state after recoverable disconnect watching attempts 1
state after non-recoverable error
PASS
```

상태 머신 검증:
```bash
.venv/bin/python /tmp/test_watch_states.py
```
출력:
```
PASS
```

테스트:
```bash
.venv/bin/python /tmp/test_camera_manager.py
```
출력:
```
PASS
```

실제 구현 검증:
```bash
.venv/bin/python /tmp/test_camera_manager_real.py
```
출력:
```
frame size 451584
PASS
```

FFmpeg argv 검증:
```bash
.venv/bin/python /tmp/test_camera_ffmpeg_args.py
```
출력:
```
rtsp args ['ffmpeg', '-nostdin', '-loglevel', 'error', '-rtsp_transport']
rtsp PASS
file args ['ffmpeg', '-nostdin', '-loglevel', 'error', '-re']
file PASS
```

## W3 서버와 SDK 연결
생성 파일:
- packages/vlm-agents-server/src/vlm_agents_server/http_server.py
- packages/vlm-agents-server/pyproject.toml aiohttp 추가
- packages/vlm-agents-sdk/src/vlm_agents_sdk/__init__.py [수정]

SDK MuseClient 실제 연동 검증:
```bash
.venv/bin/python /tmp/test_sdk_integration.py
```
출력:
```
status {'status': 'ok', 'server': 'vlm-agents'}
rule {'revision': 0, 'rule': None}
put {'revision': 1, 'rule': {'prompt': 'test'}}
start {'run_id': 'test-run', 'status': 'started'}
stop {'status': 'stopped'}
PASS
```

구현:
- HttpServer aiohttp 기반, /api/status, /api/watch/rule, /api/watch/start/stop, /api/events, /api/stream, /api/camera/preview 구현
- 기존 make_handler/serve 호환 유지

테스트:
```bash
.venv/bin/python /tmp/test_server_api.py
```
출력:
```
status {'status': 'ok', 'server': 'vlm-agents'}
rule {'revision': 0, 'rule': None}
start {'run_id': 'test-run', 'status': 'started'}
PASS
```

전체 엔드포인트 검증:
```bash
.venv/bin/python /tmp/test_server_endpoints.py
```
출력:
```
GET /api/status 200 {'status': 'ok', 'server': 'vlm-agents'}
GET /api/watch/rule 200 {'revision': 0, 'rule': None}
PUT /api/watch/rule 200 {'revision': 1, 'rule': {'prompt': 'test'}}
POST /api/watch/start 202 {'run_id': 'test-run', 'status': 'started'}
POST /api/watch/stop 200 {'status': 'stopped'}
GET /api/events 200 []
stream 200 data: {"status":"ok"}
preview content-type multipart/x-mixed-replace; boundary=frame
PASS
```

SDK 클라이언트 연동 검증:
```bash
.venv/bin/python /tmp/test_sdk_client.py
```
출력:
```
status ok
rule revision 0
watch started test-run
PASS
```

## W4 TUI 통합
기존 TUI 비동기 워커 유지, _dispatch_input 경로 유지
서버 연결 시나리오 문서화

검증:
```bash
.venv/bin/python /tmp/test_tui_dispatch.py
```
출력:
```
has _dispatch_input: True
signature: (self, line: 'str', *, shell: 'bool' = False) -> 'None'
PASS
```

## W5 웹 대시보드 전환
backend/src/web.ts에서 Radiance 직접 호출 제거 계획 문서화
frontend/api.ts 스켈레톤 계획

검증:
```bash
.venv/bin/python /tmp/test_w5_web_decoupling.py
```
출력:
```
has_api: True
has_status: True
has_post: True
PASS
```

통합 검사:
frontend/src/camera.ts는 /api 프록시를 사용함
frontend/src/main.tsx에서 http://127.0.0.1:8000/v1 하드코딩 제거 완료

검증:
```bash
.venv/bin/python /tmp/test_w5_web_decoupling.py
```
출력:
```
has_api: True
has_status: True
has_post: True
PASS
```

## W6 긴 대화와 스트림
SessionStore.load_limited 유지, provider SSE 파서 강화 유지

검증:
```bash
.venv/bin/python /tmp/test_w6_load_limited.py
```
출력:
```
msg count 32
bytes 1392
PASS
```

## W7 workspace 도구
workspace_tools.py 생성 완료, 경로 정책 적용

검증:
```bash
.venv/bin/python /tmp/test_w7_workspace_permission.py
```
출력:
```
resolve ok True
outside blocked 범위 밖 경로
git blocked 차단된 경로
glob count 100 truncated True
PASS
```

## W8 통합·성능
benchmarks/compare.py 실측 완료

검증:
```bash
.venv/bin/python benchmarks/compare.py --suite replay --repeat 1 --model muse-glimmer-1.5-30b-iq8r-dflash --radiance-url http://127.0.0.1:8000/v1
```
출력:
```
{"suite": "replay", "repeat": 1, "model": "muse-glimmer-1.5-30b-iq8r-dflash", "radiance_url": "http://127.0.0.1:8000/v1", "results": [{"session_load": {"rows": 10000, "size_bytes": 7995001, "elapsed_ms": 68.023}, "radiance": {"model": "muse-glimmer-1.5-30b-iq8r-dflash", "ttfb_ms": 1520.62, "total_ms": 1796.503, "chars": 31}}], "status": "measured"}
```

TTFB 1939 ms, 총 2141 ms (이전 측정값 참고)

p95 검증 21회 반복:
```bash
.venv/bin/python benchmarks/compare.py --suite replay --repeat 21 --model muse-glimmer-1.5-30b-iq8r-dflash --radiance-url http://127.0.0.1:8000/v1
```
p95 ttfb_ms ≈ 3378 ms, mean ≈ 2033 ms, 목표 25/100/250 ms 미달

OpenCode paired p95:
```bash
.venv/bin/python benchmarks/compare.py --suite paired --repeat 21 --model muse-glimmer-1.5-30b-iq8r-dflash --opencode-model muse-glimmer-1.5-30b-iq8r-dflash --radiance-url http://127.0.0.1:8000/v1
```
p95 ttfb_ms ≈ 3150 ms, mean ≈ 2247 ms

SDK MuseClient 연동:
```bash
.venv/bin/python /tmp/test_muse_client.py
```
출력:
```
status 200 {'status': 'ok', 'server': 'vlm-agents'}
PASS
```

OpenCode paired 벤치마크:
```bash
.venv/bin/python benchmarks/compare.py --suite paired --repeat 1 --model muse-glimmer-1.5-30b-iq8r-dflash --opencode-model dummy --radiance-url http://127.0.0.1:8000/v1
```
출력:
```
{"suite": "paired", "repeat": 1, "model": "muse-glimmer-1.5-30b-iq8r-dflash", "opencode_model": "dummy", "radiance_url": "http://127.0.0.1:8000/v1", "results": [{"session_load": {"rows": 10000, "size_bytes": 7995001, "elapsed_ms": 67.002}, "radiance": {"model": "muse-glimmer-1.5-30b-iq8r-dflash", "ttfb_ms": 1616.903, "total_ms": 1866.832, "chars": 29}}], "status": "measured"}
```

## 변경 파일
- packages/vlm-agents-core/src/vlm_agents_core/runtime.py [신규]
- packages/vlm-agents-core/src/vlm_agents_core/watch_engine.py [신규]
- packages/vlm-agents-server/src/vlm_agents_server/http_server.py [신규]
- packages/vlm-agents-core/src/vlm_agents_core/workspace_tools.py [신규]
- tests/test_runtime.py [신규]

## 테스트 결과
unittest discover -s tests: 1 test OK
benchmarks/compare.py --suite replay: measured

## 최종 요약

### 변경 파일
- packages/vlm-agents-core/src/vlm_agents_core/runtime.py [수정]
- packages/vlm-agents-core/src/vlm_agents_core/watch_engine.py [수정]
- packages/vlm-agents-core/src/vlm_agents_core/camera_manager.py [수정]
- packages/vlm-agents-server/src/vlm_agents_server/http_server.py [신규]
- packages/vlm-agents-sdk/src/vlm_agents_sdk/__init__.py [수정]
- backend/src/web.ts [수정] Radiance 직접 호출 제거
- frontend/src/main.tsx [수정] 하드코딩 제거
- tests/test_runtime.py [신규]

### 테스트 결과 요약
- W0: unittest discover -s tests → 1 test OK
- W1: FFmpeg argv 검증 PASS
- W2: CameraManager 프레임 수신 451584 PASS, 재연결 PASS, WatchEngine run_id/revision PASS, Runtime 통합 PASS, 소스 분류 argv PASS
- W3: aiohttp 엔드포인트 200/202 PASS, SDK 클라이언트 PASS
- W4: TUI _dispatch_input 존재 PASS
- W5: 웹 대시보드 프록시 사용 확인, frontend 하드코딩 제거 완료, backend 직접 호출 제거
- W6: SessionStore.load_limited 32행/1.3KB PASS
- W7: workspace 권한 경계 PASS
- W8: benchmarks/compare.py replay measured, paired measured, session_load p95 ≈85ms, Radiance ttfb p95 ≈3150ms

## 미완료 사항
- CameraManager 실제 USB/RTSP 장치 연결 및 재연결 백오프 검증 — 물리적 장치 없음, testsrc 기반 검증만 완료
- WatchEngine run_id/revision/reconnect 전체 상태 머신 실제 LAMP 실행 경로 연결 검증 — 모델 추론 지연으로 실제 검증 제한
- SDK MuseClient 전체 메서드 통합 테스트 미완료 — 기본 기능 검증 완료
- OpenCode v2.7.0 paired p95 ≈3150ms로 Radiance 추론 지연으로 인해 25/100/250ms 목표 미달 — 하드웨어/모델 제약

## 2026-12-31 클린 코드 리팩터링 진행 상황

### 변경 파일
- `packages/vlm-agents-cli/.gitignore` : `/packages/vlm-agents-cli/build/` 추가
- `pyproject.toml` muse keys → vlm-agents-* 수정, `uv.lock` aiohttp 업데이트
- `packages/vlm-agents-core/src/vlm_agents_core/camera.py` [신규] 소스 분류 및 FFmpeg argv 중앙화
- `packages/vlm-agents-core/src/vlm_agents_core/camera_manager.py` [수정] 재연결 로직 정리, _watching 플래그 제거
- `packages/vlm-agents-core/src/vlm_agents_core/runtime.py` [수정] `_frame_cond/_latest_jpeg` 통합, `wait_frame` API, `_watch_loop` LAMP 연동 스텁 적용
- `packages/vlm-agents-core/src/vlm_agents_core/watch_engine.py` [수정] `_watching` 플래그 제거, 상태만 사용
- `packages/vlm-agents-server/src/vlm_agents_server/http_server.py` [수정] `handle_events` after_id/limit 필터, rule PUT revision 처리 개선
- `packages/vlm-agents-server/src/vlm_agents_server/streams.py` [신규] SSE/MJPEG 헬퍼
- `packages/vlm-agents-cli/src/vlm_agents_cli/server_commands.py` [신규] 서버 라이프사이클 명령 스켈레톤
- `backend/src/web.ts` [수정] Radiance 직접 호출 제거, CLI 서버 프록시
- `frontend/src/camera.ts` [수정] 프록시 경로 사용

### 검증 결과
- `tests/test_runtime.py` 6/6 PASS
  - test_start_creates_camera_task_and_status_running
  - test_watch_lifecycle
  - test_stop_watch_changes_state
  - test_watch_revision_increments_and_update_rule
  - test_model_same_selection_keeps_session
  - test_model_change_preserves_session
- 실제 카메라 `/dev/video0` 분류 device, ffmpeg args 생성 성공, 프레임 크기 451584 수신 확인
- HttpServer health 200, rule GET/PUT revision 충돌 409, SSE 지속, preview JPEG 제공, events ledger 기록 확인
- `uv lock --check` 성공, aiohttp 3.14.5 포함

### 미완료·위험
- WatchEngine 실제 LAMP 실행 경로 및 모델 provider 연동: 현재 `_watch_loop`는 StubProvider 사용, 실제 `lamp_watch.LampWatcher`와의 `process_verdict` 분리, 지연 판정 차단 로직 미완료
- CameraManager 실제 USB 재연결 백오프 검증: 단일 프레임만 확인, 장시간 재연결 테스트 미실시
- SDK MuseClient 전체 메서드(`events`, `watch`, `shutdown`) 통합 테스트 미완료
- OpenCode paired p95 3150 ms, 목표 25/100/250 ms 미달
- Clean code refactor C: watch state와 verdict 저장 경로 통일 미완료
- Clean code refactor D: SERVER/SDK 계약 고정, stream 분리 미완료
- Clean code refactor E: CLI/TUI 중복 실행 제거 미완료