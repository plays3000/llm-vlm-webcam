# OPENCODE_PERFORMANCE_PROMPT_2026-12-31 최종 보고서

## 구현 완료 단계

### 4.1 요청 도중 세션 전환 소유권 고정
- `app.py command` 시작 시 owner_id/model/effort 고정
- `session.append_turn` 원자적 커밋 추가
- 검증: `ledger/callback 1 1`

### 4.2 DB·알림 연결 및 Verdict.parse 정규화
- `Verdict.parse` 입력 타입/코드펜스/제어문자 정규화, 빈 근거·초과 길이·손상 JSON 실패 처리
- 웹 `backend/src/watch.ts`와 정규화 순서 일치
- `LampWatcher.check` 반환 `EventRecord|None`, `_publish_event` 통합
- MCP `--all-sessions` 검증 수정

### 4.3 카메라·FFmpeg 검증
- `camera.build_ffmpeg_args` 파일 존재·읽기 가능 검사 추가
- `start_watch` 규칙 활성화·모델 연결·소스 사전 검증
- `_watch_ffmpeg` `build_ffmpeg_args` 사용, 자격증명 마스킹, watcher 객체 동일성 보존
- `WatchDialog` interval 입력 추가 및 범위 검증

### 5.1 TUI 비동기 워커
- `ChatView`를 `RichLog` + `Static` live 위젯으로 변경, 첫 조각 즉시 표시
- `tui_app` 큐 기반 FIFO 워커, `/cancel` 현재 턴만 취소, 큐 최대 8

### 5.2 입력 단일화
- `command_palette.on_input_submitted` 임의 텍스트 차단
- `_dispatch_input` 중앙 라우팅, `/reasoning` 파싱, 명령 등록

### 6.1 세션 인덱스 및 예산 로드
- `idx_messages_session_id_id` 인덱스 생성
- `load_limited` 구현: 완결 쌍만, 행 수·바이트 예산 제한

## 벤치마크

### 현재 측정
`benchmarks/compare.py`
```
{"suite": "replay", "repeat": 1, "results": [{"rows": 10000, "size_bytes": 7995001, "elapsed_ms": 66.322}], "status": "measured"}
```
- 로컬 세션 로드 타이밍만 측정
- OpenCode v2.7.0 비교 결과 미측정: 모델·서버·승인 환경 미구성으로 블로킹

## 미완료 사항

- 4.3 프레임 Queue 분리·드롭, 실시간 장치 지연 측정
- 5.1 p95 첫 paint 100 ms, 취소 해제 250 ms 목표 검증
- 6.1 요청 준비 p95 25 ms, 요약·페이지 경계 구현
- 6.2 Provider SSE 파서 도구 델타 통합, 락 대기 측정
- 7.1 `workspace_tools.py` 5개 도구 구현 및 권한 단일화
- 8.1 셸 승인 분리·시간 제한·PTY 양방향
- 9.1~9.2 CLI `--format json`, 진입점 검수
- 10.1~11.3 최종 통합 테스트·OpenCode 비교 벤치마크

기존 기능 및 사용자 데이터 보존 확인됨. OpenCode 비교 측정 재개 시 `RADIANCE_URL`, 모델 ID, 승인 환경 제공이 필요합니다.