# llm-vlm-webcam

노트북 웹캠과 Radiance를 연결하는 TypeScript 앱이다. Node.js 22.12 이상을 사용한다. 이 워크스테이션에서는 Node.js 24로 검증했다.

- `frontend/src`는 React와 Vite로 카메라 미리보기, 모델 선택, 실시간 지표, 질의응답을 제공한다.
- `backend/src/web.ts`는 노트북의 Express 서버다. React 빌드를 제공하고 API 요청을 중계한다.
- `backend/src/lamp.ts`는 Z840에서 실행하는 Express 서버다. 인증한 한 카메라의 JPEG와 질문을 Radiance LAMP 프로세스에 차례로 전달한다. 일반 Radiance API만 쓰면 이 서버는 필요 없다.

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

| 서버 URL | 사용 방식 |
|---|---|
| `http://100.126.249.120:18765/v1` | LAMP 서버에서 기본 초당 2장을 전달하고 과거 장면까지 질문한다. |
| `http://100.126.249.120:8000/v1` | 별도 일반 Radiance 서버의 이미지 지원 모델로 질문할 때마다 한 장만 전달한다. |

**카메라 시작** 후 권한을 허용한다. LAMP의 첫 프레임은 모델 로딩으로 1분 이상 걸릴 수 있다. 구간 수가 표시되면 물건을 보여 준 다음 치우고 이전 장면을 질문한다. 질문 처리 중에는 추가 전송을 보류한다. 실제 처리율은 네트워크와 모델 속도에 따라 달라진다. 소리는 전송하지 않는다.

**화면 지우기**는 대화 표시만 지운다. **종료**는 카메라를 끄고 진행 중인 작업이 끝나면 LAMP 기억을 해제한다. 연결이 끊기면 마지막 처리 후 120초가 지나 모델이 내려간다. **연결 해제**로 키와 대화를 지운다. 노트북의 서버는 Ctrl+C로 종료한다.

## Z840에서 LAMP API 실행

Radiance에 LAMP 빌드와 `yaml/lamp-muse.yaml` 설정이 있어야 한다. 이미 같은 GPU에 일반 Radiance 모델이 올라가 있으면 동시에 실행하지 않는다. 이 프로젝트는 모델과 키를 포함하지 않는다.

```bash
cd ~/src/llm-vlm-webcam
npm ci
npm run build
npm run api -- --tailscale
```

기본 엔진 경로는 `~/src/radiance-2.11.0`이다. 환경 변수 RADIANCE_ROOT와 RADIANCE_API_KEY_FILE로 경로를 바꿀 수 있다. Tailscale 옵션을 빼면 127.0.0.1:18765에서만 수신한다. 이때는 노트북에서 `ssh -N -L 18765:127.0.0.1:18765 hector-server@100.126.249.120`을 실행하고 웹 화면에서 `http://127.0.0.1:18765/v1`을 사용한다. HTTP는 로컬 또는 실제 VPN 연결을 확인한 Tailscale IP에만 사용하고 다른 서버에는 HTTPS를 사용한다.

## 개발과 검증

```bash
npm ci
npm run build
npm test
npm start
# 다른 터미널에서 React 개발 서버 실행
npm run dev
```

Vite 개발 주소는 http://127.0.0.1:5174 이다. /api는 8765로 전달된다. 테스트는 8765가 비어 있을 때 실행한다. 브라우저 통합 검사는 Chrome과 실행 중인 웹 앱, 루프백 LAMP API에 연결해 `npm run test:browser`로 실행한다. 가상 카메라로 잘못된 키, 카메라 시작, 질문, 종료, 키 초기화를 검사한다.
