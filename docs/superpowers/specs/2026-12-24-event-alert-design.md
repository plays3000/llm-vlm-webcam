# 이벤트 알림 기능 설계 (객체 추적 제외)

작성일: 2026-12-24
대상 저장소: `llm-vlm-webcam`, `radiance-2.11.0`
범위: 객체 추적은 다음 단계로 미룬다. 탐지 모델(YOLO 등) 설치도 하지 않는다. Muse Glimmer 1.5(VLM)만으로 이벤트를 감지하고 알리는 기능을 추가한다.

## 1. 목적과 비목표

### 목적

- 카메라를 켜 둔 상태에서 사용자가 질문하지 않아도, 미리 등록한 조건(예: "사람이 들어왔는가", "화면이 어두워졌는가", "특정 물체가 보이는가")이 충족되면 알림을 표시한다.
- 알림은 화면 표시(최소)부터 시작해, 이후 웹훅/외부 알림으로 확장할 수 있게 한다.
- VLM 호출을 매 프레임 하지 않고, 주기적 검사 + 연속 확인 + 쿨다운으로 오탐과 GPU 부하를 억제한다.

### 비목표 (이번 범위에서 제외)

- 객체 추적: 바운딩 박스, `track_id`, 궤적, ReID. 다음 단계로 미룬다.
- 탐지 전용 모델 설치: YOLO, Grounding DINO, Florence-2 등.
- 다중 카메라: Radiance LAMP는 전역 `lamp_session` 하나만 허용한다(`core/lamp/http.cpp:79-80`, `core/engine.cpp:1828-1829`).
- 얼굴 인식, 음성, 포즈 추정.
- Radiance C++ 코어 변경은 Phase 2 이후로 분리한다. Phase 1은 `llm-vlm-webcam`만으로 동작해야 한다.

## 2. 현황 분석 (근거)

### 2.1 llm-vlm-webcam

- `frontend/src/camera.ts`: `Camera` 클래스가 단일 비행(single-flight) 루프(`running`, `pending`, `tick()`)로 동작한다. LAMP 모드에서는 `fps`(기본 2) 간격으로 `frame`을 보내고, 질문이 오면 프레임보다 질문을 먼저 처리한다. `stop()`에서 `end`를 호출한다.
- `frontend/src/main.tsx`: 연결/카메라/질문 UI만 존재한다. 알림, 이벤트 목록, 폴링, WebSocket/SSE가 없다. 대화 기록은 React state에만 있고 영속 저장도 없다.
- `backend/src/web.ts`: `POST /api` 단일 엔드포인트가 `models`, `chat`, `frame`, `ask`, `end`를 discriminated union으로 검증한 뒤 Radiance로 중계한다. `chat`은 `temperature: 0`, `max_tokens: 768`, 비스트리밍이다. `ask`에는 별도 타임아웃이 없고(클라이언트 연결 종료 시에만 중단), 나머지는 240초 타임아웃을 쓴다. 서버 측 상태(세션 레지스트리, 스냅샷 저장, 큐)가 전혀 없다.
- `backend/src/http.ts`: `session`(32자리 16진수), `jpeg`(Base64, 최대 500,000자), `question`(1~1000자, CR/LF/NUL 금지) 검증과 공통 오류 처리를 담당한다.
- `backend/src/lamp.ts`: 독립 실행형 구 방식. 통합 Radiance 사용 시 실행하지 않는다. 이번 작업에서는 건드리지 않는다.

### 2.2 radiance-2.11.0 (LAMP)

