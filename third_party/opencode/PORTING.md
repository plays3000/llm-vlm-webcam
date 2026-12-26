# OpenCode v2.6.6 포팅 대조표

원본: https://github.com/anomalyco/opencode/tree/v2.6.6 (MIT, LICENSE 포함)
이 저장소는 원본 코드를 복사하지 않고, 동작을 Python asyncio + Textual로 재구현했습니다.

| 원본 경로 | 대상 심벌 | 대응 테스트 | 차이 |
|---|---|---|---|
| `packages/cli-rs/crates/tui/src/prompt/shell.rs` | `widgets/composer.py` (! 모드) | `tests/test_shell_tui.py` | Textual TextArea 기반 |
| `packages/core/src/session/shell.ts` | `CLI/app.py` `/shell` | `tests/test_shell.py` | 세션 귀속은 현재 대화 세션 |
| `packages/core/src/tool/plugin/shell.ts` | `CORE/shell_tools.py` | `tests/test_agent_tools.py` | 승인창은 Python ModalScreen |
| `packages/schema/src/shell.ts` | `CORE/shell.py` ShellInfo | `tests/test_shell.py` | ID 접두사 `sh_` 동일 |
| `packages/core/src/shell.ts`, `shell/capture.ts`, `shell/result.ts` | `CORE/shell.py`, `widgets/terminal_panel.py` | `tests/test_shell.py` | 출력 저장: 메모리 전용, DB 미저장 |
| `packages/core/src/shell/permissions.ts`, `permission/policy.ts` | `CORE/permission.py`, `dialogs/shell_permission_dialog.py` | `tests/test_agent_tools.py` | 자동 영구 허용 없음 |
| `packages/core/src/pty/pty.ts` | `CORE/terminal_pty.py` | `tests/test_terminal_pty.py` | POSIX 전용, Textual suspend 사용 |

미검증: Windows 종료 보장, PTY resize 실시간 검증, 멀티머신 원격 실행, 데몬 재부착.
셸은 샌드박스가 아닙니다. 사용자 계정 권한으로 실행됩니다.