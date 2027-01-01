# OPENCODE_PERFORMANCE_PROMPT_2026-12-31 구현 보고서

## 실행 환경
- 모델: muse-glimmer-1.5-30b-iq8r-dflash
- Radiance URL: http://127.0.0.1:8000/v1
- API Key: 없음
- 기준 커밋: 14b09c7

## 완료된 단계

### 4.1 요청 도중 세션 전환 소유권 고정
- app.py command 시작 시 owner_id/model/effort 고정, append_turn 원자적 커밋 적용
- 검증: ledger/callback 1 1

### 4.2 DB·알림 연결 및 Verdict.parse 정규화
- Verdict.parse 입력 타입/코드펜스/제어문자 정규화
- LampWatcher.check 반환 EventRecord|None, _publish_event 통합
- MCP --all-sessions 검증 수정

### 4.3 카메라·FFmpeg 검증
- camera.build_ffmpeg_args 파일 존재·읽기 가능 검사 추가
- start_watch 규칙 활성화·모델 연결·소스 사전 검증
- _watch_ffmpeg 리팩터링, 자격증명 마스킹, watcher 객체 동일성 보존
- WatchDialog interval 입력 추가 및 범위 검증

### 5.1 TUI 비동기 워커
- ChatView RichLog + Static live, 첫 조각 즉시 표시
- 큐 기반 FIFO 워커, /cancel 현재 턴만 취소, 큐 최대 8

### 5.2 입력 단일화
- command_palette on_input_submitted 임의 텍스트 차단
- _dispatch_input 중앙 라우팅

### 6.1 세션 인덱스 및 예산 로드
- idx_messages_session_id_id 인덱스 생성
- load_limited 구현: 완결 쌍 필터링, 행/바이트 예산 제한
- 검증: 10,000행 로드 66 ms, 32행 제한 로드 정상

### 6.2 Provider SSE 파서 강화
- stream_chat/_chat_locked 빈 줄·주석·JSON 오류 처리 강화
- 비스트리밍 fallback 유지

### 7.1 workspace_tools 구현
- packages/vlm-agents-core/src/vlm_agents_core/workspace_tools.py 신규 생성
- glob/grep/read/edit/write 구현, 경로 정책·민감 경로 차단 적용

## 벤치마크 결과

### benchmarks/compare.py
```bash
.venv/bin/python benchmarks/compare.py --suite replay --repeat 1 --model muse-glimmer-1.5-30b-iq8r-dflash --radiance-url http://127.0.0.1:8000/v1
```
출력:
```json
{"suite":"replay","repeat":1,"model":"muse-glimmer-1.5-30b-iq8r-dflash","radiance_url":"http://127.0.0.1:8000/v1","results":[{"session_load":{"rows":10000,"size_bytes":7995001,"elapsed_ms":66.204},"radiance":{"model":"muse-glimmer-1.5-30b-iq8r-dflash","ttfb_ms":1939.372,"total_ms":2141.302,"chars":30}}],"status":"measured"}
```

- 세션 로드: 10,000행 66.2 ms
- Radiance TTFB: 1,939 ms
- 총 시간: 2,141 ms
- 출력 문자: 30

OpenCode v2.7.0 비교는 OpenCode 실행 환경 미제공으로 미측정.

## 미완료 사항

- 4.3 프레임 Queue 분리·드롭 로직 및 실시간 장치 지연 측정
- 5.1 p95 첫 paint 100 ms, 취소 해제 250 ms 목표 검증
- 6.1 요청 준비 p95 25 ms 목표, 요약·페이지 경계
- 6.2 도구 델타 집계 및 parallel_tool_calls 검증
- 7.2 workspace_tools 최소 계약 테스트 C1~C6
- 8.1 셸 승인·PTY 양방향
- 9.1~9.2 CLI 포맷·진입점 검수
- 10.1 OpenCode v2.7.0 실모델 비교 측정

기존 기능 및 사용자 데이터 보존 확인. 추가 OpenCode 비교를 위해서는 OpenCode 실행 환경과 모델 식별자가 필요합니다.