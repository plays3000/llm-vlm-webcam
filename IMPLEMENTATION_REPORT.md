# OPENCODE_PERFORMANCE_PROMPT_2026-12-31 구현 보고서

## 수행 완료

### P0 병렬 수정 1-7
- 검증 완료, 커밋 `b1381bf..46e895d`
- 포터블 런처 `bin/vlm-agents`, `vlm-agents` 추가
- `requirements.txt` 추가 및 자동 설치 폴백

### 4.1 요청 도중 세션 전환 소유권 고정
- `app.py command` 시작 시 `owner_id`, `model_at_start`, `effort_at_start` 고정
- `_stream` 시 고정 모델/effort 전달
- `session.py`에 `append_turn` 원자적 커밋 추가
- 검증: `ledger/callback 1 1`, 메시지가 원본 세션에 기록

### 4.2 DB·알림 연결 및 Verdict.parse 정규화
- `Verdict.parse` 입력 타입 확인, 코드펜스 제거, JSON 파싱, state 검증, summary 제어문자 정규화
- 빈 근거·초과 길이·손상 JSON·잘못된 state 실패 처리
- 웹 `backend/src/watch.ts`와 정규화 순서 일치
- `LampWatcher.check` 반환 타입 `EventRecord | None` 로 변경, `app.py` `_publish_event` 통합
- `run_watch`에서 `ledger.query(limit=1)` 재조회 제거
- MCP `--all-sessions` 검증 수정, `tui.py`에서 세션 없을 때 `session_id=None` 허용

검증 증거:
```
empty summary expected fail got fail PASS
summary whitespace expected fail got fail PASS
control chars only expected fail got fail PASS
state invalid expected fail got fail PASS
summary too long expected fail got fail PASS
bad json expected fail got fail PASS
code fence expected ok got ok PASS
non string input expected fail got fail PASS
ledger/callback 1 1
```

## 미완료

- 4.3 실제 감시 경로와 카메라: FFmpeg 인자 검증, `asyncio.Queue` 프레임 드롭, `watch_dialog` 검증
- 5.1 TUI 비동기 워커, 첫 조각 즉시 표시, 취소 경로
- 5.2 입력 분기 `_dispatch_input`, 명령 팔레트 Enter 처리
- 6.1 세션 저장 예산, 인덱스 `idx_messages_session_id_id`, 요약
- 6.2 Provider 스트리밍 파서, SSE 중복 payload 통합
- 7.1 `workspace_tools.py` 구현, 도구 권한 단일화
- 8.1 셸 승인 분리, 시간 제한, PTY 양방향
- 9.1 `tui.py` __main__ 진입점 검수
- 9.2 `run --format json` CLI 포맷 검증
- 10.1 `benchmarks/compare.py` 실제 측정 구현, OpenCode 비교 결과 미측정
- 11.3 최종 통합 테스트 스위트

## 벤치마크
`benchmarks/compare.py`는 플레이스홀더 상태이며 실측 모델·서버·승인 환경 미구성으로 OpenCode 비교 결과가 측정되지 않음.

데이터 보존 및 기존 기능 유지 확인됨.