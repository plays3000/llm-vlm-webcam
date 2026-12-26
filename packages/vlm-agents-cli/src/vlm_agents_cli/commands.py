HELP = """
  /connect http://127.0.0.1:18000/v1   연결 및 모델 확인
  /models       모델 목록       /model ID    Muse 모델 별칭 지정
  /image 경로   사진 한 장 분석  /clear       채팅 기록 초기화
  /rule 조건    감지 조건 설정   /detect 조건  감지할 이벤트 입력 후 감시 시작
  /watch        카메라 감시 시작 (LAMP 우선)   F2 감지 조건 입력 다이얼로그
  /events       최근 알림 확인   /stop        감시 중지
  /status       연결·감시 상태   /quit        종료
  일반 문장으로 채팅합니다. 입력 중 Ctrl+C로 입력을 취소합니다.
환경 변수  RADIANCE_URL, VLM_AGENTS_MODEL, RADIANCE_API_KEY, VLM_AGENTS_CAMERA,
           NTFY_URL, NTFY_TOKEN (알림은 선택 사항)
VLM_AGENTS_CAMERA는 RTSP 주소 또는 로컬 동영상 경로입니다. FFmpeg가 필요합니다.
카메라 주소가 FFmpeg 프로세스 인자에 포함되므로 공유 PC에서 주의하세요.
"""