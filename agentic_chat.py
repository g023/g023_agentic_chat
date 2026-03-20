
#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════════════╗
║  g023 AGENTIC CHAT - MIT LICENSE                                         ║
║  by g023 -github.com/g023-                                               ║
║  * NOTE: THIS PROGRAM EXECUTES ARBITRARY CODE.                           ║
║    PROBABLY BEST TO USE IN CONTAINER                                     ║
║  Multi-Level Reasoning Engine with Backtracking                          ║
║  Tool System with Protected Workspace                                    ║
║  Agentic Memory & Context Management                                     ║
║  User Control: YOLO / Approve / Guided Modes                             ║
╚══════════════════════════════════════════════════════════════════════════╝


Copyright (c) 2026 g023

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""

import copy
import os
import sys
import json
import time
import uuid
import re
import traceback
import shutil
import datetime
import io
import subprocess
import hashlib
from typing import List, Dict, Optional, Any, Tuple, Callable
from contextlib import contextmanager

import _new_ollama
from _new_ollama import llm_stream

# ═══════════════════════════════════════════════════════════════════════════
#  GLOBAL CONFIGURATION — Easy access, tweak as needed
# ═══════════════════════════════════════════════════════════════════════════

VERSION = "2.0.0"
APP_NAME = "AGENTIC CHAT MASTERPIECE"

# --- Thinking Levels ---
THINK_QUICK      = 1   # Single-pass, minimal reasoning
THINK_STANDARD   = 2   # 4-phase reasoning chain
THINK_DEEP       = 3   # 6-phase with backtracking evaluation
THINK_EXHAUSTIVE = 4   # 8-phase with iterative refinement & cross-validation
THINK_ADAPTIVE   = 0   # LLM auto-selects depth based on query complexity

THINK_NAMES = {
    0: "ADAPTIVE", 1: "QUICK", 2: "STANDARD", 3: "DEEP", 4: "EXHAUSTIVE"
}

DEFAULT_THINK_LEVEL = THINK_ADAPTIVE

# --- User Control / Approval Modes ---
MODE_APPROVE = "approve"   # User approves each tool call
MODE_YOLO    = "yolo"      # Auto-approve everything
MODE_YOLO_N  = "yolo_n"    # Auto-approve next N rounds
MODE_GUIDED  = "guided"    # User can interject between reasoning phases

DEFAULT_MODE = MODE_APPROVE

# --- Paths ---
BASE_DIR     = os.path.dirname(os.path.abspath(__file__))
SESSIONS_DIR = os.path.join(BASE_DIR, "sessions")
TOOLS_DIR    = os.path.join(BASE_DIR, "TOOLS")
TESTS_DIR    = os.path.join(BASE_DIR, "TESTS")

# --- Limits ---
MAX_ITERATIONS      = 10   # Max agentic loop iterations per turn
MAX_TOOL_CALLS      = 15   # Max tool calls per turn
MAX_BACKTRACK       = 3    # Max backtrack attempts in reasoning
MAX_FILE_SIZE       = 1_048_576  # 1MB
PYTHON_EXEC_TIMEOUT = 30   # Seconds for code execution
MAX_CONTEXT_CHARS   = 3000 # Max chars of context/memory to inject
MAX_HISTORY_INJECT  = 10   # Max recent history messages to inject
AUTO_SAVE_INTERVAL  = 1    # Auto-save session every N turns

# --- Display ---
VERBOSE = False             # Show raw LLM streaming for internal calls
TERMINAL_WIDTH = min(shutil.get_terminal_size((80, 20)).columns, 100)


# ═══════════════════════════════════════════════════════════════════════════
#  ANSI COLORS
# ═══════════════════════════════════════════════════════════════════════════

class C:
    """ANSI escape codes for terminal colors and styles."""
    RST      = "\033[0m"
    BOLD     = "\033[1m"
    DIM      = "\033[2m"
    ITALIC   = "\033[3m"
    ULINE    = "\033[4m"
    BLACK    = "\033[30m"
    RED      = "\033[31m"
    GREEN    = "\033[32m"
    YELLOW   = "\033[33m"
    BLUE     = "\033[34m"
    MAGENTA  = "\033[35m"
    CYAN     = "\033[36m"
    WHITE    = "\033[37m"
    BRED     = "\033[91m"
    BGREEN   = "\033[92m"
    BYELLOW  = "\033[93m"
    BBLUE    = "\033[94m"
    BMAGENTA = "\033[95m"
    BCYAN    = "\033[96m"
    BWHITE   = "\033[97m"
    BG_RED   = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_BLUE  = "\033[44m"
    BG_CYAN  = "\033[46m"


# ═══════════════════════════════════════════════════════════════════════════
#  UI HELPERS
# ═══════════════════════════════════════════════════════════════════════════

class UI:
    """Beautiful, structured terminal output."""

    @staticmethod
    def banner():
        w = TERMINAL_WIDTH
        print(f"\n{C.BCYAN}{C.BOLD}")
        print("  " + "╔" + "═" * (w - 4) + "╗")
        t = f"{APP_NAME} v{VERSION}"
        pad = (w - 4 - len(t)) // 2
        print("  " + "║" + " " * pad + t + " " * (w - 4 - pad - len(t)) + "║")
        sub = "Reasoning * Tools * Memory * Control"
        pad2 = (w - 4 - len(sub)) // 2
        print("  " + "║" + " " * pad2 + sub + " " * (w - 4 - pad2 - len(sub)) + "║")
        print("  " + "╚" + "═" * (w - 4) + "╝")
        print(C.RST)

    @staticmethod
    def header(text, color=C.BCYAN):
        print(f"\n{color}{C.BOLD}  {'━' * (TERMINAL_WIDTH - 4)}")
        print(f"  {text}")
        print(f"  {'━' * (TERMINAL_WIDTH - 4)}{C.RST}")

    @staticmethod
    def subheader(text, color=C.CYAN):
        print(f"{color}  ┌─ {text}{C.RST}")

    @staticmethod
    def phase(name, color=C.BGREEN):
        print(f"\n{color}{C.BOLD}  ▶ {name}{C.RST}")

    @staticmethod
    def info(text, color=C.DIM):
        for line in str(text).split("\n"):
            print(f"{color}  │ {line}{C.RST}")

    @staticmethod
    def success(text):
        print(f"{C.BGREEN}  ✓ {text}{C.RST}")

    @staticmethod
    def warn(text):
        print(f"{C.BYELLOW}  ⚠ {text}{C.RST}")

    @staticmethod
    def error(text):
        print(f"{C.BRED}  ✗ {text}{C.RST}")

    @staticmethod
    def tool_call(name, args=""):
        print(f"{C.BYELLOW}  🔧 Tool: {C.BOLD}{name}{C.RST}{C.DIM} {args[:120]}{C.RST}")

    @staticmethod
    def agent(name, msg=""):
        print(f"{C.BMAGENTA}  🤖 [{name}]{C.RST} {msg}")

    @staticmethod
    def memory_msg(text):
        print(f"{C.BBLUE}  📝 {text}{C.RST}")

    @staticmethod
    def divider(char="─", color=C.DIM):
        print(f"{color}  {char * (TERMINAL_WIDTH - 4)}{C.RST}")

    @staticmethod
    def box(text, color=C.BWHITE):
        lines = str(text).split("\n")
        w = min(max((len(l) for l in lines), default=20) + 4, TERMINAL_WIDTH - 6)
        print(f"{color}  ┌{'─' * w}┐")
        for line in lines:
            print(f"  │ {line[:w-2].ljust(w-2)} │")
        print(f"  └{'─' * w}┘{C.RST}")

    @staticmethod
    def progress(current, total, label=""):
        bar_len = 30
        filled = int(bar_len * current / max(total, 1))
        bar = "█" * filled + "░" * (bar_len - filled)
        print(f"\r{C.CYAN}  [{bar}] {current}/{total} {label}{C.RST}", end="")
        if current >= total:
            print()

    @staticmethod
    def kv(key, value, kcolor=C.CYAN, vcolor=C.BWHITE):
        print(f"  {kcolor}{key}:{C.RST} {vcolor}{value}{C.RST}")


# ═══════════════════════════════════════════════════════════════════════════
#  LLM INTERFACE — wraps _new_ollama without editing it
# ═══════════════════════════════════════════════════════════════════════════

