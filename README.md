# llm-vlm-webcam

노트북 웹캠과 Radiance를 연결하는 TypeScript 앱이다. Node.js 22.12 이상을 사용한다. 이 워크스테이션에서는 Node.js 24로 검증했다.

- `frontend/src`는 React와 Vite로 카메라 미리보기, 모델 선택, 실시간 지표, 질의응답을 제공한다.
- `backend/src/web.ts`는 노트북의 Express 서버다. React 빌드를 제공하고 API 요청을 중계한다.
- Z840에서는 Radiance가 일반 API와 LAMP를 8000번 포트에서 직접 처리한다. `backend/src/lamp.ts`는 독립 실행형 LAMP 엔진을 위한 이전 방식이다.

## SSH로 접속하기

Z840에서 통합 Radiance를 먼저 실행한다. Z840의 이 프로젝트에 Node.js와 빌드가 준비되어 있으면 노트북에 앱을 설치할 필요가 없다. 노트북 로컬 터미널에서 다음 명령을 실행한다.

```bash
ssh -tt -o ExitOnForwardFailure=yes -L 127.0.0.1:8766:127.0.0.1:8766 hector-server@100.126.249.120 'cd ~/src/llm-vlm-webcam && ./start-ssh.sh'
```

터미널에 출력된 #session= 부분을 포함한 전체 주소를 노트북 브라우저에서 열고 **연결**을 누른다. 새로고침했다면 같은 링크를 다시 연다. 링크는 실행 중인 세션에 접근할 수 있으므로 공유하지 않는다. 웹캠을 종료한 후 터미널에서 Ctrl+C로 종료한다.

SSH 모드의 Express는 Z840의 127.0.0.1:8766에서만 수신한다. 서버의 기본 키 파일 또는 RADIANCE_API_KEY_FILE을 읽어 Z840의 127.0.0.1:8000/v1로만 전송한다. 연결 해제 버튼은 웹앱의 연결 상태를 초기화한다. 임시 링크는 Express 종료 시 만료된다.

## 노트북에 직접 설치해서 실행

노트북에서 Tailscale 연결을 확인하고 로컬 터미널에 다음 명령을 입력한다. 기존 자료를 덮어쓰지 않도록 빈 폴더에서 압축을 푼다.

```bash
scp hector-server@100.126.249.120:llm-vlm-webcam.tar.gz .
tar -xzf llm-vlm-webcam.tar.gz
cd llm-vlm-webcam
npm ci --omit=dev
npm start
```

[웹캠 화면](http://127.0.0.1:8765)을 열고 서버 URL과 API 키를 입력해 **연결**을 누른다. 서버 계정의 `~/.radiance-api-key` 파일에 있는 값만 입력한다. 키는 브라우저 메모리와 요청에만 사용한다. 비밀번호 저장은 브라우저에서 거절한다. 신뢰하는 서버에만 키를 입력한다.

서버 URL은 `http://100.126.249.120:8000/v1`이다. 연결하면 오른쪽 위에서 분석 방식을 선택한다. 카메라를 종료한 뒤 다른 방식으로 전환할 수 있다.

| 분석 방식 | 동작 |
|---|---|
| LAMP · 영상 기억 | 기본 초당 2장을 서버로 보내 이전 장면까지 질문한다. |
| 일반 API · 현재 장면 | 질문할 때마다 현재 화면 한 장만 보낸다. |

**카메라 시작** 후 권한을 허용한다. 구간 수가 표시되면 물건을 보여 준 다음 치우고 이전 장면을 질문한다. 질문 처리 중에는 추가 전송을 보류한다. 실제 처리율은 네트워크와 모델 속도에 따라 달라진다. 소리는 전송하지 않는다.

**화면 지우기**는 대화 표시만 지운다. **종료**는 카메라를 끄고 진행 중인 작업이 끝나면 LAMP 기억을 해제한다. 연결이 끊기면 마지막 처리 후 약 120초가 지나 영상 기억이 해제된다. 일반 요청용 모델은 계속 열린다. **연결 해제**로 키와 대화를 지운다. 노트북의 서버는 Ctrl+C로 종료한다.

## Z840에서 통합 API 실행

```bash
cd ~/src/radiance-2.11.0
./start-muse.sh
```

Radiance는 RAD_LAMP=ON으로 빌드해야 한다. `yaml/radiance-muse-glimmer-pi-agent-iq8r.yaml`의 lamp 아래 enabled와 http가 true여야 한다. 서버 로딩이 끝나면 /v1/models 응답에 lamp와 chat이 모두 true로 표시된다. 키는 서버의 RADIANCE_API_KEY_FILE로 지정하거나 기본 파일을 쓴다. 통합 서버와 함께 `npm run api`를 실행하지 않는다.

노트북에서는 Tailscale이 실제로 연결되어 있는지 확인한다. VPN 대신 SSH 터널을 사용한다면 `ssh -N -L 8000:127.0.0.1:8000 hector-server@100.126.249.120`을 실행하고 웹 앱에 `http://127.0.0.1:8000/v1`을 입력한다.

## 개발과 검증

```bash
npm ci
npm run build
npm test
npm start
# 다른 터미널에서 React 개발 서버 실행
npm run dev
```

Vite 개발 주소는 http://127.0.0.1:5174 이다. /api는 8765로 전달된다. 테스트는 8765가 비어 있을 때 실행한다. 브라우저 통합 검사는 Chrome과 실행 중인 웹 앱, 루프백 통합 API에 연결해 `npm run test:browser`로 실행한다. 가상 카메라로 잘못된 키, 두 모드의 카메라 시작, 질문, 종료, 키 초기화를 검사한다.

## 긴 답변

LAMP는 서버의 남은 문맥과 KV 공간 안에서 모델이 종료할 때까지 답변한다. 앱의 **한국어와 러시아어로 답변**은 기본으로 켜져 있다. 한 언어가 누락되면 한 번 더 요청하므로 응답이 늦어질 수 있다. 종료 버튼은 대기 중인 답변과 카메라를 중단한다.

통합 서버가 준비되고 8766 포트가 비어 있을 때 Z840에서 `node tests/long-answer.mjs`로 Chrome 가상 카메라와 SSH용 웹 서버를 이용한 검사를 실행한다.

## vlm-agents (터미널 에이전트)

```bash
uv sync --all-packages
uv tool install --editable packages/vlm-agents-cli --with-editable packages/vlm-agents-core \
  --with-editable packages/vlm-agents-schema --with-editable packages/vlm-agents-protocol \
  --with-editable packages/vlm-agents-server --with-editable packages/vlm-agents-sdk \
  --with-editable packages/vlm-agents-plugin
vlm-agents                 # 전체 화면 TUI (TTY) / REPL (비TTY)
vlm-agents --help          # 도움말
vlm-agents doctor          # 로컬 연결 진단 (영상 전송 없음)
vlm-agents watch --prompt "현관 안쪽에 사람이 보인다" --json
vlm-agents mcp --session abcd1234efgh5678ijkl9012mnop3456   # 읽기 전용 MCP (stdio)
```

CLI는 `vlm-agents-cli` wheel에 번들된 `theme.tcss`를 사용해 Textual UI 테마를 제공합니다. 배포 wheel은 CSS 파일을 포함합니다.

포트: 8000 모델 서버, 8765/8766 웹 프록시, 8767 별도 등록 API. 통합 서버와 구형 `npm run api`를 함께 켜지 않는다.
데이터는 `~/.local/share/vlm-agents` 아래 SQLite에만 저장한다 (타임스탬프와 텍스트만).