- HTTP 경로: `/v1/lamp/frame`, `/v1/lamp/ask`, `/v1/lamp/end` (`core/server/server.cpp:187-190`, `core/engine_server.cpp:290-291`). `GET /v1/models`에 `lamp`, `chat`, `fps`를 추가한다(`core/server/front.cpp:1841-1845`).
- `core/lamp/http.cpp:parse_command`: 본문 512,000바이트 상한, 세션 검증, `frame`은 448×336 JPEG만, `ask`는 `max_tokens` 선택 지원. `handle_lamp`는 스케줄러 경계(`run_quiet`)에서 코루틴을 재개하는 동기식 처리이며, 답변 중(`packet.more`)에는 새 `frame`/`ask`를 `409 answer in progress`로 거부한다. 세션 소유자 불일치도 `409`다. 유휴 120초 후 세션이 해제된다.
- `core/lamp/stream.cpp:lamp_steps`: 프레임이면 `ingest()` 후 `report()`로 `stats`(`n`, `ms`, `fps`, `segments`, `visual`, `compression`, `merged`, `evicted`, `reuse`, `kv_bytes`, `sim`)를 반환한다. 질문이면 `query()`를 수행한다. 프레임과 질문을 같은 코루틴에서 순차 처리한다.
- `core/lamp/inference.cpp:query`: 답변은 16토큰마다 `co_await`로 양보하며, 클라이언트 연결 종료(`packet->cancelled`) 시 중단된다. `max_tokens`를 주면 그 상한을 쓴다. 고정 지시문은 `core/lamp/config.h:10`의 기본값 `"Describe the video accurately."`이며 YAML `lamp.instruction`으로 바꿀 수 있다(`core/fleet/config.cpp:421-422`).
- `core/lamp/memory.h:Memory::push`: 프레임 간 코사인 유사도(`similarity`)를 계산하고, 임계값(`gate()`) 이상이면 구간을 병합한다. `sim` 통계와 `evicted`가 이미 반환되므로, 이 값들을 "장면 변화" 신호로 재사용할 수 있다.
- `scripts/lamp.py`의 `--events`는 8fps 표본에서 RGB 평균 절대 변화량이 18을 초과하면 추가 프레임을 통과시키는 단순 규칙이다. HTTP 경로에는 이 기능이 없다(`event-fps`는 입력 도구에 전달될 뿐이다).
- 현재 YAML `yaml/radiance-muse-glimmer-pi-agent-iq8r.yaml`은 `lamp.enabled: true`, `lamp.http: true`, `sample-fps: 2`, `max-segments: 120`, `tokens-per-segment: 50`, `max-visual-tokens: 6000`이다. `event-fps`는 설정되어 있지 않다.

### 2.3 핵심 제약

1. **LAMP 세션은 전역 하나뿐이다.** 브라우저의 프레임 루프와 별도 감시자가 같은 세션을 공유할 수 없다. `ask` 중에는 프레임도 막힌다.
2. **LAMP `ask`는 동기·비스트리밍이다.** 감시용으로 매번 `ask`를 호출하면 프레임 전송이 멈추고, 사용자의 질문과 경합한다.
3. **일반 `chat`은 별도 경로로 동작한다.** 스냅샷 한 장을 보내므로 LAMP 기억은 없지만, 프레임 루프와 독립적으로 호출할 수 있다. 감시 1차 수단으로 적합하다.
4. **프론트엔드 `Camera`는 단일 비행이다.** 감시 호출을 `tick()`에 끼워 넣으면 프레임 루프를 지연시킨다. 감시는 별도 타이머/컨트롤러로 분리해야 한다.
5. **Express는 무상태 프록시이다.** 감시 상태(마지막 스냅샷, 규칙, 확인 카운터, 쿨다운, 이벤트 기록)를 유지하려면 `web.ts`에 세션 레지스트리를 새로 도입해야 한다.

## 3. 접근 방식 비교

### A. 브라우저 폴링 (스파이크용)

브라우저가 주기적으로 현재 스냅샷을 `chat`으로 보내고, VLM이 반환한 JSON을 파싱해 알림을 표시한다.

- 장점: 코드 변경이 가장 적고, Radiance 변경이 전혀 필요 없다.
- 단점: 탭이 닫히면 감시가 멈추고, `Camera`의 단일 비행 루프와 경합을 피하려면 별도 타이머가 필요하다. 이벤트 기록이 브라우저 메모리에만 남는다.

### B. Express 프록시 감시자 (Phase 1 권장)

`web.ts`가 `frame` 수신 시 마지막 JPEG를 세션별로 보관하고, 주기적으로 `chat`으로 감시 검사를 수행한다. LAMP 세션과 무관하므로 프레임 루프를 막지 않는다.

- 장점: 감시 상태·쿨다운·이벤트 기록을 서버에서 관리할 수 있고, SSH 모드에서는 Z840의 Express가 감시자를 맡아 브라우저 탭을 닫아도(프레임이 끊기면 감시도 멈춤) 탭 전환 시에도 동작한다. Radiance C++ 변경이 필요 없다.
- 단점: `chat`은 현재 장면만 보므로 "이전에 있던 물체가 사라졌다" 같은 기억 기반 감지는 못 한다. `chat`과 LAMP가 같은 모델을 공유하므로 동시 부하가 생길 수 있어, 사용자 `ask` 중에는 감시를 일시 중단하는 정책이 필요하다.

### C. Radiance 네이티브 능동 감시 (Phase 2)

`core/lamp/`에 감시 등록·주기/변화 기반 자동 질의·이벤트 푸시를 추가한다.