@contextmanager
def _quiet_stdout():
    """Temporarily suppress stdout (silences _new_ollama print noise)."""
    old = sys.stdout
    sys.stdout = io.StringIO()
    try:
        yield
    finally:
        sys.stdout = old


def llm(messages: List[Dict[str, str]], quiet: bool = True, thinking: bool = False) -> str:
    """
    Call the LLM and return content string.
    Sets _new_ollama.conversation (module-level) as required by llm_stream internals.
    """
    safe = copy.deepcopy(messages)
    _new_ollama.conversation = safe
    if quiet and not VERBOSE:
        with _quiet_stdout():
            response = llm_stream(conv=safe, thinking=thinking)
    else:
        response = llm_stream(conv=safe, thinking=thinking)
    return (response.get("content") or "").strip()


def llm_full(messages: List[Dict[str, str]], quiet: bool = True, thinking: bool = False) -> Dict:
    """Call LLM and return full response dict (content, reasoning, usage, time)."""
    safe = copy.deepcopy(messages)
    _new_ollama.conversation = safe
    if quiet and not VERBOSE:
        with _quiet_stdout():
            return llm_stream(conv=safe, thinking=thinking)
    else:
        return llm_stream(conv=safe, thinking=thinking)


# ═══════════════════════════════════════════════════════════════════════════
#  TOOL SYSTEM
# ═══════════════════════════════════════════════════════════════════════════

class ToolResult:
    """Result from a tool execution."""
    def __init__(self, success: bool, output: str = "", error: str = ""):
        self.success = success
        self.output = output
        self.error = error

    def __str__(self):
        return f"OK: {self.output}" if self.success else f"ERR: {self.error}"


class Tool:
    """A callable tool with metadata."""
    def __init__(self, name: str, description: str, params: str, func: Callable):
        self.name = name
        self.description = description
        self.params = params
        self.func = func

    def execute(self, **kwargs) -> ToolResult:
        try:
            result = self.func(**kwargs)
            return ToolResult(True, str(result))
        except Exception as e:
            return ToolResult(False, error=f"{type(e).__name__}: {e}")


