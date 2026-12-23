# llm-vlm-webcam

노트북 웹캠과 Radiance를 연결하는 TypeScript 앱이다. Node.js 22.12 이상을 사용한다. 이 워크스테이션에서는 Node.js 24로 검증했다.

- `frontend/src`는 React와 Vite로 카메라 미리보기, 모델 선택, 실시간 지표, 질의응답을 제공한다.
- `backend/src/web.ts`는 노트북의 Express 서버다. React 빌드를 제공하고 API 요청을 중계한다.
- Z840에서는 Radiance가 일반 API와 LAMP를 8000번 포트에서 직접 처리한다. `backend/src/lamp.ts`는 독립 실행형 LAMP 엔진을 위한 이전 방식이다.

## 노트북에서 실행

노트북에서 Tailscale 연결을 확인하고 로컬 터미널에 다음 명령을 입력한다. 기존 자료를 덮어쓰지 않도록 빈 폴더에서 압축을 푼다.

```bash
scp hector-server@100.126.249.120:llm-vlm-webcam.tar.gz .
tar -xzf llm-vlm-webcam.tar.gz
cd llm-vlm-webcam
npm ci --omit=dev
npm start
```

[웹캠 화면](http://127.0.0.1:8765)을 열고 서버 URL과 API 키를 입력해 **연결**을 누른다. 서버 계정의 `~/.radiance_api_key` 파일에 있는 값만 입력한다. 키는 브라우저 메모리와 요청에만 사용한다. 비밀번호 저장은 브라우저에서 거절한다. 신뢰하는 서버에만 키를 입력한다.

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
