"""Modal dialogs (OpenCode dialog-*.tsx analogue)."""
from .help_dialog import HelpDialog
from .mcp_dialog import McpDialog
from .model_dialog import ModelDialog
from .reasoning_dialog import ReasoningDialog
from .session_dialog import SessionDialog
from .watch_dialog import WatchDialog

__all__ = ["HelpDialog", "McpDialog", "ModelDialog", "ReasoningDialog",
           "SessionDialog", "WatchDialog"]