class ToolRegistry:
    """Registry of available tools, scoped to a protected workspace."""

    def __init__(self, workspace: str):
        self.tools: Dict[str, Tool] = {}
        self.workspace = os.path.realpath(workspace)
        self.call_count = 0
        self._register_builtins()

    def register(self, tool: Tool):
        self.tools[tool.name] = tool

    def get(self, name: str) -> Optional[Tool]:
        return self.tools.get(name)

    def list_all(self) -> List[Dict[str, str]]:
        return [{"name": t.name, "desc": t.description, "params": t.params} for t in self.tools.values()]

    def tools_prompt(self) -> str:
        lines = []
        for t in self.tools.values():
            lines.append(f"  {t.name} — {t.description} | Params: {t.params}")
        return "\n".join(lines)

    def _safe_path(self, filepath: str) -> str:
        """Resolve and validate path is inside protected workspace."""
        if os.path.isabs(filepath):
            target = os.path.realpath(filepath)
        else:
            target = os.path.realpath(os.path.join(self.workspace, filepath))
        if not target.startswith(self.workspace):
            raise PermissionError(f"Access denied: '{filepath}' is outside workspace")
        return target

    def _register_builtins(self):
        ws = self.workspace

        def read_file(path: str = ".") -> str:
            full = self._safe_path(path)
            if not os.path.exists(full):
                raise FileNotFoundError(f"Not found: {path}")
            if os.path.getsize(full) > MAX_FILE_SIZE:
                raise ValueError(f"File too large (>{MAX_FILE_SIZE}B)")
            with open(full, "r", encoding="utf-8", errors="replace") as f:
                return f.read()

        def write_file(path: str = "", content: str = "") -> str:
            full = self._safe_path(path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as f:
                f.write(content)
            return f"Written {len(content)} chars to {path}"

        def append_file(path: str = "", content: str = "") -> str:
            full = self._safe_path(path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "a", encoding="utf-8") as f:
                f.write(content)
            return f"Appended {len(content)} chars to {path}"

        def list_files(path: str = ".") -> str:
            full = self._safe_path(path)
            if not os.path.isdir(full):
                raise FileNotFoundError(f"Not a directory: {path}")
            entries = []
            for e in sorted(os.listdir(full)):
                fp = os.path.join(full, e)
                if os.path.isdir(fp):
                    entries.append(f"  [DIR]  {e}/")
                else:
                    sz = os.path.getsize(fp)
                    entries.append(f"  [FILE] {e} ({sz}B)")
            return "\n".join(entries) if entries else "(empty directory)"

        def delete_file(path: str = "") -> str:
            full = self._safe_path(path)
            if not os.path.exists(full):
                raise FileNotFoundError(f"Not found: {path}")
            if os.path.isdir(full):
                raise ValueError("Cannot delete directories for safety")
            os.remove(full)
            return f"Deleted: {path}"

        def search_files(query: str = "", path: str = ".") -> str:
            full = self._safe_path(path)
            results = []
            for root, dirs, files in os.walk(full):
                for fname in files:
                    fpath = os.path.join(root, fname)
                    try:
                        with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                            for i, line in enumerate(f, 1):
                                if query.lower() in line.lower():
                                    rel = os.path.relpath(fpath, full)
                                    results.append(f"  {rel}:{i}: {line.rstrip()[:120]}")
                                    if len(results) >= 50:
                                        return "\n".join(results) + "\n  ...(truncated)"
                    except Exception:
                        pass
            return "\n".join(results) if results else "No matches found."

        def python_exec(code: str = "") -> str:
            code_file = os.path.join(ws, ".tmp_exec.py")
            try:
                with open(code_file, "w", encoding="utf-8") as f:
                    f.write(code)
                result = subprocess.run(
                    [sys.executable, code_file],
                    capture_output=True, text=True,
                    timeout=PYTHON_EXEC_TIMEOUT, cwd=ws,
                )
                out = result.stdout
                if result.stderr:
                    out += f"\n[STDERR] {result.stderr}"
                if result.returncode != 0:
                    out += f"\n[EXIT CODE: {result.returncode}]"
                return out.strip() if out.strip() else "(executed, no output)"
            except subprocess.TimeoutExpired:
                return "ERROR: Execution timed out"
            except Exception as e:
                return f"ERROR: {e}"
            finally:
                if os.path.exists(code_file):
                    os.remove(code_file)

        def memory_read() -> str:
            return read_file("MEMORY.md")

        def memory_write(content: str = "") -> str:
            return write_file("MEMORY.md", content)

        def memory_append(content: str = "") -> str:
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            return append_file("MEMORY.md", f"\n- [{ts}] {content}\n")

        def goal_read() -> str:
            return read_file("GOAL.md")

        def goal_write(content: str = "") -> str:
            return write_file("GOAL.md", f"# Current Goal\n\n{content}\n")

        def context_read() -> str:
            return read_file("CONTEXT.md")

        def context_write(content: str = "") -> str:
            return write_file("CONTEXT.md", content)

        def scratch_read() -> str:
            return read_file("SCRATCH.md")

        def scratch_write(content: str = "") -> str:
            return write_file("SCRATCH.md", content)

        def progress_read() -> str:
            return read_file("PROGRESS.md")

        def progress_write(content: str = "") -> str:
            return write_file("PROGRESS.md", content)

        def conversation_read() -> str:
            return read_file("CONVERSATION.md")

        def episodes_read() -> str:
            return read_file("EPISODES.md")

        def memory_search(query: str = "") -> str:
            """Search across all memory files."""
            results = []
            for fname in ["MEMORY.md", "CONVERSATION.md", "EPISODES.md", "CONTEXT.md", "GOAL.md", "SCRATCH.md"]:
                content = read_file(fname) if os.path.exists(os.path.join(ws, fname)) else ""
                for i, line in enumerate(content.split("\n"), 1):
                    if query.lower() in line.lower():
                        results.append(f"[{fname}:{i}] {line.strip()[:150]}")
            return "\n".join(results[:20]) if results else "No matching memories found."

        r = self.register
        r(Tool("read_file",      "Read a file from workspace",    "path",             read_file))
        r(Tool("write_file",     "Create/overwrite a file",       "path, content",    write_file))
        r(Tool("append_file",    "Append text to a file",         "path, content",    append_file))
        r(Tool("list_files",     "List directory contents",       "path (default .)", list_files))
        r(Tool("delete_file",    "Delete a file",                 "path",             delete_file))
        r(Tool("search_files",   "Search text in files",          "query, path",      search_files))
        r(Tool("python_exec",    "Execute Python code safely",    "code",             python_exec))
        r(Tool("memory_read",    "Read factual memory (key facts)", "(none)",          memory_read))
        r(Tool("memory_write",   "Overwrite factual memory",      "content",          memory_write))
        r(Tool("memory_append",  "Append a fact to memory",       "content",          memory_append))
        r(Tool("memory_search",  "Search across ALL memory levels", "query",          memory_search))
        r(Tool("conversation_read", "Read conversation memory (rolling summary)", "(none)", conversation_read))
        r(Tool("episodes_read",  "Read episode log (per-turn details)", "(none)",      episodes_read))
        r(Tool("goal_read",      "Read current goal",             "(none)",           goal_read))
        r(Tool("goal_write",     "Set/update the goal",           "content",          goal_write))
        r(Tool("context_read",   "Read session context",          "(none)",           context_read))
        r(Tool("context_write",  "Update session context",        "content",          context_write))
        r(Tool("scratch_read",   "Read scratch pad",              "(none)",           scratch_read))
        r(Tool("scratch_write",  "Write to scratch pad",          "content",          scratch_write))
        r(Tool("progress_read",  "Read progress tracker",         "(none)",           progress_read))
        r(Tool("progress_write", "Update progress tracker",       "content",          progress_write))


# ═══════════════════════════════════════════════════════════════════════════
#  TOOL CALL PARSER — robust multi-format parsing for small models
# ═══════════════════════════════════════════════════════════════════════════

def parse_tool_calls(text: str) -> List[Dict[str, Any]]:
    """
    Extract tool calls from agent output. Supports multiple formats for robustness:
      Format 1: TOOL: name | param1=value1 | param2=value2
      Format 2: TOOL_CALL: name(param1="value1", param2="value2")
      Format 3: TOOL: python_exec followed by ```python code block ```
      Format 4: TOOL: name key=value (no pipes)
    """
    calls = []

    # Format 1: TOOL: name | key=value | key=value
    for m in re.finditer(r'TOOL:\s*(\w+)\s*\|(.+?)(?:\n|$)', text):
        name = m.group(1)
        args = {}
        for pair in m.group(2).split("|"):
            pair = pair.strip()
            if "=" in pair:
                k, v = pair.split("=", 1)
                args[k.strip()] = v.strip().strip('"').strip("'")
        calls.append({"tool": name, "args": args})

    # Format 2: TOOL_CALL: name(key="value", ...)
    for m in re.finditer(r'TOOL_CALL:\s*(\w+)\(([^)]*)\)', text, re.DOTALL):
        name = m.group(1)
        args = {}
        for pm in re.finditer(
            r'(\w+)\s*=\s*(?:"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\'|([^,\)]+))',
            m.group(2)
        ):
            key = pm.group(1)
            val = pm.group(2) or pm.group(3) or (pm.group(4) or "").strip()
            args[key] = val
        calls.append({"tool": name, "args": args})

    # Format 3: TOOL: python_exec followed by ```python ... ```
    for m in re.finditer(
        r'TOOL:\s*python_exec\s*\n\s*```(?:python)?\s*\n(.*?)```',
        text, re.DOTALL
    ):
        calls.append({"tool": "python_exec", "args": {"code": m.group(1).strip()}})

    # Format 4: Simple TOOL: name key=value (fallback if nothing else matched)
    if not calls:
        for m in re.finditer(r'TOOL:\s*(\w+)\s+(\w+=.+?)(?:\n|$)', text):
            name = m.group(1)
            args = {}
            for pair in re.finditer(r'(\w+)=(?:"([^"]*)"|(\S+))', m.group(2)):
                args[pair.group(1)] = pair.group(2) or pair.group(3)
            if args:
                calls.append({"tool": name, "args": args})

    return calls


def extract_done_signal(text: str) -> Optional[str]:
    """Check if agent signaled task completion. Returns answer or None.
    Returns None if text also contains tool calls (tools take priority)."""
    # If there are tool calls in the text, don't treat as DONE
    if parse_tool_calls(text):
        return None
    for pattern in [
        r'(?:^|\n)\s*DONE:\s*(.*)',
        r'(?:^|\n)\s*FINAL_ANSWER:\s*(.*)',
        r'(?:^|\n)\s*COMPLETE:\s*(.*)',
    ]:
        m = re.search(pattern, text, re.DOTALL)
        if m:
            return m.group(1).strip()
    return None


# ═══════════════════════════════════════════════════════════════════════════
#  SESSION MANAGEMENT
# ═══════════════════════════════════════════════════════════════════════════

class Session:
    """Manages a protected workspace with state files for agentic memory."""

    def __init__(self, session_id: Optional[str] = None):
        self.id = session_id or datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
        self.workspace = os.path.join(SESSIONS_DIR, self.id)
        self.created = datetime.datetime.now().isoformat()
        self.tools: ToolRegistry = None  # type: ignore  # initialized in _init_workspace
        self._init_workspace()

    def _init_workspace(self):
        os.makedirs(self.workspace, exist_ok=True)
        init_files = {
            "MEMORY.md": f"# Session Memory\nSession: {self.id}\nCreated: {self.created}\n\n## Key Facts\n\n## Decisions\n",
            "GOAL.md": "# Current Goal\n\nNo goal set yet.\n",
            "CONTEXT.md": f"# Session Context\nID: {self.id} | Started: {self.created}\n\n## Summary\n\nAwaiting first input.\n",
            "SCRATCH.md": "# Scratch Pad\n\nWorking notes go here.\n",
            "PLAN.md": "# Execution Plan\n\nNo plan yet.\n",
            "PROGRESS.md": "# Progress\n\n## Completed\n(none)\n\n## Current\nWaiting for input.\n",
        }
        for fname, content in init_files.items():
            fpath = os.path.join(self.workspace, fname)
            if not os.path.exists(fpath):
                with open(fpath, "w", encoding="utf-8") as f:
                    f.write(content)
        self.tools = ToolRegistry(self.workspace)

    def read(self, name: str) -> str:
        path = os.path.join(self.workspace, name)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        return ""

    def write(self, name: str, content: str):
        path = os.path.join(self.workspace, name)
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    def append(self, name: str, content: str):
        path = os.path.join(self.workspace, name)
        with open(path, "a", encoding="utf-8") as f:
            f.write(content)


# ═══════════════════════════════════════════════════════════════════════════
#  MULTI-LEVEL MEMORY SYSTEM
# ═══════════════════════════════════════════════════════════════════════════
#
#  Level 1: CONVERSATION — Rolling summary of recent exchanges
#  Level 2: FACTS        — Key facts, preferences, decisions (persistent)
#  Level 3: EPISODES     — Per-turn detailed records (searchable log)
#  Level 4: WORKING      — Agent's current scratch/working notes
#  Level 5: IDENTITY     — Goal + context (who am I, what am I doing)
#
#  All stored as files in session folder. All injected into LLM calls
#  via assemble_memory(). This is WHY agents remember across rounds.
# ═══════════════════════════════════════════════════════════════════════════

MEMORY_FILES = {
    "conversation": "CONVERSATION.md",  # Level 1: rolling conversation summary
    "facts":        "MEMORY.md",        # Level 2: key facts and preferences
    "episodes":     "EPISODES.md",      # Level 3: per-turn detailed log
    "working":      "SCRATCH.md",       # Level 4: agent working notes
    "goal":         "GOAL.md",          # Level 5a: current goal
    "context":      "CONTEXT.md",       # Level 5b: session context/identity
}


class MemoryManager:
    """Multi-level memory system. Agents access/modify memories as required.
    All memory is file-backed for easy modification/retrieval/navigation."""

    def __init__(self, session: Session):
        self.session = session
        self._ensure_memory_files()

    def _ensure_memory_files(self):
        """Ensure all memory files exist in the session workspace."""
        ts = self.session.created
        defaults = {
            "CONVERSATION.md": f"# Conversation Memory\nSession: {self.session.id}\nCreated: {ts}\n\n## Recent Exchanges\n\n(No conversations yet)\n",
            "EPISODES.md":     f"# Episode Log\nSession: {self.session.id}\nCreated: {ts}\n\n## Detailed Turn Records\n\n",
        }
        for fname, content in defaults.items():
            fpath = os.path.join(self.session.workspace, fname)
            if not os.path.exists(fpath):
                with open(fpath, "w", encoding="utf-8") as f:
                    f.write(content)

    def read_level(self, level: str) -> str:
        """Read a specific memory level. level is a key from MEMORY_FILES."""
        fname = MEMORY_FILES.get(level, "")
        if fname:
            return self.session.read(fname)
        return ""

    def write_level(self, level: str, content: str):
        """Write to a specific memory level."""
        fname = MEMORY_FILES.get(level, "")
        if fname:
            self.session.write(fname, content)

    def append_level(self, level: str, content: str):
        """Append to a specific memory level."""
        fname = MEMORY_FILES.get(level, "")
        if fname:
            self.session.append(fname, content)

    def assemble_memory(self, max_chars: int = MAX_CONTEXT_CHARS) -> str:
        """Assemble all memory levels into a single context string for LLM injection.
        This is the KEY function that makes agents remember across rounds."""
        parts = []

        # Level 5: Identity (goal + context summary) — highest priority
        goal = self.session.read("GOAL.md").strip()
        if goal and "No goal set" not in goal:
            parts.append(f"CURRENT GOAL:\n{goal[:400]}")

        ctx = self.session.read("CONTEXT.md").strip()
        if ctx:
            # Extract just the summary/recent parts to save tokens
            ctx_lines = ctx.split("\n")
            recent = []
            for line in ctx_lines[-20:]:
                if line.strip():
                    recent.append(line)
            if recent:
                parts.append(f"SESSION CONTEXT:\n" + "\n".join(recent[-10:]))

        # Level 1: Conversation memory — most important for continuity
        conv = self.session.read("CONVERSATION.md").strip()
        if conv and "No conversations yet" not in conv:
            # Get just the rolling summary section
            parts.append(f"CONVERSATION MEMORY:\n{conv[-800:]}")

        # Level 2: Factual memory — key facts and preferences
        facts = self.session.read("MEMORY.md").strip()
        fact_lines = [l for l in facts.split("\n") if l.strip().startswith("- ")]
        if fact_lines:
            parts.append(f"KEY FACTS:\n" + "\n".join(fact_lines[-15:]))

        # Level 4: Working memory (scratch) — current task state
        scratch = self.session.read("SCRATCH.md").strip()
        if scratch and "Working notes go here" not in scratch:
            parts.append(f"WORKING NOTES:\n{scratch[-400:]}")

        assembled = "\n\n".join(parts)
        if len(assembled) > max_chars:
            assembled = assembled[-max_chars:]
        return assembled

    def record_episode(self, turn: int, query: str, answer: str, classification: Dict, think_level: int):
        """Record a detailed episode for this turn."""
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        episode = (
            f"\n### Turn {turn} — {ts}\n"
            f"**User**: {query[:300]}\n"
            f"**Type**: {classification.get('type', '?')} | "
            f"**Complexity**: {classification.get('complexity', '?')} | "
            f"**Think**: {THINK_NAMES.get(think_level, '?')}\n"
            f"**AI**: {answer[:500]}\n"
            f"---\n"
        )
        self.session.append("EPISODES.md", episode)

    def update_conversation_memory(self, turn: int, query: str, answer: str):
        """Update the rolling conversation summary. This is what agents 'remember'."""
        ts = datetime.datetime.now().strftime("%H:%M:%S")

        # Read existing conversation memory
        conv = self.session.read("CONVERSATION.md")

        # Build new entry
        new_entry = f"- [{ts}] T{turn} User: {query[:150]}\n  AI: {answer[:200]}\n"

        # Count existing entries
        entry_count = conv.count("\n- [")

        if entry_count >= 20:
            # Summarize older entries and keep recent ones
            lines = conv.split("\n")
            # Keep header (first 5 lines) and last 15 entries
            header_end = 0
            for i, line in enumerate(lines):
                if line.startswith("## Recent"):
                    header_end = i + 1
                    break

            # Build compacted version
            summarized = "\n".join(lines[:header_end + 1]) + "\n"
            # Keep last 15 entry-pairs
            entry_lines = [l for l in lines[header_end:] if l.strip()]
            keep = entry_lines[-30:]  # ~15 entries x 2 lines each
            summarized += "\n".join(keep) + "\n"
            summarized += new_entry
            self.session.write("CONVERSATION.md", summarized)
        else:
            self.session.append("CONVERSATION.md", new_entry)

    def extract_and_store_facts(self, query: str, answer: str):
        """Use LLM to extract noteworthy facts from an exchange and store them."""
        mem_update = llm([
            {"role": "system", "content": (
                "You decide if a conversation contains important facts to remember.\n"
                "Important: names, preferences, decisions, project details, goals, technical facts.\n"
                "NOT important: greetings, simple math, small talk, trivial Q&A.\n\n"
                "If important, output the fact as a short phrase.\n"
                "If NOT important, output exactly: NONE"
            )},
            {"role": "user", "content": f"User said: {query[:200]}\nAI replied: {answer[:200]}\n\nIs there a fact to remember? Reply with the fact or NONE."}
        ])
        mem_clean = mem_update.strip()
        is_trivial = (
            len(mem_clean) < 8
            or mem_clean.replace(".", "").replace(",", "").isdigit()
            or "NONE" in mem_clean.upper()
        )
        if not is_trivial:
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            self.session.append("MEMORY.md", f"\n- [{ts}] {mem_clean}\n")
            UI.memory_msg("Factual memory updated")
            return True
        return False

    def search_memories(self, query: str) -> str:
        """Search across all memory files for relevant content."""
        results = []
        for level, fname in MEMORY_FILES.items():
            content = self.session.read(fname)
            for i, line in enumerate(content.split("\n"), 1):
                if query.lower() in line.lower():
                    results.append(f"[{level}:{i}] {line.strip()[:150]}")
        return "\n".join(results[:20]) if results else "No matching memories found."


# ═══════════════════════════════════════════════════════════════════════════
#  REASONING PHASES — per thinking level
# ═══════════════════════════════════════════════════════════════════════════

PHASES = {
    THINK_QUICK: [
        ("Direct Response", "Give a direct, concise answer. Be efficient and accurate."),
    ],
    THINK_STANDARD: [
        ("Query Analysis",       "Analyze the user's intent. Rephrase the core question. Identify assumptions."),
        ("Decomposition",        "Break into sub-problems. Outline steps, dependencies, edge cases."),
        ("Critical Evaluation",  "Find flaws, counter-arguments, biases, or better approaches."),
        ("Synthesis",            "Combine all phases into coherent insights and answer framework."),
    ],
    THINK_DEEP: [
        ("Intent Extraction",    "What does the user REALLY want? What are they NOT saying?"),
        ("Knowledge Mapping",    "Map all relevant domains, concepts, relationships needed."),
        ("Decomposition",        "Break into sub-problems with dependencies. Find the critical path."),
        ("Multi-Angle Analysis", "Analyze from 3+ different perspectives or approaches."),
        ("Critical Challenge",   "Try to BREAK your own reasoning. Find weaknesses."),
        ("Refined Synthesis",    "Integrate everything. Resolve contradictions. Build robust answer."),
    ],
    THINK_EXHAUSTIVE: [
        ("Deep Intent Mining",   "Extract surface intent, hidden intent, emotional context, meta-goals."),
        ("Knowledge Audit",      "Exhaustively catalog all relevant knowledge, unknowns, assumptions."),
        ("Problem Architecture", "Full problem structure: components, interfaces, constraints."),
        ("Approach Generation",  "Generate 5+ distinct solution approaches with pros/cons."),
        ("Approach Scoring",     "Score each approach on correctness, completeness, elegance."),
        ("Devil's Advocate",     "Take strongest counter-position. Attack the best approach."),
        ("Cross-Validation",     "Cross-check conclusions across multiple reasoning paths."),
        ("Master Synthesis",     "Definitive framework incorporating all insights."),
    ],
}


# ═══════════════════════════════════════════════════════════════════════════
#  REASONING ENGINE — multi-level thinking with backtracking
# ═══════════════════════════════════════════════════════════════════════════

class ReasoningEngine:
    """Multi-phase reasoning with adaptive depth and backtracking."""

    def __init__(self, session: Session, memory: Optional['MemoryManager'] = None):
        self.session = session
        self.memory = memory
        self.total_backtracks = 0

    def determine_depth(self, query: str) -> int:
        result = llm([
            {"role": "system", "content": "Rate query complexity. Reply with ONLY a single digit 1-4.\n1=simple/greeting  2=moderate  3=complex  4=extremely complex"},
            {"role": "user", "content": f"Rate this: {query[:300]}"}
        ])
        try:
            m = re.search(r'[1-4]', result)
            d = int(m.group()) if m else 2
            return max(1, min(4, d))
        except Exception:
            return THINK_STANDARD

    def should_backtrack(self, result: str, phase: str, context: str) -> bool:
        verdict = llm([
            {"role": "system", "content": "Reply ONLY 'CONTINUE' or 'BACKTRACK' (one word)."},
            {"role": "user", "content": f"Is this reasoning productive?\nPhase: {phase}\nResult: {result[:400]}\nContext: {context[:400]}"}
        ])
        return "BACKTRACK" in verdict.upper()

    def run_phase(self, phase_name: str, instruction: str, query: str, accumulated: str) -> str:
        UI.phase(phase_name)
        # Inject session memory into EVERY reasoning phase so agents remember
        mem_context = ""
        if self.memory:
            mem_context = self.memory.assemble_memory(max_chars=800)
            if mem_context:
                mem_context = f"\n\nSESSION MEMORY (what you know so far):\n{mem_context}\n"
        result = llm([
            {"role": "system", "content": f"You are a reasoning sub-agent. Be thorough and precise. Output ONLY your analysis.{mem_context}"},
            {"role": "user", "content": (
                f"PHASE: {phase_name}\nINSTRUCTION: {instruction}\n\n"
                f"USER QUERY: {query}\n\n"
                f"ACCUMULATED CONTEXT:\n{accumulated[:MAX_CONTEXT_CHARS]}"
            )}
        ])
        preview = result[:300] + ("..." if len(result) > 300 else "")
        UI.info(preview)
        return result

    def reason(self, query: str, history: List[Dict], level: int = THINK_ADAPTIVE,
               mode: str = MODE_APPROVE) -> Tuple[List[str], int]:
        """Run multi-phase reasoning. Returns (thoughts, actual_level)."""
        if level == THINK_ADAPTIVE:
            level = self.determine_depth(query)
            UI.info(f"Adaptive depth: {THINK_NAMES[level]} (level {level})")

        phases = PHASES.get(level, PHASES[THINK_STANDARD])
        UI.header(f"REASONING: {THINK_NAMES[level]} — {len(phases)} phase{'s' if len(phases) != 1 else ''}", C.BGREEN)

        thoughts = []
        accumulated = f"Query: {query}"
        backtracks = 0
        i = 0

        while i < len(phases):
            phase_name, instruction = phases[i]

            # Guided mode: user can interject between phases
            if mode == MODE_GUIDED and i > 0:
                try:
                    guidance = input(f"{C.BYELLOW}  Phase {i+1}/{len(phases)} next. Guidance (Enter to skip): {C.RST}").strip()
                    if guidance:
                        accumulated += f"\n\n[USER GUIDANCE]: {guidance}"
                except (EOFError, KeyboardInterrupt):
                    pass

            result = self.run_phase(phase_name, instruction, query, accumulated)

            # Backtracking for DEEP/EXHAUSTIVE levels
            if level >= THINK_DEEP and i > 0 and backtracks < MAX_BACKTRACK:
                if self.should_backtrack(result, phase_name, accumulated):
                    backtracks += 1
                    self.total_backtracks += 1
                    UI.warn(f"BACKTRACK from '{phase_name}' (attempt {backtracks}/{MAX_BACKTRACK})")
                    accumulated += f"\n\n[BACKTRACK: '{phase_name}' was off-track. Try different angle.]"
                    i = max(0, i - 1)
                    if thoughts:
                        thoughts.pop()
                    continue

            thoughts.append(f"[{phase_name}]\n{result}")
            accumulated += f"\n\n--- {phase_name} ---\n{result}"
            UI.progress(i + 1, len(phases), phase_name)
            i += 1

        UI.success(f"Reasoning done: {len(thoughts)} phases, {backtracks} backtracks")
        return thoughts, level


# ═══════════════════════════════════════════════════════════════════════════
#  AGENTIC EXECUTION LOOP — iterates with tools until task complete
# ═══════════════════════════════════════════════════════════════════════════

class AgenticLoop:
    """Iterative agent loop: reason → tool call → evaluate → repeat until DONE."""

    def __init__(self, session: Session, memory: Optional['MemoryManager'] = None):
        self.session = session
        self.memory = memory

    def execute(self, task: str, reasoning_summary: str, history: List[Dict],
                mode: str = MODE_APPROVE, approval_fn: Optional[Callable] = None) -> Tuple[str, List[str]]:
        """Run agentic loop. Returns (final_answer, iteration_logs)."""
        UI.header("AGENTIC EXECUTION LOOP", C.BYELLOW)
        logs = []
        tool_calls_total = 0

        for iteration in range(1, MAX_ITERATIONS + 1):
            UI.agent("Loop", f"Iteration {iteration}/{MAX_ITERATIONS}")

            context = self.session.read("CONTEXT.md")[:800]
            # Use assembled multi-level memory if available
            if self.memory:
                memory = self.memory.assemble_memory(max_chars=1000)
            else:
                memory = self.session.read("MEMORY.md")[:800]
            recent_logs = "\n".join(logs[-3:]) if logs else "(first iteration)"

            prompt = (
                f"You are an agentic executor. Iteration {iteration}/{MAX_ITERATIONS}.\n\n"
                f"TASK: {task}\n\n"
                f"REASONING SUMMARY:\n{reasoning_summary[:MAX_CONTEXT_CHARS]}\n\n"
                f"SESSION CONTEXT:\n{context}\n\n"
                f"SESSION MEMORY:\n{memory}\n\n"
                f"RECENT ACTIONS:\n{recent_logs}\n\n"
                f"AVAILABLE TOOLS:\n{self.session.tools.tools_prompt()}\n\n"
                "RESPOND WITH ONE OF:\n"
                "1. TOOL: tool_name | param1=value1 | param2=value2\n"
                "2. THINK: your reasoning\n"
                "3. DONE: your final answer\n\n"
                "For Python code:\nTOOL: python_exec\n```python\nyour code\n```\n\n"
                "Be decisive. Use DONE when you can answer."
            )

            response = llm([
                {"role": "system", "content": "You are an agentic executor. Use TOOL/THINK/DONE format."},
                {"role": "user", "content": prompt}
            ])

            UI.info(response[:400] + ("..." if len(response) > 400 else ""))

            # Check DONE
            done = extract_done_signal(response)
            if done:
                UI.success("Task complete!")
                return done, logs

            # Check THINK
            think_match = re.search(r'THINK:\s*(.*)', response, re.DOTALL)
            if think_match and not parse_tool_calls(response):
                logs.append(f"[Think {iteration}] {think_match.group(1)[:200]}")
                continue

            # Process tool calls
            tool_calls = parse_tool_calls(response)
            if tool_calls:
                for tc in tool_calls:
                    if tool_calls_total >= MAX_TOOL_CALLS:
                        UI.warn("Max tool calls reached")
                        break

                    tool = self.session.tools.get(tc["tool"])
                    if not tool:
                        log = f"Tool '{tc['tool']}' not found"
                        UI.error(log)
                        logs.append(f"[ERR] {log}")
                        continue

                    UI.tool_call(tc["tool"], str(tc["args"])[:120])

                    # Approval
                    approved = True
                    if mode == MODE_APPROVE and approval_fn:
                        approved = approval_fn(tc["tool"], str(tc["args"]))
                    elif mode in (MODE_YOLO, MODE_YOLO_N):
                        approved = True

                    if not approved:
                        UI.warn(f"Tool '{tc['tool']}' DENIED")
                        logs.append(f"[DENIED] {tc['tool']}")
                        continue

                    result = tool.execute(**tc["args"])
                    tool_calls_total += 1
                    self.session.tools.call_count += 1

                    if result.success:
                        UI.success(f"Result: {result.output[:200]}")
                        logs.append(f"[{tc['tool']}] OK: {result.output[:300]}")
                    else:
                        UI.error(f"Error: {result.error[:200]}")
                        logs.append(f"[{tc['tool']}] ERR: {result.error[:300]}")
            else:
                logs.append(f"[Iter {iteration}] {response[:300]}")

            # Guided mode: let user chirp in
            if mode == MODE_GUIDED:
                try:
                    chirp = input(f"{C.BYELLOW}  Chirp in (Enter to continue): {C.RST}").strip()
                    if chirp:
                        logs.append(f"[USER] {chirp}")
                except (EOFError, KeyboardInterrupt):
                    pass

        UI.warn("Max iterations reached")
        summary = "\n".join(logs[-5:])
        return f"Reached iteration limit. Progress so far:\n{summary}", logs


# ═══════════════════════════════════════════════════════════════════════════
#  ORCHESTRATOR — coordinates the full pipeline
# ═══════════════════════════════════════════════════════════════════════════

class Orchestrator:
    """Classification, synthesis, and state management."""

    def __init__(self, session: Session, reasoning: ReasoningEngine, loop: AgenticLoop,
                 memory: Optional[MemoryManager] = None):
        self.session = session
        self.reasoning = reasoning
        self.loop = loop
        self.memory = memory

    def classify(self, query: str) -> Dict[str, Any]:
        """Classify query with LLM + keyword fallback for small models."""
        ql = query.lower()
        # Keyword-based fallback detection
        code_kw = any(w in ql for w in ["code", "python", "function", "script", "program", "execute", "run", "compute", "calculate", "fibonacci", "algorithm"])
        tool_kw = any(w in ql for w in ["file", "create", "write", "read", "save", "delete", "list", "search", "directory", "folder", "remember", "memory", "goal"])
        simple_kw = any(w in ql for w in ["hello", "hi ", "hey", "thanks", "thank you", "bye", "how are you"])

        result = llm([
            {"role": "system", "content": (
                "Classify the user query. Reply with ALL 4 lines:\n"
                "TYPE: question\n"
                "TOOLS: no\n"
                "CODE: no\n"
                "COMPLEXITY: 2\n\n"
                "TYPE options: question, task, code, creative, conversation\n"
                "TOOLS: yes if user wants file operations, otherwise no\n"
                "CODE: yes if user wants code written or executed, otherwise no\n"
                "COMPLEXITY: 1=trivial 2=moderate 3=complex 4=very complex"
            )},
            {"role": "user", "content": f"Classify: {query[:400]}"}
        ])

        c = {
            "type": "conversation" if simple_kw else "code" if code_kw else "question",
            "tools": tool_kw,
            "code": code_kw,
            "complexity": 1 if simple_kw else 2,
        }

        # Override with LLM output where available
        for line in result.split("\n"):
            line = line.strip()
            if line.startswith("TYPE:"):
                c["type"] = line.split(":", 1)[1].strip().lower()
            elif line.startswith("TOOLS:"):
                c["tools"] = "yes" in line.lower()
            elif line.startswith("CODE:"):
                c["code"] = "yes" in line.lower()
            elif line.startswith("COMPLEXITY:"):
                try:
                    cm = re.search(r'[1-4]', line)
                    c["complexity"] = int(cm.group()) if cm else c["complexity"]
                except Exception:
                    pass
        return c

    def synthesize(self, query: str, reasoning_parts: List[str], loop_result: str,
                   classification: Dict, history: List[Dict]) -> str:
        UI.header("FINAL SYNTHESIS", C.BCYAN)

        reasoning_text = "\n\n".join(reasoning_parts)[:MAX_CONTEXT_CHARS]

        # Use assembled multi-level memory instead of just reading individual files
        if self.memory:
            assembled_mem = self.memory.assemble_memory(max_chars=1200)
        else:
            assembled_mem = self.session.read("MEMORY.md")[:600]
            goal = self.session.read("GOAL.md")[:300]
            assembled_mem = f"MEMORY:\n{assembled_mem}\n\nGOAL:\n{goal}"

        system = (
            "You are an advanced AI assistant delivering a final answer.\n\n"
            f"{assembled_mem}\n\n"
            f"Deep reasoning insights:\n{reasoning_text}\n\n"
            + (f"Agentic execution results:\n{loop_result[:1000]}\n\n" if loop_result else "")
            + "INSTRUCTIONS:\n"
            "- Deliver the single best answer\n"
            "- Be clear, precise, engaging, helpful\n"
            "- Include code/steps/structure as appropriate\n"
            "- Do NOT mention internal reasoning phases\n"
            "- Reference relevant previous conversation context when appropriate\n"
            "- If tool actions were performed, summarize results"
        )

        messages = [{"role": "system", "content": system}]
        messages.extend(history[-MAX_HISTORY_INJECT:])
        messages.append({"role": "user", "content": query})

        # Stream final answer visibly (quiet=True for clean output)
        answer = llm(messages, quiet=True)
        return answer

    def update_state(self, query: str, answer: str, turn: int,
                     classification: Optional[Dict] = None, think_level: int = THINK_STANDARD):
        ts = datetime.datetime.now().strftime("%H:%M:%S")

        # Update context (Level 5)
        ctx = self.session.read("CONTEXT.md")
        ctx += f"\n\n## Turn {turn} ({ts})\nUser: {query[:200]}\nAI: {answer[:300]}...\n"
        self.session.write("CONTEXT.md", ctx)

        prog = self.session.read("PROGRESS.md")
        prog += f"\n- [{ts}] Turn {turn} completed\n"
        self.session.write("PROGRESS.md", prog)

        if self.memory:
            # Level 1: Update conversation memory (rolling summary)
            self.memory.update_conversation_memory(turn, query, answer)

            # Level 2: Extract and store facts
            self.memory.extract_and_store_facts(query, answer)

            # Level 3: Record detailed episode
            self.memory.record_episode(
                turn, query, answer,
                classification or {},
                think_level
            )
        else:
            # Fallback: old-style inline memory extraction
            mem_update = llm([
                {"role": "system", "content": (
                    "You decide if a conversation contains important facts to remember.\n"
                    "Important: names, preferences, decisions, project details, goals.\n"
                    "NOT important: greetings, simple math, small talk, trivial Q&A.\n\n"
                    "If important, output the fact as a short phrase.\n"
                    "If NOT important, output exactly: NONE"
                )},
                {"role": "user", "content": f"User said: {query[:200]}\nAI replied: {answer[:200]}\n\nIs there a fact to remember? Reply with the fact or NONE."}
            ])
            mem_clean = mem_update.strip()
            is_trivial = (
                len(mem_clean) < 8
                or mem_clean.replace(".", "").replace(",", "").isdigit()
                or "NONE" in mem_clean.upper()
            )
            if not is_trivial:
                self.session.append("MEMORY.md", f"\n- [{ts}] {mem_update.strip()}\n")
                UI.memory_msg("Session memory updated")


# ═══════════════════════════════════════════════════════════════════════════
#  AGENTIC CHAT — the main interface
# ═══════════════════════════════════════════════════════════════════════════

class AgenticChat:
    """The masterpiece. Multi-level reasoning, tools, memory, user control."""

    def __init__(self):
        self.session = Session()
        self.memory = MemoryManager(self.session)
        self.reasoning = ReasoningEngine(self.session, self.memory)
        self.loop = AgenticLoop(self.session, self.memory)
        self.orchestrator = Orchestrator(self.session, self.reasoning, self.loop, self.memory)

        self.history: List[Dict[str, str]] = []
        self.think_level = DEFAULT_THINK_LEVEL
        self.mode = DEFAULT_MODE
        self.yolo_remaining = 0
        self.turn_count = 0

    def get_approval(self, tool_name: str, args_str: str) -> bool:
        if self.mode == MODE_YOLO:
            return True
        if self.mode == MODE_YOLO_N and self.yolo_remaining > 0:
            return True
        print(f"\n{C.BYELLOW}  🔒 Tool call needs approval:{C.RST}")
        print(f"{C.YELLOW}     Tool: {tool_name}")
        print(f"     Args: {args_str[:300]}{C.RST}")
        try:
            choice = input(f"{C.BYELLOW}  Approve? [y/n/yolo/yolo N]: {C.RST}").strip().lower()
            if choice == "yolo":
                self.mode = MODE_YOLO
                UI.success("Switched to YOLO mode!")
                return True
            if choice.startswith("yolo "):
                try:
                    n = int(choice.split()[1])
                    self.mode = MODE_YOLO_N
                    self.yolo_remaining = n
                    UI.success(f"YOLO for {n} rounds!")
                    return True
                except ValueError:
                    pass
            return choice in ("y", "yes")
        except (EOFError, KeyboardInterrupt):
            return False

    def handle_command(self, cmd: str) -> bool:
        parts = cmd.split(maxsplit=1)
        command = parts[0].lower()
        arg = parts[1] if len(parts) > 1 else ""

        handlers = {
            "/help": self._cmd_help,
            "/yolo": lambda: self._cmd_yolo(arg),
            "/approve": self._cmd_approve,
            "/guided": self._cmd_guided,
            "/think": lambda: self._cmd_think(arg),
            "/memory": lambda: self._cmd_show_file("MEMORY.md"),
            "/goal": lambda: self._cmd_goal(arg),
            "/context": lambda: self._cmd_show_file("CONTEXT.md"),
            "/plan": lambda: self._cmd_show_file("PLAN.md"),
            "/progress": lambda: self._cmd_show_file("PROGRESS.md"),
            "/scratch": lambda: self._cmd_scratch(arg),
            "/conversation": self._cmd_conversation,
            "/episodes": self._cmd_episodes,
            "/search": lambda: self._cmd_search_memory(arg),
            "/tools": self._cmd_tools,
            "/files": self._cmd_files,
            "/session": self._cmd_session,
            "/history": self._cmd_history,
            "/clear": self._cmd_clear,
            "/save": self._cmd_save,
            "/load": lambda: self._cmd_load(arg),
            "/sessions": self._cmd_list_sessions,
            "/status": self._cmd_status,
            "/verbose": self._cmd_verbose,
        }

        handler = handlers.get(command)
        if handler:
            handler()
            return True
        return False

    def _cmd_help(self):
        w = 62
        print(f"\n{C.BCYAN}{C.BOLD}  ╔{'═' * w}╗")
        print(f"  ║{'AGENTIC CHAT COMMANDS':^{w}}║")
        print(f"  ╠{'═' * w}╣")
        cmds = [
            ("MODES", ""),
            ("/yolo", "Auto-approve all tool calls"),
            ("/yolo N", "Auto-approve next N rounds"),
            ("/approve", "Require approval (default)"),
            ("/guided", "Interject between phases"),
            ("", ""),
            ("THINKING", ""),
            ("/think LEVEL", "quick/standard/deep/exhaustive/adaptive"),
            ("", ""),
            ("MEMORY (5 levels)", ""),
            ("/memory", "View factual memory (key facts)"),
            ("/conversation", "View conversation memory (rolling)"),
            ("/episodes", "View episode log (per-turn details)"),
            ("/search QUERY", "Search across all memory levels"),
            ("/goal [text]", "View/set goal"),
            ("/context", "View context"),
            ("/scratch [txt]", "View/write scratch pad"),
            ("", ""),
            ("SESSION", ""),
            ("/plan", "View execution plan"),
            ("/progress", "View progress"),
            ("/tools", "List tools"),
            ("/files", "List workspace files"),
            ("/session", "Session info"),
            ("/history", "Conversation history"),
            ("/status", "Full status (with memory levels)"),
            ("/save", "Save session"),
            ("/load [id]", "Load a previous session"),
            ("/sessions", "List saved sessions"),
            ("/clear", "Clear history"),
            ("/verbose", "Toggle verbose LLM output"),
            ("", ""),
            ("exit/quit/bye", "End session"),
        ]
        for name, desc in cmds:
            if not name and not desc:
                print(f"  ║{' ' * w}║")
            elif not desc:
                print(f"  ║  {C.BYELLOW}{name:<{w-2}}{C.BCYAN}{C.BOLD}║")
            else:
                print(f"  ║  {C.BWHITE}{name:<16}{C.RST}{C.DIM}{desc:<{w-18}}{C.BCYAN}{C.BOLD}║")
        print(f"  ╚{'═' * w}╝{C.RST}")

    def _cmd_yolo(self, arg):
        if arg and arg.isdigit():
            self.yolo_remaining = int(arg)
            self.mode = MODE_YOLO_N
            UI.success(f"YOLO mode: auto-approve next {self.yolo_remaining} rounds")
        else:
            self.mode = MODE_YOLO
            UI.success("YOLO mode: ALL tool calls auto-approved")

    def _cmd_approve(self):
        self.mode = MODE_APPROVE
        UI.success("Approval mode: tool calls require confirmation")

    def _cmd_guided(self):
        self.mode = MODE_GUIDED
        UI.success("Guided mode: interject between reasoning phases")

    def _cmd_think(self, arg):
        level_map = {"quick": 1, "standard": 2, "deep": 3, "exhaustive": 4, "adaptive": 0,
                     "1": 1, "2": 2, "3": 3, "4": 4, "0": 0}
        if arg.lower() in level_map:
            self.think_level = level_map[arg.lower()]
            UI.success(f"Thinking: {THINK_NAMES[self.think_level]}")
        else:
            UI.kv("Current", THINK_NAMES[self.think_level])
            UI.info("Options: quick(1)  standard(2)  deep(3)  exhaustive(4)  adaptive(0)")

    def _cmd_show_file(self, name):
        content = self.session.read(name)
        if content.strip():
            UI.box(content[:2000])
        else:
            UI.info(f"{name} is empty")

    def _cmd_goal(self, arg):
        if arg:
            self.session.write("GOAL.md", f"# Current Goal\n\n{arg}\n")
            UI.success(f"Goal set: {arg}")
        else:
            self._cmd_show_file("GOAL.md")

    def _cmd_scratch(self, arg):
        if arg:
            self.session.write("SCRATCH.md", arg)
            UI.success("Scratch pad updated")
        else:
            self._cmd_show_file("SCRATCH.md")

    def _cmd_tools(self):
        for t in self.session.tools.list_all():
            print(f"  {C.BYELLOW}🔧 {t['name']:<16}{C.RST} {t['desc']}  {C.DIM}({t['params']}){C.RST}")

    def _cmd_files(self):
        tool = self.session.tools.get("list_files")
        if tool:
            result = tool.execute(path=".")
            print(result.output)

    def _cmd_session(self):
        UI.box(f"Session:    {self.session.id}\n"
               f"Workspace:  {self.session.workspace}\n"
               f"Turns:      {self.turn_count}\n"
               f"Thinking:   {THINK_NAMES[self.think_level]}\n"
               f"Mode:       {self.mode}\n"
               f"Tool calls: {self.session.tools.call_count}")

    def _cmd_history(self):
        if not self.history:
            UI.info("No history yet")
            return
        for msg in self.history[-20:]:
            role = msg["role"]
            content = msg["content"][:200]
            color = C.BCYAN if role == "assistant" else C.BWHITE
            print(f"  {color}[{role:>9}] {content}{'...' if len(msg['content']) > 200 else ''}{C.RST}")

    def _cmd_clear(self):
        self.history = []
        UI.success("History cleared")

    def _cmd_save(self):
        state = {
            "id": self.session.id,
            "history": self.history,
            "think_level": self.think_level,
            "mode": self.mode,
            "turn_count": self.turn_count,
            "saved_at": datetime.datetime.now().isoformat(),
        }
        self.session.write("session_state.json", json.dumps(state, indent=2))
        UI.success(f"Session saved: {self.session.id}")

    def _auto_save(self):
        """Silent auto-save of session state (no UI output)."""
        state = {
            "id": self.session.id,
            "history": self.history,
            "think_level": self.think_level,
            "mode": self.mode,
            "turn_count": self.turn_count,
            "saved_at": datetime.datetime.now().isoformat(),
        }
        self.session.write("session_state.json", json.dumps(state, indent=2))

    def _cmd_load(self, session_id: str):
        """Load a previous session by ID."""
        if not session_id:
            UI.info("Usage: /load <session_id>")
            UI.info("Use /sessions to list available sessions")
            return
        session_dir = os.path.join(SESSIONS_DIR, session_id)
        state_file = os.path.join(session_dir, "session_state.json")
        if not os.path.exists(state_file):
            UI.error(f"Session not found: {session_id}")
            return
        try:
            with open(state_file, "r", encoding="utf-8") as f:
                state = json.load(f)
            # Re-init with loaded session
            self.session = Session(session_id)
            self.memory = MemoryManager(self.session)
            self.reasoning = ReasoningEngine(self.session, self.memory)
            self.loop = AgenticLoop(self.session, self.memory)
            self.orchestrator = Orchestrator(self.session, self.reasoning, self.loop, self.memory)
            self.history = state.get("history", [])
            self.think_level = state.get("think_level", DEFAULT_THINK_LEVEL)
            self.mode = state.get("mode", DEFAULT_MODE)
            self.turn_count = state.get("turn_count", 0)
            UI.success(f"Loaded session: {session_id} ({self.turn_count} turns, {len(self.history)} msgs)")
        except Exception as e:
            UI.error(f"Failed to load: {e}")

    def _cmd_list_sessions(self):
        """List available saved sessions."""
        if not os.path.exists(SESSIONS_DIR):
            UI.info("No sessions directory")
            return
        sessions = []
        for entry in sorted(os.listdir(SESSIONS_DIR), reverse=True):
            sdir = os.path.join(SESSIONS_DIR, entry)
            sfile = os.path.join(sdir, "session_state.json")
            if os.path.isdir(sdir) and os.path.exists(sfile):
                try:
                    with open(sfile, "r") as f:
                        s = json.load(f)
                    sessions.append((entry, s.get("turn_count", 0), s.get("saved_at", "?")))
                except Exception:
                    sessions.append((entry, "?", "?"))
        if not sessions:
            UI.info("No saved sessions found")
            return
        print(f"\n  {C.BCYAN}{'ID':<40} {'Turns':<8} {'Saved'}{C.RST}")
        print(f"  {'─'*60}")
        for sid, turns, saved in sessions[:20]:
            print(f"  {C.BWHITE}{sid:<40}{C.RST} {turns:<8} {C.DIM}{saved}{C.RST}")
        print(f"\n  {C.DIM}Use /load <id> to resume a session{C.RST}")

    def _cmd_status(self):
        mode_str = self.mode
        if self.mode == MODE_YOLO_N:
            mode_str += f" ({self.yolo_remaining} remaining)"
        UI.header("STATUS", C.BCYAN)
        UI.kv("Session", self.session.id)
        UI.kv("Workspace", self.session.workspace)
        UI.kv("Turns", str(self.turn_count))
        UI.kv("Thinking", THINK_NAMES[self.think_level])
        UI.kv("Mode", mode_str)
        UI.kv("History", f"{len(self.history)} messages")
        UI.kv("Tools Used", str(self.session.tools.call_count))
        UI.kv("Backtracks", str(self.reasoning.total_backtracks))
        UI.kv("Verbose", str(VERBOSE))
        # Show memory levels
        print(f"\n  {C.BBLUE}{C.BOLD}Memory Levels:{C.RST}")
        for level, fname in MEMORY_FILES.items():
            content = self.session.read(fname)
            size = len(content)
            lines = content.count("\n")
            print(f"  {C.CYAN}  L{list(MEMORY_FILES.keys()).index(level)+1} {level:<14}{C.RST} {fname:<18} {size:>5}B  {lines:>3} lines")
        # Show recent facts
        memory = self.session.read("MEMORY.md")
        mem_lines = [l for l in memory.split("\n") if l.strip().startswith("- ")]
        if mem_lines:
            print(f"\n  {C.BBLUE}Recent Facts:{C.RST}")
            for l in mem_lines[-5:]:
                print(f"  {C.DIM}{l}{C.RST}")
        # Show recent conversation
        conv = self.session.read("CONVERSATION.md")
        conv_lines = [l for l in conv.split("\n") if l.strip().startswith("- [")]
        if conv_lines:
            print(f"\n  {C.BBLUE}Recent Conversation:{C.RST}")
            for l in conv_lines[-3:]:
                print(f"  {C.DIM}{l}{C.RST}")

    def _cmd_episodes(self):
        """Show recent episode log entries."""
        episodes = self.session.read("EPISODES.md")
        if not episodes.strip() or "Detailed Turn Records" in episodes and len(episodes) < 80:
            UI.info("No episodes recorded yet")
            return
        # Show last 5 episodes
        sections = episodes.split("### Turn ")
        if len(sections) <= 1:
            UI.info("No episodes recorded yet")
            return
        UI.header("RECENT EPISODES", C.BBLUE)
        for section in sections[-5:]:
            if section.strip():
                print(f"  {C.DIM}### Turn {section[:300]}{C.RST}")
                UI.divider()

    def _cmd_conversation(self):
        """Show conversation memory (rolling summary)."""
        conv = self.session.read("CONVERSATION.md")
        if "No conversations yet" in conv:
            UI.info("No conversation memory yet")
        else:
            UI.box(conv[:2000])

    def _cmd_search_memory(self, query: str):
        """Search across all memory levels."""
        if not query:
            UI.info("Usage: /search <query>")
            return
        results = self.memory.search_memories(query)
        if results:
            UI.header("MEMORY SEARCH RESULTS", C.BBLUE)
            print(f"  {results}")
        else:
            UI.info("No matching memories found")

    def _cmd_verbose(self):
        global VERBOSE
        VERBOSE = not VERBOSE
        UI.success(f"Verbose mode: {'ON' if VERBOSE else 'OFF'}")

    # --- Main Processing Pipeline ---
    def process_turn(self, user_input: str) -> str:
        self.turn_count += 1

        if self.mode == MODE_YOLO_N:
            self.yolo_remaining -= 1
            if self.yolo_remaining <= 0:
                self.mode = MODE_APPROVE
                UI.info("YOLO rounds exhausted -> approval mode")

        self.history.append({"role": "user", "content": user_input})

        # PHASE 1: Classify
        UI.subheader("Analyzing...")
        classification = self.orchestrator.classify(user_input)
        UI.info(f"Type: {classification['type']} | Complexity: {classification['complexity']} | Tools: {classification['tools']}")

        # PHASE 2: Reason
        thoughts, actual_level = self.reasoning.reason(
            user_input, self.history, self.think_level, self.mode
        )
        reasoning_summary = "\n\n".join(thoughts)

        # PHASE 3: Agentic Loop (if tools/code needed)
        loop_result = ""
        if classification.get("tools") or classification.get("code"):
            loop_result, loop_logs = self.loop.execute(
                user_input, reasoning_summary, self.history,
                self.mode, self.get_approval
            )

        # PHASE 4: Synthesize
        final_answer = self.orchestrator.synthesize(
            user_input, thoughts, loop_result,
            classification, self.history
        )

        # PHASE 5: Update State (with classification + level for episodic memory)
        self.orchestrator.update_state(
            user_input, final_answer, self.turn_count,
            classification=classification, think_level=actual_level
        )

        # PHASE 6: Auto-save session every N turns
        if self.turn_count % AUTO_SAVE_INTERVAL == 0:
            self._auto_save()

        # Present
        print(f"\n{C.BWHITE}{C.BOLD}  {'━' * (TERMINAL_WIDTH - 4)}")
        print(f"  ANSWER")
        print(f"  {'━' * (TERMINAL_WIDTH - 4)}{C.RST}\n")
        print(f"  {final_answer}\n")
        UI.divider("═")

        self.history.append({"role": "assistant", "content": final_answer})
        return final_answer

    # --- Main Loop ---
    def run(self):
        UI.banner()
        print(f"{C.DIM}  Session:   {self.session.id}")
        print(f"  Workspace: {self.session.workspace}")
        print(f"  Thinking:  {THINK_NAMES[self.think_level]} | Mode: {self.mode}")
        print(f"  Type {C.BCYAN}/help{C.DIM} for commands{C.RST}\n")

        while True:
            try:
                user_input = input(f"\n{C.BWHITE}{C.BOLD}  You > {C.RST}").strip()

                if not user_input:
                    continue

                if user_input.lower() in {"exit", "quit", "bye"}:
                    self._cmd_save()
                    print(f"\n{C.BCYAN}  Session saved. Goodbye!{C.RST}\n")
                    break

                if user_input.startswith("/"):
                    if self.handle_command(user_input):
                        continue
                    UI.warn(f"Unknown command: {user_input.split()[0]}. Type /help")
                    continue

                self.process_turn(user_input)

            except KeyboardInterrupt:
                print(f"\n{C.BCYAN}  Interrupted. Type 'exit' to save & quit.{C.RST}")
            except Exception as e:
                UI.error(f"{e}")
                if VERBOSE:
                    traceback.print_exc()


# ═══════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    for d in [SESSIONS_DIR, TOOLS_DIR, TESTS_DIR]:
        os.makedirs(d, exist_ok=True)
    AgenticChat().run()