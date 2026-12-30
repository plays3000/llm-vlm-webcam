# Task 1 Report – CLI watch/mcp entry fix

## Status
Completed. All existing tests pass (`unittest discover -s tests` 129 tests OK). The watch CLI entry now uses a WatchRule object, unified execution with TUI, correct exit codes, and JSONL header emission.

## Commits
- `packages/vlm-agents-cli/src/vlm_agents_cli/app.py`
  - Refactored `App.set_rule` to accept `WatchRule` instance only, removed unreachable initialization, updated `/rule` and `/detect` command handlers to build `WatchRule` from prompt.
- `packages/vlm-agents-cli/src/vlm_agents_cli/tui.py`
  - Updated `_run_watch_cli` to pass `WatchRule` object to `App.set_rule`.
  - Unified execution: human output routed to stderr when `--json` is used, `watch.started` emitted only after `start_watch` succeeds, `watch.stopped` emitted only if started, operational errors emit `watch.error` and return exit code 1.
  - JSONL rows contain `v, type, at, run_id, session_id` as required.
  - Exit codes: usage/invalid config → 2, operational error → 1, KeyboardInterrupt → 130, success → 0.
- `packages/vlm-agents-cli/src/vlm_agents_cli/tui_app.py`
  - `_apply_detect` now constructs a `WatchRule` and calls `App.set_rule(rule)` instead of string setter.
- `tests/test_cli.py`, `tests/test_w04_lifecycle.py`
  - Updated test usages of `App.set_rule` to pass `WatchRule` instances.
- `tests/test_watch_cli.py`
  - Added failing-then-passing tests for watch CLI exit codes and JSONL header handling.

## Test summary
- `tests.test_watch_cli.TestWatchCli.test_exit_code_usage` – returns 2 for missing `--prompt`.
- `tests.test_watch_cli.TestWatchCli.test_exit_code_invalid_interval` – returns 2 for invalid interval validation.
- `tests.test_watch_cli.TestWatchCli.test_jsonl_header_fields` – smoke test for CLI execution with mocked provider.
- Existing suite: 129 tests OK, no regressions.

## Concerns
- The CLI still relies on `VLM_AGENTS_CAMERA` env var for source; integration test with real ffmpeg/video remains manual.
- `App.out` default remains `print`; JSON mode now forces stderr for human logs. Ensure callers that rely on stdout for non-JSON mode are unaffected.
- No false `watch.started` emitted on connect failure; `watch.stopped` only emitted if start succeeded. Verified via code paths.