- 장점: LAMP 기억을 그대로 활용해 "이전 장면 대비 변화"를 판단할 수 있고, `Memory::push`의 유사도(`sim`)와 구간 퇴출(`evicted`)을 트리거로 쓸 수 있다. 프레임 전송과 감시가 같은 세션 안에서 일관되게 동작한다.
- 단점: C++ 스케줄러/TP 경계와 코루틴 구조를 건드리므로 위험도가 높고, 재빌드와 `tests/lamp_http_test.py` 확장이 필요하다. 프레임과 감시를 분리하는 별도 코루틴/큐 설계가 필요하다.

**결정: Phase 0 스파이크(A)로 프롬프트/JSON 품질을 검증하고, Phase 1은 B로 구현한다. C는 Phase 2에서 별도 설계로 진행한다.**

## 4. Phase 0: 스파이크 (모델 변경 없음)

목적: Muse Glimmer 1.5가 감시 프롬프트에 대해 안정적인 JSON을 내는지 측정한다.

- 기존 `/api` `chat` 경로를 그대로 사용한다. 프롬프트는 감시 조건과 함께 다음 형식을 강제한다.
  - 출력 형식: `{"event": true|false, "label": "...", "severity": "info|warning|critical", "reason": "..."}`
  - `max_tokens`는 감시용으로 작게(128) 잡는다. 현재 `web.ts`는 `chat`에 고정 768을 보내므로, 스파이크에서는 프롬프트 자체로 출력을 짧게 제한한다.
- 측정 지표: 파싱 성공률, 정적 장면에서 오탐률, 실제 이벤트 발생 시 탐지 지연 시간, 응답 시간(`latency`) 분포.
- 통과 기준(예시): 파싱 성공률 95% 이상, 정적 장면 5분 동안 오탐 0건. 미달 시 프롬프트/형식 강제(시스템 지시, 예시 출력 포함)를 강화하거나, 감시 대상을 "명확한 이진 판정"으로 좁힌다.

## 5. Phase 1: Express 감시자 + UI 이벤트 피드 (권장 구현)

### 5.1 아키텍처

```text
브라우저 Camera (frame 루프, 기존 유지)
  │  POST /api  op=frame (기존)  ──► Express: 세션 레지스트리에 마지막 JPEG 보관
  │  POST /api  op=watch         ──► Express: 감시 규칙 등록/해제 (로컬 처리, upstream 미호출)
  │  POST /api  op=events        ──► Express: 이벤트 목록 조회 (로컬 처리)
  ▼
Express Watcher (backend/src/watch.ts)
  │  주기(기본 5초)마다 마지막 스냅샷으로 chat 검사
  │  연속 확인(기본 2회) + 쿨다운(기본 60초) 통과 시 이벤트 생성
  ▼
Radiance /v1/chat/completions (기존 경로, max_tokens 128)
  ▼
이벤트 피드(UI) + 선택적 웹훅
```

### 5.2 세부 코드 방향

#### `backend/src/web.ts`

- `operation` discriminated union에 로컬 전용 op를 추가한다: `watch`(규칙 등록/해제), `events`(목록 조회). 이 op는 `auth` 검증(SSH ticket 포함)을 통과한 뒤 **upstream으로 보내지 않고** 로컬 핸들러에서 처리한다. 현재 코드는 모든 op를 upstream으로 보내므로, `op.op === "watch" || op.op === "events"` 분기를 `remote` 구성 전에 넣는다.
- `frame` op 처리 시, upstream 응답 전에 `watchers.set(session, { lastJpeg, lastFrameAt })`로 마지막 JPEG를 보관한다. JPEG는 448×336 Base64이므로 세션당 1장만 유지한다.
- 사용자 `ask`/`chat`이 진행 중일 때 감시 검사를 보류한다. `web.ts`에 `inFlightAsks` 카운터를 두고, `ask` 핸들러의 `try/finally`로 증감시킨다. 감시자는 카운터가 0일 때만 검사한다.
- 감시자 상한: 세션당 1개, 전역 타이머는 `setInterval` 하나로 돌리고 각 세션의 `nextCheckAt`을 검사한다. `stop`/`end` 수신 시 해당 세션의 감시자를 정리한다.
- SSH 모드에서는 upstream이 고정(`http://127.0.0.1:8000/v1`)이므로 감시자도 같은 `fixed`와 서버 키를 쓴다. 로컬 모드에서는 등록된 URL/키를 세션별로 보관한다. 키를 메모리에만 두며 파일로 저장하지 않는다(기존 정책 유지).

#### `backend/src/watch.ts` (신규)

- `WatchRule`: `{ id, prompt, intervalSec, confirm, cooldownSec, severity, enabled }`.
- `WatchState`: `{ rule, consecutiveHits, lastFiredAt, lastCheckAt, nextCheckAt }`.
- `check()`: 마지막 JPEG로 `chat`을 호출한다. 응답 파싱은 `extractJson()`(첫 `{`부터 마지막 `}`까지 추출 후 `JSON.parse`) + zod 스키마 검증(`event: boolean`, `label: string`, `severity: enum`, `reason: string`)으로 한다. 파싱 실패는 오탐으로 치지 않고 `consecutiveHits`를 리셋하지 않은 채 건너뛴다(또는 1회 실패 시 리셋으로 시작해 측정한다).
- 판정 로직: `event === true`이면 `consecutiveHits++`, 아니면 0으로 리셋. `confirm`에 도달하고 쿨다운이 지났으면 이벤트를 생성하고 `lastFiredAt`을 갱신한다. 쿨다운 중에는 검사를 계속하되 이벤트를 만들지 않는다.
- `EventRecord`: `{ id, session, ruleId, label, severity, reason, detectedAt, frameAt, source: "chat", answer }`. 스냅샷 JPEG 자체는 저장하지 않고, 필요 시 `frameAt` 타임스탬프만 남긴다(프라이버시·용량 정책).
- 이벤트 기록은 Phase 1에서는 메모리 링 버퍼(세션당 최대 100건)로 한다. 영속 저장은 Phase 3으로 미룬다.
- 웹훅: `WatchRule.webhookUrl`이 있으면 이벤트 생성 시 `POST`로 JSON을 보낸다. URL 검증은 `web.ts`의 기존 SSRF 규칙(https 또는 로컬/Tailscale http, 사용자 정보/쿼리/해시 금지)을 재사용한다. 웹훅 실패는 이벤트 기록을 막지 않는다.

#### `frontend/src/camera.ts`

- LAMP 모드에서는 기존 프레임 루프가 그대로 마지막 JPEG를 Express에 보내므로, 감시를 위한 추가 캡처는 필요 없다.
- 일반 `chat` 모드에서는 프레임이 전송되지 않으므로, 감시를 켜면 `watchInterval` 타이머로 `snapshot()`을 캡처해 `op: "snapshot"`(로컬 전용, Express가 마지막 JPEG로 보관)로 보낸다. 이 op는 upstream을 타지 않는다.
- 감시 타이머는 `tick()`과 별도로 두고, `stop()`에서 정리한다. `api()` 호출에는 별도 `AbortController`를 쓴다(기존 `this.controller`와 분리).

#### `frontend/src/main.tsx`

- "이벤트 감시" 패널: 규칙 목록(프롬프트 입력, 간격, 확인 횟수, 심각도), 켜기/끄기, 저장(`op: "watch"`).
- 이벤트 피드: 최근 이벤트를 시간 역순으로 표시한다. 이벤트 발생 시 상단 배너와 `role="status"` 영역에 표시한다.
- 기존 `pending`/`canAsk` 로직은 건드리지 않는다. 감시와 사용자 질문은 독립 동작한다.
- `pagehide` 시 감시 규칙을 해제한다(`op: "watch"` with `enabled: false`).

#### `backend/src/http.ts`

- `watchRule` zod 스키마: `prompt`(1~500자, CR/LF/NUL 금지), `intervalSec`(3~60), `confirm`(1~5), `cooldownSec`(0~600), `severity` enum, `webhookUrl`(선택, URL 형식).
- `eventRecord` 응답 스키마는 `events` op 반환용으로 정의한다.

### 5.3 Phase 1 테스트

- 단위 테스트(`tests/watch.test.mjs`): 연속 확인, 쿨다운, 파싱 실패 처리, 웹훅 URL 검증.
- `tests/web.test.mjs` 확장: mock upstream으로 `watch` 등록 → `frame` 수신 → 감시 검사 → `events` 조회 흐름을 검증한다. upstream 호출 횟수와 `max_tokens`를 확인한다.
- `tests/browser.mjs` 확장: 가상 카메라로 감시 규칙을 켜고, 이벤트 피드가 표시되는지 확인한다(실제 모델 응답이 필요하므로, mock이 아닌 통합 검사로 분리한다).

## 6. Phase 2: Radiance 네이티브 능동 감시 (별도 설계)

Phase 1에서 프롬프트 품질과 오탐률이 검증된 뒤에만 착수한다.

### 6.1 변경 지점 (예상)

- `core/lamp/config.h`: `Options`에 `watch_interval`, `watch_prompt`, `watch_max_tokens`, `watch_confirm`, `watch_sim_threshold` 추가.
- `core/fleet/config.cpp:read_lamp`: 위 키 파싱과 범위 검증 추가. `event-fps`와 `sample-fps` 관계 검사는 기존 규칙을 따른다.
- `core/lamp/http.cpp:parse_command`: `/v1/lamp/watch` 파싱 추가(세션, 프롬프트, 간격, 확인 횟수, 쿨다운). `handle_lamp`에서 감시 등록/해제 처리.
- `core/server/server.cpp:187-190`: `/v1/lamp/watch`, `/v1/lamp/events` 경로 등록. `core/engine_server.cpp`의 `d.lamp` 디스패치는 기존 `handle_lamp`를 재사용한다.
- `core/lamp/session.h:Packet`: `watch` 필드(프롬프트, 확인 카운터, 쿨다운 만료 시각)와 `watch_result` 슬롯 추가.
- `core/lamp/stream.cpp:lamp_steps`: `ingest()` 후 `memory.similarity`가 임계값 미만이면(또는 `evicted`가 발생하면) 감시 질의를 예약한다. 감시 질의는 `packet.more`를 점유하지 않도록 별도 `watch` 코루틴/큐로 분리하는 설계가 필요하다. 프레임 패킷이 도착하면 오래된 대기 프레임을 버리는 방식(`scripts/lamp.py`의 큐 크기 2 패턴)을 참고한다.
- `core/lamp/inference.cpp:query`: 감시 질의는 `max_tokens`를 작게(예: 128) 고정하고, 응답을 JSON 스키마로 파싱해 `packet.result["watch"]`에 넣는다. 파싱 실패 시 이벤트를 만들지 않는다.
- 이벤트 전달: HTTP는 동기 응답만 지원하므로, 1차로 `GET /v1/lamp/events` 폴링 엔드포인트(세션별 링 버퍼)를 제공하고, Express가 이를 폴링해 UI로 중계한다. SSE/WebSocket은 `core/server/`의 청크드 응답 지원 여부를 먼저 확인한 뒤 결정한다.

### 6.2 Phase 2 테스트

- `tests/lamp_http_test.py`: 감시 등록, 변화 프레임 주입, 이벤트 발생 확인, 쿨다운 검증 추가.
- `ctest --test-dir build -R '^(mm_test|museglimmer_test|lamp_test|chatparse_test)$'`와 `python3 tests/lamp_input_test.py` 회귀 실행.
- `scripts/lamp_bench.py`로 프레임 처리 시간(`FRAME`의 `ms`)이 감시 도입 후 얼마나 증가하는지 측정한다.

## 7. Phase 3: 영속화와 외부 알림 (선택)

- 이벤트 기록을 JSONL 또는 SQLite(`node:sqlite` 사용 가능 여부를 먼저 확인)로 저장한다. 스냅샷은 저장하지 않는 정책을 기본으로 한다.
- 웹훅 외에 ntfy/Telegram 알림 채널을 추가한다. 채널별 토큰은 환경 변수로만 받는다.
- 다중 카메라는 `lamp_session` 전역 단일 소유 구조를 바꿔야 하므로 별도 대형 설계로 분리한다.

## 8. 기본값 (미결정 사항에 대한 기본 선택)

| 항목 | 기본값 | 이유 |
|---|---|---|
| 감시 간격 | 5초 | `chat` 호출 비용과 지연의 균형 |
| 연속 확인 | 2회 | 단일 프레임 오탐 억제 |
| 쿨다운 | 60초 | 알림 피로 방지 |
| 감시 `max_tokens` | 128 | JSON 응답만 받기 때문 |
| 감시 대상 모드 | LAMP 모드 우선 | 프레임 스트림이 이미 존재함 |
| 이벤트 저장 | 메모리 링 버퍼(세션당 100건) | Phase 1에서는 영속 저장 없이 검증 |

## 9. 구현 순서

1. Phase 0 스파이크: 감시 프롬프트와 JSON 파싱 성공률 측정.
2. Phase 1: `backend/src/watch.ts` + `web.ts` 로컬 op + `main.tsx` UI + 테스트.
3. Phase 1 검증: 정적 장면 5분 오탐 측정, 실제 이벤트 탐지 지연 측정.
4. Phase 2: Radiance C++ 감시 엔드포인트 설계·구현 (Phase 1 결과로 필요성 재확인).
5. Phase 3: 영속화·외부 알림 (필요 시).