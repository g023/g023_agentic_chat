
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

# Fix Windows terminal encoding for Unicode/emoji output
if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

import _new_ollama
from _new_ollama import llm_stream

# ═══════════════════════════════════════════════════════════════════════════
#  GLOBAL CONFIGURATION — Easy access, tweak as needed
# ═══════════════════════════════════════════════════════════════════════════

VERSION = "4.0.0"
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
GLOBAL_MEMORY_DIR = os.path.join(BASE_DIR, "agentic_memory")

# --- Limits ---
MAX_ITERATIONS      = 1   # Max agentic loop iterations per turn
MAX_TOOL_CALLS      = 1255   # Max tool calls per turn
MAX_BACKTRACK       = 8    # Max backtrack attempts in reasoning
MAX_FILE_SIZE       = 1_048_576  # 1MB
PYTHON_EXEC_TIMEOUT = 30   # Seconds for code execution
MAX_CONTEXT_CHARS   = 8000 # Max chars of context/memory to inject
MAX_HISTORY_INJECT  = 10   # Max recent history messages to inject
AUTO_SAVE_INTERVAL  = 1    # Auto-save session every N turns
SHELL_EXEC_TIMEOUT  = 15   # Seconds for shell command execution

# --- Memory Architecture (v3.0) ---
MEMORY_BUDGET              = 16000   # Max chars for assembled memory
COMPACTION_TOKEN_THRESHOLD = 8000   # Trigger compaction when conversation exceeds this
COMPACTION_KEEP_RECENT     = 15     # Keep this many recent raw entries after compaction
IMPORTANCE_DECAY_RATE      = 0.95   # Decay factor for aging memories
MEMORY_ARCHIVE_THRESHOLD   = 0.3    # Archive entries below this importance score

# --- Display ---
VERBOSE = True             # Show raw LLM streaming for internal calls
TERMINAL_WIDTH = min(shutil.get_terminal_size((80, 20)).columns, 100)


# ═══════════════════════════════════════════════════════════════════════════
#  DYNAMIC CONFIG — replaces hardcoded vars, agent-modifiable at runtime
# ═══════════════════════════════════════════════════════════════════════════

class Config:
    """Dynamic configuration system. All settings stored as key-value pairs.
    Agents can read/write via python_exec. File-backed persistence."""

    _data = {}
    _defaults = {
        "version": VERSION,
        "max_iterations": MAX_ITERATIONS,
        "max_tool_calls": MAX_TOOL_CALLS,
        "max_backtrack": MAX_BACKTRACK,
        "max_file_size": MAX_FILE_SIZE,
        "python_exec_timeout": PYTHON_EXEC_TIMEOUT,
        "max_context_chars": MAX_CONTEXT_CHARS,
        "max_history_inject": MAX_HISTORY_INJECT,
        "auto_save_interval": AUTO_SAVE_INTERVAL,
        "shell_exec_timeout": SHELL_EXEC_TIMEOUT,
        "memory_budget": MEMORY_BUDGET,
        "compaction_token_threshold": COMPACTION_TOKEN_THRESHOLD,
        "compaction_keep_recent": COMPACTION_KEEP_RECENT,
        "importance_decay_rate": IMPORTANCE_DECAY_RATE,
        "memory_archive_threshold": MEMORY_ARCHIVE_THRESHOLD,
        "default_think_level": DEFAULT_THINK_LEVEL,
        "default_mode": DEFAULT_MODE,
        "verbose": VERBOSE,
    }

    @classmethod
    def _ensure_defaults(cls):
        for k, v in cls._defaults.items():
            if k not in cls._data:
                cls._data[k] = v

    @classmethod
    def get(cls, key, default=None):
        cls._ensure_defaults()
        return cls._data.get(key, default)

    @classmethod
    def set(cls, key, value):
        cls._ensure_defaults()
        if value is None and key in cls._data:
            del cls._data[key]
        else:
            cls._data[key] = value

    @classmethod
    def all(cls):
        cls._ensure_defaults()
        return dict(cls._data)

    @classmethod
    def save(cls, filepath=None):
        cls._ensure_defaults()
        if filepath is None:
            filepath = os.path.join(GLOBAL_MEMORY_DIR, "CONFIG.json")
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(cls._data, f, indent=2, default=str)

    @classmethod
    def load(cls, filepath=None):
        if filepath is None:
            filepath = os.path.join(GLOBAL_MEMORY_DIR, "CONFIG.json")
        if os.path.exists(filepath):
            with open(filepath, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                cls._data.update(loaded)
        cls._ensure_defaults()

    @classmethod
    def reset(cls):
        cls._data = {}
        cls._ensure_defaults()


# ═══════════════════════════════════════════════════════════════════════════
#  PYTHON-FIRST PROMPT — core agent instruction for file/code operations
# ═══════════════════════════════════════════════════════════════════════════

PYTHON_FIRST_PROMPT = """You are an expert Python developer working in your project directory.
You solve ALL tasks by writing and running Python code.

YOUR PRIMARY TOOL: python_exec
Use it for EVERYTHING:
- Creating files: open("file.py", "w").write(code)
- Reading files: print(open("file.py").read())
- Running programs: subprocess.run([sys.executable, "my_file.py"])
- File operations: os.listdir(), os.makedirs(), shutil.*
- Computation: any Python code
- Testing: run files and check output

YOUR WORKSPACE: You are in your project directory. All file paths are relative.
STAY IN YOUR DIRECTORY. Do not access files outside your workspace.

CRITICAL RULES:
1. Use python_exec for EVERYTHING — writing files, running code, reading files
2. Write files using Python's open() — this avoids context window limits
3. Test your code immediately after creating it
4. If something fails, debug it with Python
5. Build complex answers iteratively in files

TOOL FORMAT:
TOOL: python_exec
```python
# Your Python code here
```

EXAMPLES:

Create a .py file:
TOOL: python_exec
```python
with open("calculator.py", "w") as f:
    f.write('''
def add(a, b): return a + b
def sub(a, b): return a - b
if __name__ == "__main__":
    print(add(2, 3))
''')
print("Created calculator.py")
```

Test a file you created:
TOOL: python_exec
```python
import subprocess, sys
r = subprocess.run([sys.executable, "calculator.py"], capture_output=True, text=True)
print("STDOUT:", r.stdout)
if r.stderr: print("STDERR:", r.stderr)
print("EXIT:", r.returncode)
```

Read a file:
TOOL: python_exec
```python
print(open("calculator.py").read())
```

List files:
TOOL: python_exec
```python
import os
for f in os.listdir("."):
    info = "DIR" if os.path.isdir(f) else f"{os.path.getsize(f)}B"
    print(f"  {info:>8}  {f}")
```

Build an answer in a file (for long outputs):
TOOL: python_exec
```python
with open("OUTPUT.md", "a") as f:
    f.write("## Section: Results\\n\\n")
    f.write("The analysis shows...\\n\\n")
```

When you're done: DONE: <summary of what you accomplished>
To think first: THINK: <your reasoning>
"""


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
        """Generate tool listing with examples for key tools."""
        # Priority tools shown first with examples
        priority_tools = ["python_exec", "write_file", "read_file", "list_files",
                          "append_file", "run_shell", "search_files"]
        other_tools = [n for n in self.tools if n not in priority_tools]

        lines = [
            "TOOL FORMAT: TOOL: tool_name | param1=value1 | param2=value2",
            "",
            "=== KEY TOOLS (use these!) ===",
        ]
        for name in priority_tools:
            t = self.tools.get(name)
            if t:
                lines.append(f"  {t.name} — {t.description} | Params: {t.params}")

        # Concrete examples
        lines.append("")
        lines.append("=== EXAMPLES ===")
        lines.append("To CREATE a .py file:")
        lines.append('TOOL: write_file | path=my_tool.py | content=def hello():\n    print("hello")\n')
        lines.append("")
        lines.append("To CREATE a .py file with LONG code, use a code block:")
        lines.append("TOOL: write_file | path=my_tool.py")
        lines.append("```python")
        lines.append("def my_function():")
        lines.append('    print("hello world")')
        lines.append("```")
        lines.append("")
        lines.append("To RUN Python code:")
        lines.append("TOOL: python_exec")
        lines.append("```python")
        lines.append("print(2 + 2)")
        lines.append("```")
        lines.append("")
        lines.append("To RUN a .py file you created:")
        lines.append("TOOL: python_exec")
        lines.append("```python")
        lines.append("import subprocess, sys")
        lines.append('result = subprocess.run([sys.executable, "my_tool.py"], capture_output=True, text=True)')
        lines.append("print(result.stdout)")
        lines.append("if result.stderr: print('STDERR:', result.stderr)")
        lines.append("```")
        lines.append("")

        lines.append("=== OTHER TOOLS ===")
        for name in other_tools:
            t = self.tools.get(name)
            if t:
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

        # ═══ v3.0 ENHANCED TOOLS ═══

        def create_directory(path: str = "") -> str:
            full = self._safe_path(path)
            os.makedirs(full, exist_ok=True)
            return f"Directory created: {path}"

        def move_file(source: str = "", destination: str = "") -> str:
            src = self._safe_path(source)
            dst = self._safe_path(destination)
            if not os.path.exists(src):
                raise FileNotFoundError(f"Source not found: {source}")
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(src, dst)
            return f"Moved: {source} -> {destination}"

        def file_info(path: str = "") -> str:
            full = self._safe_path(path)
            if not os.path.exists(full):
                raise FileNotFoundError(f"Not found: {path}")
            stat = os.stat(full)
            is_dir = os.path.isdir(full)
            info_lines = [
                f"Path: {path}",
                f"Type: {'directory' if is_dir else 'file'}",
                f"Size: {stat.st_size} bytes",
                f"Modified: {datetime.datetime.fromtimestamp(stat.st_mtime).isoformat()}",
                f"Created: {datetime.datetime.fromtimestamp(stat.st_ctime).isoformat()}",
            ]
            if not is_dir:
                ext = os.path.splitext(path)[1]
                info_lines.append(f"Extension: {ext or '(none)'}")
            return "\n".join(info_lines)

        def file_replace(path: str = "", old: str = "", new: str = "") -> str:
            full = self._safe_path(path)
            if not os.path.exists(full):
                raise FileNotFoundError(f"Not found: {path}")
            with open(full, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
            count = content.count(old)
            if count == 0:
                return f"No occurrences of '{old[:50]}' found in {path}"
            content = content.replace(old, new)
            with open(full, "w", encoding="utf-8") as f:
                f.write(content)
            return f"Replaced {count} occurrence(s) in {path}"

        def file_insert(path: str = "", line: str = "1", content: str = "") -> str:
            full = self._safe_path(path)
            if not os.path.exists(full):
                raise FileNotFoundError(f"Not found: {path}")
            with open(full, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
            line_num = max(1, int(line)) - 1
            lines.insert(line_num, content + "\n")
            with open(full, "w", encoding="utf-8") as f:
                f.writelines(lines)
            return f"Inserted at line {line_num + 1} in {path}"

        def run_shell(command: str = "") -> str:
            """Execute a shell command in the workspace directory."""
            if not command.strip():
                return "ERROR: No command provided"
            # Safety: block obviously dangerous commands
            dangerous = ["rm -rf /", "format c:", "del /f /s /q c:", "mkfs"]
            for d in dangerous:
                if d.lower() in command.lower():
                    return f"ERROR: Blocked dangerous command pattern: {d}"
            try:
                result = subprocess.run(
                    command, shell=True, capture_output=True, text=True,
                    timeout=SHELL_EXEC_TIMEOUT, cwd=ws,
                )
                out = result.stdout
                if result.stderr:
                    out += f"\n[STDERR] {result.stderr}"
                if result.returncode != 0:
                    out += f"\n[EXIT CODE: {result.returncode}]"
                return out.strip() if out.strip() else "(executed, no output)"
            except subprocess.TimeoutExpired:
                return "ERROR: Command timed out"
            except Exception as e:
                return f"ERROR: {e}"

        def plan_read() -> str:
            return read_file("PLAN.md")

        def plan_write(content: str = "") -> str:
            return write_file("PLAN.md", content)

        def task_decompose(task: str = "") -> str:
            """Write a structured task decomposition to PLAN.md."""
            plan_content = (
                f"# Execution Plan\n\n"
                f"## Task: {task}\n"
                f"**Status**: in_progress\n"
                f"**Created**: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                f"## Subtasks\n"
                f"(Use python_exec or plan_write to add detailed subtasks)\n"
            )
            return write_file("PLAN.md", plan_content)

        def global_memory_read(category: str = "INSIGHTS") -> str:
            """Read a global memory category (INSIGHTS, USER_PREFS, BENCHMARKS, SKILLS, ISSUES, STRENGTHS, WEAKNESSES, TOOLS_LOG)."""
            gm_dir = GLOBAL_MEMORY_DIR
            fname = os.path.join(gm_dir, f"{category.upper()}.md")
            if os.path.exists(fname):
                with open(fname, "r", encoding="utf-8", errors="replace") as f:
                    return f.read()
            return f"(Global memory category '{category}' not found)"

        def global_memory_write(category: str = "INSIGHTS", content: str = "") -> str:
            """Append to a global memory category."""
            gm_dir = GLOBAL_MEMORY_DIR
            os.makedirs(gm_dir, exist_ok=True)
            fname = os.path.join(gm_dir, f"{category.upper()}.md")
            ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with open(fname, "a", encoding="utf-8") as f:
                f.write(f"\n- [{ts}] {content}\n")
            return f"Added to global {category}"

        def global_memory_search(query: str = "") -> str:
            """Search across all global memory files."""
            gm_dir = GLOBAL_MEMORY_DIR
            if not os.path.exists(gm_dir):
                return "No global memory directory found."
            results = []
            for fname in os.listdir(gm_dir):
                if fname.endswith(".md"):
                    fpath = os.path.join(gm_dir, fname)
                    with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                        for i, line in enumerate(f, 1):
                            if query.lower() in line.lower():
                                results.append(f"[{fname}:{i}] {line.strip()[:150]}")
                                if len(results) >= 30:
                                    return "\n".join(results)
            return "\n".join(results) if results else "No matching global memories found."

        def archive_read() -> str:
            return read_file("ARCHIVE.md")

        def task_context_read() -> str:
            return read_file("TASK_CONTEXT.md")

        def task_context_write(content: str = "") -> str:
            return write_file("TASK_CONTEXT.md", content)

        def summary_read() -> str:
            return read_file("L0_SUMMARY.md")

        r(Tool("create_directory",    "Create a directory (and parents)",      "path",                    create_directory))
        r(Tool("move_file",           "Move or rename a file",                "source, destination",     move_file))
        r(Tool("file_info",           "Get file metadata (size, dates, type)","path",                    file_info))
        r(Tool("file_replace",        "Find and replace text in a file",      "path, old, new",          file_replace))
        r(Tool("file_insert",         "Insert content at a specific line",    "path, line, content",     file_insert))
        r(Tool("run_shell",           "Execute a shell command in workspace", "command",                 run_shell))
        r(Tool("plan_read",           "Read the structured execution plan",   "(none)",                  plan_read))
        r(Tool("plan_write",          "Write/update the execution plan",      "content",                 plan_write))
        r(Tool("task_decompose",      "Create a task decomposition plan",     "task",                    task_decompose))
        r(Tool("global_memory_read",  "Read global cross-session memory",     "category",                global_memory_read))
        r(Tool("global_memory_write", "Write to global cross-session memory", "category, content",       global_memory_write))
        r(Tool("global_memory_search","Search all global memory",             "query",                   global_memory_search))
        r(Tool("archive_read",        "Read archived/pruned memories",        "(none)",                  archive_read))
        r(Tool("task_context_read",   "Read saved task context (pause/resume)","(none)",                 task_context_read))
        r(Tool("task_context_write",  "Save task context for later resumption","content",                task_context_write))
        r(Tool("summary_read",        "Read L0 compressed history summary",   "(none)",                  summary_read))


# ═══════════════════════════════════════════════════════════════════════════
#  TOOL CALL PARSER — robust multi-format parsing for small models
# ═══════════════════════════════════════════════════════════════════════════

def parse_tool_calls(text: str) -> List[Dict[str, Any]]:
    """
    Extract tool calls from agent output. Supports multiple formats for robustness
    with small LLMs that produce varied output formats.

    Formats supported:
      Format 1: TOOL: name | param1=value1 | param2=value2 (single line)
      Format 2: TOOL_CALL: name(param1="value1", param2="value2")
      Format 3: TOOL: python_exec followed by ```python code block ```
      Format 4: TOOL: name key=value (no pipes, fallback)
      Format 5: TOOL: write_file | path=X followed by ``` code block ``` (multi-line content)
      Format 6: TOOL: name | ... | content=triple-quoted-string (triple-quoted multi-line)
    """
    calls = []
    seen = set()  # Deduplicate by (tool, repr(args))

    def _add_call(tool: str, args: dict):
        key = (tool, repr(sorted(args.items())))
        if key not in seen:
            seen.add(key)
            calls.append({"tool": tool, "args": args})

    # Format 6: Triple-quoted content: TOOL: name | ... | content="""...""" or content='''...'''
    for m in re.finditer(
        r'(?:TOOL|Tool|tool):\s*(\w+)\s*\|(.+?)\|\s*content\s*=\s*(?:"{3}|\'{3})\s*\n(.*?)(?:"{3}|\'{3})',
        text, re.DOTALL | re.IGNORECASE
    ):
        name = m.group(1)
        args = {}
        for pair in m.group(2).split("|"):
            pair = pair.strip()
            if "=" in pair:
                k, v = pair.split("=", 1)
                args[k.strip()] = v.strip().strip('"').strip("'")
        args["content"] = m.group(3).strip()
        _add_call(name, args)

    # Format 5: write_file/append_file with path, followed by code block for content
    for m in re.finditer(
        r'(?:TOOL|Tool|tool):\s*(write_file|append_file)\s*\|\s*path\s*=\s*(\S+?)\s*(?:\|[^\n]*)?\n\s*```[^\n]*\n(.*?)```',
        text, re.DOTALL | re.IGNORECASE
    ):
        name = m.group(1)
        path = m.group(2).strip().strip('"').strip("'")
        content = m.group(3).strip()
        _add_call(name, {"path": path, "content": content})

    # Format 3: TOOL: python_exec followed by ```python ... ``` (case-insensitive)
    for m in re.finditer(
        r'(?:TOOL|Tool|tool):\s*python_exec\s*\n\s*```[^\n]*\n(.*?)```',
        text, re.DOTALL | re.IGNORECASE
    ):
        _add_call("python_exec", {"code": m.group(1).strip()})

    # Format 1: TOOL: name | key=value | key=value (single line, case-insensitive)
    for m in re.finditer(r'(?:TOOL|Tool|tool):\s*(\w+)\s*\|(.+?)(?:\n|$)', text, re.IGNORECASE):
        name = m.group(1)
        # Skip if this line is followed by a code block (handled by Format 5)
        line_end_pos = m.end()
        remaining = text[line_end_pos:line_end_pos + 20].strip()
        if remaining.startswith("```"):
            continue
        args = {}
        for pair in m.group(2).split("|"):
            pair = pair.strip()
            if "=" in pair:
                k, v = pair.split("=", 1)
                args[k.strip()] = v.strip().strip('"').strip("'")
        _add_call(name, args)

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
        _add_call(name, args)

    # Format 4: Simple TOOL: name key=value (fallback if nothing else matched)
    if not calls:
        for m in re.finditer(r'(?:TOOL|Tool|tool):\s*(\w+)\s+(\w+=.+?)(?:\n|$)', text, re.IGNORECASE):
            name = m.group(1)
            args = {}
            for pair in re.finditer(r'(\w+)=(?:"([^"]*)"|\'([^\']*)\'|([^\s|]+))', m.group(2)):
                args[pair.group(1)] = pair.group(2) or (pair.group(3) or "").strip("'") or (pair.group(4) or "").strip()
            if args:
                _add_call(name, args)

    # Format 7 (fallback): TOOL:name|key=value (no spaces at all)
    if not calls:
        for m in re.finditer(r'(?:TOOL|Tool|tool):(\w+)\|(.+?)(?:\n|$)', text, re.IGNORECASE):
            name = m.group(1)
            args = {}
            for pair in m.group(2).split("|"):
                pair = pair.strip()
                if "=" in pair:
                    k, v = pair.split("=", 1)
                    args[k.strip()] = v.strip().strip('"').strip("'")
            if args:
                _add_call(name, args)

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
            "SCRATCH.md": "# Working Memory\n\n## Current Goal\n(none)\n\n## Current Step\n(none)\n\n## Next Step\n(none)\n\n## Variables\n(none)\n\n## Errors\n(none)\n",
            "PLAN.md": "# Execution Plan\n\nNo plan yet.\n",
            "PROGRESS.md": "# Progress\n\n## Completed\n(none)\n\n## Current\nWaiting for input.\n",
            "L0_SUMMARY.md": f"# Historical Summary\nSession: {self.id}\nCreated: {self.created}\n\n(No history yet)\n",
            "ARCHIVE.md": f"# Archived Memories\nSession: {self.id}\n\n(No archived entries yet)\n",
            "TASK_CONTEXT.md": "# Task Context\n\n(No saved task context)\n",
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
#  MULTI-LEVEL MEMORY SYSTEM (v3.0 — Enhanced Architecture)
# ═══════════════════════════════════════════════════════════════════════════
#
#  Level 0: SUMMARY      — Compressed historical context (LLM-summarized)
#  Level 1: CONVERSATION — Rolling summary of recent exchanges
#  Level 2: FACTS        — Key facts, preferences, decisions (persistent)
#  Level 3: EPISODES     — Per-turn detailed records (searchable log)
#  Level 4: WORKING      — Structured working notes (goal, steps, vars, errors)
#  Level 5: IDENTITY     — Goal + context (who am I, what am I doing)
#
#  Plus: ARCHIVE.md for pruned memories, TASK_CONTEXT.md for pause/resume
#  Plus: Global memory (agentic_memory/) for cross-session learning
#
#  All stored as files. All injected into LLM calls via assemble_memory().
# ═══════════════════════════════════════════════════════════════════════════

MEMORY_FILES = {
    "summary":      "L0_SUMMARY.md",   # Level 0: compressed historical summary
    "conversation": "CONVERSATION.md",  # Level 1: rolling conversation summary
    "facts":        "MEMORY.md",        # Level 2: key facts and preferences
    "episodes":     "EPISODES.md",      # Level 3: per-turn detailed log
    "working":      "SCRATCH.md",       # Level 4: agent working notes
    "goal":         "GOAL.md",          # Level 5a: current goal
    "context":      "CONTEXT.md",       # Level 5b: session context/identity
}


# ═══════════════════════════════════════════════════════════════════════════
#  GLOBAL MEMORY MANAGER — Cross-session persistent learning
# ═══════════════════════════════════════════════════════════════════════════

class GlobalMemoryManager:
    """Manages cross-session persistent memory in agentic_memory/.
    Stores insights, user prefs, benchmarks, skills, issues, strengths, weaknesses."""

    CATEGORIES = [
        "INDEX", "INSIGHTS", "USER_PREFS", "BENCHMARKS",
        "SKILLS", "ISSUES", "STRENGTHS", "WEAKNESSES", "TOOLS_LOG"
    ]

    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        os.makedirs(base_dir, exist_ok=True)
        self._ensure_files()

    def _ensure_files(self):
        defaults = {
            "INDEX.md": (
                "# Global Memory Index\n\n"
                "Cross-session persistent memory for agent self-improvement.\n\n"
                "## Categories\n"
                "- **INSIGHTS.md** — Lessons learned, what works, what doesn't\n"
                "- **USER_PREFS.md** — User preferences and patterns\n"
                "- **BENCHMARKS.md** — Performance benchmarks for prompts/systems\n"
                "- **SKILLS.md** — Accumulated agent skills and capabilities\n"
                "- **ISSUES.md** — Known issues and workarounds\n"
                "- **STRENGTHS.md** — What the agent does well\n"
                "- **WEAKNESSES.md** — Areas for improvement\n"
                "- **TOOLS_LOG.md** — Tool usage patterns and effectiveness\n"
            ),
            "INSIGHTS.md": "# Global Insights\n\nCross-session lessons and knowledge.\n",
            "USER_PREFS.md": "# User Preferences\n\nLearned user patterns and preferences.\n",
            "BENCHMARKS.md": "# Benchmarks\n\nPrompt and system performance benchmarks.\n",
            "SKILLS.md": "# Skills\n\nAccumulated agent capabilities.\n",
            "ISSUES.md": "# Issues\n\nKnown issues and workarounds.\n",
            "STRENGTHS.md": "# Strengths\n\nWhat works well.\n",
            "WEAKNESSES.md": "# Weaknesses\n\nAreas needing improvement.\n",
            "TOOLS_LOG.md": "# Tool Usage Log\n\nTool effectiveness tracking.\n",
        }
        for fname, content in defaults.items():
            fpath = os.path.join(self.base_dir, fname)
            if not os.path.exists(fpath):
                with open(fpath, "w", encoding="utf-8") as f:
                    f.write(content)

    def read_category(self, category: str) -> str:
        fpath = os.path.join(self.base_dir, f"{category.upper()}.md")
        if os.path.exists(fpath):
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                return f.read()
        return f"(Category '{category}' not found)"

    def _append_category(self, category: str, entry: str):
        fpath = os.path.join(self.base_dir, f"{category.upper()}.md")
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(fpath, "a", encoding="utf-8") as f:
            f.write(f"\n- [{ts}] {entry}\n")

    def add_insight(self, insight: str):
        self._append_category("INSIGHTS", insight)

    def add_user_pref(self, pref: str):
        self._append_category("USER_PREFS", pref)

    def add_benchmark(self, benchmark: str):
        self._append_category("BENCHMARKS", benchmark)

    def contribute_fact(self, session_id: str, fact: str):
        self._append_category("INSIGHTS", f"[session:{session_id}] {fact}")

    def log_tool_use(self, tool_name: str, success: bool, context: str = ""):
        status = "OK" if success else "FAIL"
        self._append_category("TOOLS_LOG", f"{tool_name} [{status}] {context[:100]}")

    def search(self, query: str) -> str:
        results = []
        for fname in os.listdir(self.base_dir):
            if fname.endswith(".md"):
                fpath = os.path.join(self.base_dir, fname)
                try:
                    with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                        for i, line in enumerate(f, 1):
                            if query.lower() in line.lower():
                                results.append(f"[{fname}:{i}] {line.strip()[:150]}")
                                if len(results) >= 30:
                                    return "\n".join(results)
                except Exception:
                    pass
        return "\n".join(results) if results else "No matching global memories found."

    def get_relevant_context(self, query: str, max_chars: int = 500) -> str:
        """Get relevant global context for a query (simple keyword matching)."""
        results = self.search(query)
        if "No matching" in results:
            return ""
        return results[:max_chars]


# ═══════════════════════════════════════════════════════════════════════════
#  REINFORCEMENT LEARNING TRACKER — self-improvement via outcome scoring
# ═══════════════════════════════════════════════════════════════════════════

class ReinforcementTracker:
    """Tracks prompt effectiveness and strategy success rates for self-improvement.
    Uses Exponential Moving Average (EMA) for score smoothing.
    Persists data to JSON for cross-session learning."""

    EMA_ALPHA = 0.3  # Weight for new observations (higher = more reactive)

    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        self.data_file = os.path.join(base_dir, ".reinforcement.json")
        self._data = {"strategies": {}, "prompts": {}, "tool_chains": {}}
        self._load()

    def _load(self):
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    self._data.update(loaded)
            except (json.JSONDecodeError, IOError):
                pass

    def save(self):
        os.makedirs(self.base_dir, exist_ok=True)
        with open(self.data_file, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2)

    def _ema_update(self, old_score: float, new_score: float) -> float:
        """Exponential Moving Average update."""
        return self.EMA_ALPHA * new_score + (1 - self.EMA_ALPHA) * old_score

    def record_outcome(self, task_type: str, strategy: str, score: float):
        """Record an outcome score (1-5) for a strategy on a task type."""
        key = f"{task_type}:{strategy}"
        strategies = self._data.setdefault("strategies", {})
        if key in strategies:
            old = strategies[key]
            strategies[key] = {
                "score": self._ema_update(old["score"], score),
                "count": old["count"] + 1,
                "last_score": score,
            }
        else:
            strategies[key] = {"score": score, "count": 1, "last_score": score}
        self.save()

    def get_strategy_score(self, task_type: str, strategy: str) -> Optional[float]:
        """Get the current EMA score for a strategy on a task type."""
        key = f"{task_type}:{strategy}"
        entry = self._data.get("strategies", {}).get(key)
        return entry["score"] if entry else None

    def get_best_strategy(self, task_type: str) -> Optional[str]:
        """Get the highest-scoring strategy for a given task type."""
        strategies = self._data.get("strategies", {})
        best_score = -1.0
        best_strategy = None
        prefix = f"{task_type}:"
        for key, entry in strategies.items():
            if key.startswith(prefix):
                if entry["score"] > best_score:
                    best_score = entry["score"]
                    best_strategy = key[len(prefix):]
        return best_strategy

    def record_prompt_score(self, prompt_name: str, version: str, score: float):
        """Track prompt effectiveness for evolution."""
        key = f"{prompt_name}:{version}"
        prompts = self._data.setdefault("prompts", {})
        if key in prompts:
            old = prompts[key]
            prompts[key] = {
                "score": self._ema_update(old["score"], score),
                "count": old["count"] + 1,
            }
        else:
            prompts[key] = {"score": score, "count": 1}
        self.save()

    def get_best_prompt(self, prompt_name: str) -> Optional[str]:
        """Get the best-performing version of a prompt."""
        prompts = self._data.get("prompts", {})
        best_score = -1.0
        best_version = None
        prefix = f"{prompt_name}:"
        for key, entry in prompts.items():
            if key.startswith(prefix):
                if entry["score"] > best_score:
                    best_score = entry["score"]
                    best_version = key[len(prefix):]
        return best_version

    def record_tool_chain(self, task_type: str, chain: List[str], success: bool):
        """Record a sequence of tool calls and whether they succeeded."""
        chains = self._data.setdefault("tool_chains", {})
        chain_key = "->".join(chain[:10])
        full_key = f"{task_type}:{chain_key}"
        if full_key not in chains:
            chains[full_key] = {"success": 0, "total": 0}
        chains[full_key]["total"] += 1
        if success:
            chains[full_key]["success"] += 1
        self.save()

    def get_stats(self) -> Dict[str, Any]:
        """Get summary stats for display."""
        strategies = self._data.get("strategies", {})
        prompts = self._data.get("prompts", {})
        chains = self._data.get("tool_chains", {})
        return {
            "strategies_tracked": len(strategies),
            "prompts_tracked": len(prompts),
            "tool_chains_tracked": len(chains),
            "top_strategies": sorted(
                [(k, v["score"]) for k, v in strategies.items()],
                key=lambda x: x[1], reverse=True
            )[:5],
        }


# ═══════════════════════════════════════════════════════════════════════════
#  SUB-AGENT SYSTEM — specialized agents with own personas and memory
# ═══════════════════════════════════════════════════════════════════════════

class SubAgent:
    """Base class for specialized sub-agents. Each has a name, persona,
    private memory, and can run tasks, remember things, and self-reflect."""

    def __init__(self, name: str, persona: str, session: 'Session'):
        self.name = name
        self.persona = persona
        self.session = session
        self._memory = {}
        self._memory_file = os.path.join(session.workspace, f".agent_{name}_memory.json")
        self._load_memory()

    def _load_memory(self):
        if os.path.exists(self._memory_file):
            try:
                with open(self._memory_file, "r", encoding="utf-8") as f:
                    self._memory = json.load(f)
            except (json.JSONDecodeError, IOError):
                self._memory = {}

    def _save_memory(self):
        with open(self._memory_file, "w", encoding="utf-8") as f:
            json.dump(self._memory, f, indent=2, default=str)

    def remember(self, key: str, value):
        """Store a key-value pair in agent memory."""
        self._memory[key] = value
        self._save_memory()

    def recall(self, key: str = None):
        """Retrieve from agent memory. If key is None, return all memory."""
        if key is None:
            return dict(self._memory)
        return self._memory.get(key)

    def run(self, task: str, context: str = "") -> str:
        """Execute this agent's primary function. Override in subclasses."""
        agent_mem = ""
        if self._memory:
            recent = list(self._memory.items())[-5:]
            agent_mem = "\n".join(f"- {k}: {v}" for k, v in recent)
        result = llm([
            {"role": "system", "content": (
                f"You are the {self.name} agent. {self.persona}\n\n"
                f"Your memory:\n{agent_mem}\n"
            )},
            {"role": "user", "content": f"TASK: {task}\nCONTEXT: {context[:2000]}"}
        ])
        return result

    def reflect(self, task: str, result: str) -> Dict[str, Any]:
        """Self-evaluate performance. Returns dict with score (1-5) and notes."""
        try:
            evaluation = llm([
                {"role": "system", "content": (
                    "Rate the quality of this task completion on a scale of 1-5.\n"
                    "Reply with exactly 2 lines:\nSCORE: <number 1-5>\nNOTES: <brief explanation>"
                )},
                {"role": "user", "content": f"TASK: {task[:300]}\nRESULT: {result[:500]}\n\nRate this."}
            ])
            score_match = re.search(r'SCORE:\s*([1-5])', evaluation)
            notes_match = re.search(r'NOTES:\s*(.*)', evaluation)
            score = int(score_match.group(1)) if score_match else 3
            notes = notes_match.group(1).strip() if notes_match else evaluation[:100]
        except Exception:
            score = 3
            notes = "Unable to self-evaluate"
        return {"score": score, "notes": notes, "agent": self.name}


class PlannerAgent(SubAgent):
    """Specializes in task decomposition, step planning, and progress tracking."""

    def __init__(self, session: 'Session'):
        super().__init__("planner", (
            "You decompose complex tasks into clear, ordered steps. "
            "Think about: what files to create, what order to work in, what to test. "
            "Output a numbered plan with concrete actions."
        ), session)

    def run(self, task: str, context: str = "") -> str:
        result = llm([
            {"role": "system", "content": (
                "You are the PLANNER agent. Your job is to decompose tasks into steps.\n"
                "Output a numbered plan. Each step should be a concrete, actionable item.\n"
                "Focus on: what files to create, what code to write, what to test.\n"
                "Be specific — include filenames, function names, and expected behaviors."
            )},
            {"role": "user", "content": f"Create a step-by-step plan for:\n{task}\n\nContext:\n{context[:2000]}"}
        ])
        self.remember("last_plan", result[:500])
        return result


class CoderAgent(SubAgent):
    """Specializes in writing and testing Python code via python_exec."""

    def __init__(self, session: 'Session'):
        super().__init__("coder", (
            "You write clean, tested Python code. You use python_exec for everything. "
            "Always test code immediately after writing it. "
            "Create files with open().write(), run them with subprocess. "
            "Stay in the workspace directory."
        ), session)

    def run(self, task: str, context: str = "") -> str:
        result = llm([
            {"role": "system", "content": (
                "You are the CODER agent. You write Python code to accomplish tasks.\n"
                "RULES:\n"
                "1. Use python_exec to create and run ALL code\n"
                "2. Create files with: open('file.py', 'w').write(code)\n"
                "3. Test immediately: subprocess.run([sys.executable, 'file.py'])\n"
                "4. If it fails, debug and fix\n"
                "5. Report what you created and verified\n\n"
                "Output TOOL: python_exec calls with code blocks."
            )},
            {"role": "user", "content": f"Write code for:\n{task}\n\nContext:\n{context[:2000]}"}
        ])
        self.remember("last_task", task[:200])
        return result


class ReviewerAgent(SubAgent):
    """Specializes in code review, quality verification, and testing."""

    def __init__(self, session: 'Session'):
        super().__init__("reviewer", (
            "You review code for correctness, quality, and completeness. "
            "Check for: bugs, missing error handling, edge cases, test coverage. "
            "Use python_exec to run tests and verify code works properly."
        ), session)

    def run(self, task: str, context: str = "") -> str:
        result = llm([
            {"role": "system", "content": (
                "You are the REVIEWER agent. You verify code quality and correctness.\n"
                "REVIEW CHECKLIST:\n"
                "1. Does the code run without errors?\n"
                "2. Does it handle edge cases?\n"
                "3. Is the output correct?\n"
                "4. Are there any bugs or security issues?\n"
                "5. Is it well-structured and readable?\n\n"
                "Use python_exec to actually RUN the code and verify it."
            )},
            {"role": "user", "content": f"Review:\n{task}\n\nCode/Context:\n{context[:2000]}"}
        ])
        self.remember("last_review", result[:300])
        return result


class MemoryManager:
    """Multi-level memory system (v3.0). Enhanced with LLM compaction, task decomposition,
    structured working memory, importance scoring, pruning, and archiving.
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
            "L0_SUMMARY.md":   f"# Historical Summary\nSession: {self.session.id}\nCreated: {ts}\n\n(No history yet)\n",
            "ARCHIVE.md":      f"# Archived Memories\nSession: {self.session.id}\n\n(No archived entries yet)\n",
            "TASK_CONTEXT.md": "# Task Context\n\n(No saved task context)\n",
        }
        for fname, content in defaults.items():
            fpath = os.path.join(self.session.workspace, fname)
            if not os.path.exists(fpath):
                with open(fpath, "w", encoding="utf-8") as f:
                    f.write(content)

    # ─── Core Level Operations ───────────────────────────────────────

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

    # ─── Token Estimation & Compaction (v3.0) ────────────────────────

    def estimate_tokens(self, text: str) -> int:
        """Rough token estimate: ~4 chars per token for English text."""
        return max(1, len(text) // 4)

    def needs_compaction(self) -> bool:
        """Check if conversation memory exceeds token threshold."""
        conv = self.session.read("CONVERSATION.md")
        return self.estimate_tokens(conv) > COMPACTION_TOKEN_THRESHOLD

    def compact_conversation(self):
        """Use LLM to summarize older conversation entries, keeping recent ones raw.
        Moves summary to L0_SUMMARY.md and keeps only recent entries in CONVERSATION.md."""
        conv = self.session.read("CONVERSATION.md")
        lines = conv.split("\n")

        # Find header section
        header_end = 0
        for i, line in enumerate(lines):
            if line.startswith("## Recent"):
                header_end = i + 1
                break

        # Split into entries
        entry_lines = [l for l in lines[header_end:] if l.strip()]
        if len(entry_lines) < COMPACTION_KEEP_RECENT * 2:
            return  # Not enough to compact

        # Entries to summarize (older ones)
        to_summarize = entry_lines[:-(COMPACTION_KEEP_RECENT * 2)]
        to_keep = entry_lines[-(COMPACTION_KEEP_RECENT * 2):]

        old_text = "\n".join(to_summarize)

        # Use LLM to generate summary
        summary = llm([
            {"role": "system", "content": (
                "Summarize these conversation entries into a concise paragraph. "
                "Preserve: key decisions, important facts, user preferences, project details. "
                "Discard: greetings, trivial exchanges, redundant information. "
                "Output ONLY the summary paragraph, nothing else."
            )},
            {"role": "user", "content": f"Summarize:\n{old_text[:2000]}"}
        ])

        # Update L0 summary
        existing_summary = self.session.read("L0_SUMMARY.md")
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if "(No history yet)" in existing_summary:
            new_summary = f"# Historical Summary\nSession: {self.session.id}\n\n## Summary as of {ts}\n{summary}\n"
        else:
            new_summary = existing_summary + f"\n## Summary as of {ts}\n{summary}\n"
        self.session.write("L0_SUMMARY.md", new_summary)

        # Rebuild conversation with only recent entries
        header = "\n".join(lines[:header_end + 1])
        self.session.write("CONVERSATION.md", header + "\n" + "\n".join(to_keep) + "\n")
        UI.memory_msg(f"Compacted {len(to_summarize)} old entries into L0 summary")

    # ─── Structured Task Decomposition (v3.0) ────────────────────────

    def write_plan(self, plan: Dict[str, Any]):
        """Write a structured task plan with subtasks and statuses."""
        content = f"# Execution Plan\n\n## Task: {plan.get('task', 'Unknown')}\n\n"
        content += "## Subtasks\n"
        for st in plan.get("subtasks", []):
            status_icon = {"completed": "x", "in_progress": "~", "blocked": "!", "pending": " "}.get(st.get("status", "pending"), " ")
            content += f"- [{status_icon}] **{st.get('id', '?')}. {st.get('name', '?')}** — {st.get('status', 'pending')}\n"
        content += f"\n_Last updated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}_\n"
        # Also store as JSON for programmatic access
        self.session.write("PLAN.md", content)
        self.session.write(".plan_data.json", json.dumps(plan, indent=2))

    def read_plan(self) -> Optional[Dict[str, Any]]:
        """Read the structured plan data."""
        data = self.session.read(".plan_data.json")
        if data:
            try:
                return json.loads(data)
            except (json.JSONDecodeError, ValueError):
                pass
        return None

    def update_task_status(self, task_id: int, new_status: str):
        """Update a specific subtask's status in the plan."""
        plan = self.read_plan()
        if plan:
            for st in plan.get("subtasks", []):
                if st.get("id") == task_id:
                    st["status"] = new_status
                    break
            self.write_plan(plan)

    # ─── Structured Working Memory (v3.0) ────────────────────────────

    def init_working_memory(self, goal: str, current_step: str, next_step: str):
        """Initialize SCRATCH.md with a structured template."""
        content = (
            f"# Working Memory\n\n"
            f"## Current Goal\n{goal}\n\n"
            f"## Current Step\n{current_step}\n\n"
            f"## Next Step\n{next_step}\n\n"
            f"## Variables\n(none)\n\n"
            f"## Errors\n(none)\n\n"
            f"_Updated: {datetime.datetime.now().strftime('%H:%M:%S')}_\n"
        )
        self.session.write("SCRATCH.md", content)

    # ─── Task Context Pause/Resume (v3.0) ────────────────────────────

    def save_task_context(self, goal: str, current_step: str, next_step: str,
                          variables: Optional[Dict] = None, errors: Optional[List] = None):
        """Save complete task context for later resumption."""
        context = {
            "goal": goal,
            "current_step": current_step,
            "next_step": next_step,
            "variables": variables or {},
            "errors": errors or [],
            "saved_at": datetime.datetime.now().isoformat(),
        }
        # Write both JSON (for programmatic access) and MD (for readability)
        self.session.write(".task_context.json", json.dumps(context, indent=2))
        md_content = (
            f"# Task Context (Saved for Resume)\n\n"
            f"**Goal**: {goal}\n"
            f"**Current Step**: {current_step}\n"
            f"**Next Step**: {next_step}\n"
            f"**Variables**: {json.dumps(variables or {})}\n"
            f"**Errors**: {json.dumps(errors or [])}\n"
            f"**Saved**: {context['saved_at']}\n"
        )
        self.session.write("TASK_CONTEXT.md", md_content)

    def load_task_context(self) -> Optional[Dict]:
        """Load saved task context for resumption."""
        data = self.session.read(".task_context.json")
        if data:
            try:
                return json.loads(data)
            except (json.JSONDecodeError, ValueError):
                pass
        return None

    # ─── Memory Importance Scoring & Pruning (v3.0) ──────────────────

    def score_importance(self, text: str) -> float:
        """Score a memory entry's importance using heuristics.
        Returns 0.0-1.0 where 1.0 is most important."""
        score = 0.0
        text_lower = text.lower().strip()
        # Length: very short entries are less important
        if len(text_lower) < 5:
            return 0.1
        if len(text_lower) > 30:
            score += 0.2
        if len(text_lower) > 80:
            score += 0.1
        # Important keywords
        important_kw = ["name", "prefer", "goal", "decision", "project", "important",
                        "always", "never", "remember", "critical", "bug", "error",
                        "fix", "architecture", "design", "requirement", "deadline"]
        for kw in important_kw:
            if kw in text_lower:
                score += 0.15
                break
        # Contains structured info (key: value patterns, names, etc.)
        if ":" in text or "=" in text:
            score += 0.1
        # Contains technical content
        if any(w in text_lower for w in ["function", "class", "api", "file", "code", "database"]):
            score += 0.1
        # Trivial markers
        trivial_markers = ["ok", "yes", "no", "hmm", "sure", "thanks", "hi", "hello"]
        if text_lower.strip("- []") in trivial_markers:
            return 0.1
        return min(1.0, max(0.1, score + 0.3))  # Base score of 0.3

    def archive_low_importance(self, threshold: float = MEMORY_ARCHIVE_THRESHOLD):
        """Move low-importance facts to ARCHIVE.md."""
        facts = self.session.read("MEMORY.md")
        lines = facts.split("\n")
        keep_lines = []
        archive_lines = []
        for line in lines:
            if line.strip().startswith("- "):
                fact_text = line.strip()[2:]  # Remove "- " prefix
                score = self.score_importance(fact_text)
                if score < threshold:
                    archive_lines.append(line)
                else:
                    keep_lines.append(line)
            else:
                keep_lines.append(line)

        if archive_lines:
            ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            archive_entry = f"\n## Archived at {ts}\n" + "\n".join(archive_lines) + "\n"
            self.session.append("ARCHIVE.md", archive_entry)
            self.session.write("MEMORY.md", "\n".join(keep_lines) + "\n")
            UI.memory_msg(f"Archived {len(archive_lines)} low-importance entries")

    # ─── Memory Assembly (v3.0 Enhanced) ─────────────────────────────

    def assemble_memory(self, max_chars: int = MEMORY_BUDGET) -> str:
        """Assemble all memory levels into a single context string for LLM injection.
        v3.0: includes L0 summary, structured working memory, respects memory budget."""
        parts = []

        # Level 5: Identity (goal + context summary) — highest priority
        goal = self.session.read("GOAL.md").strip()
        if goal and "No goal set" not in goal:
            parts.append(f"CURRENT GOAL:\n{goal[:400]}")

        ctx = self.session.read("CONTEXT.md").strip()
        if ctx:
            ctx_lines = ctx.split("\n")
            recent = [l for l in ctx_lines[-20:] if l.strip()]
            if recent:
                parts.append(f"SESSION CONTEXT:\n" + "\n".join(recent[-10:]))

        # Level 0: Historical summary (compressed context)
        summary = self.session.read("L0_SUMMARY.md").strip()
        if summary and "(No history yet)" not in summary:
            parts.append(f"HISTORICAL SUMMARY:\n{summary[-600:]}")

        # Level 1: Conversation memory — most important for continuity
        conv = self.session.read("CONVERSATION.md").strip()
        if conv and "No conversations yet" not in conv:
            parts.append(f"CONVERSATION MEMORY:\n{conv[-800:]}")

        # Level 2: Factual memory — key facts and preferences
        facts = self.session.read("MEMORY.md").strip()
        fact_lines = [l for l in facts.split("\n") if l.strip().startswith("- ")]
        if fact_lines:
            parts.append(f"KEY FACTS:\n" + "\n".join(fact_lines[-15:]))

        # Level 4: Working memory (scratch) — current task state
        scratch = self.session.read("SCRATCH.md").strip()
        if scratch and "(none)" not in scratch.split("\n")[3:4]:
            parts.append(f"WORKING NOTES:\n{scratch[-400:]}")

        assembled = "\n\n".join(parts)
        if len(assembled) > max_chars:
            assembled = assembled[-max_chars:]
        return assembled

    # ─── Core Memory Operations (preserved from v2.0) ────────────────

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
        """Update the rolling conversation summary with token-aware compaction."""
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        conv = self.session.read("CONVERSATION.md")
        new_entry = f"- [{ts}] T{turn} User: {query[:150]}\n  AI: {answer[:200]}\n"
        entry_count = conv.count("\n- [")

        if entry_count >= 20:
            lines = conv.split("\n")
            header_end = 0
            for i, line in enumerate(lines):
                if line.startswith("## Recent"):
                    header_end = i + 1
                    break
            summarized = "\n".join(lines[:header_end + 1]) + "\n"
            entry_lines = [l for l in lines[header_end:] if l.strip()]
            keep = entry_lines[-30:]
            summarized += "\n".join(keep) + "\n"
            summarized += new_entry
            self.session.write("CONVERSATION.md", summarized)
        else:
            self.session.append("CONVERSATION.md", new_entry)

        # v3.0: Trigger LLM compaction if token threshold exceeded
        if self.needs_compaction():
            try:
                self.compact_conversation()
            except Exception:
                pass  # Don't fail the turn if compaction fails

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
        ("Direct Response", "Give a direct, clear answer. If the task requires creating a file, describe exactly what file to create and what it should contain. If the task requires code, write the code. Be specific and actionable, not vague."),
    ],
    THINK_STANDARD: [
        ("Query Analysis",       "Analyze what the user actually needs. If they want a file/tool/script created, identify: (1) filename, (2) what the code/content should do, (3) any inputs/outputs. Rephrase the core request."),
        ("Decomposition",        "Break the task into concrete steps. Example: Step 1: write the .py file, Step 2: test it by running it, Step 3: verify output. List exact filenames and function names needed."),
        ("Critical Evaluation",  "Check your plan for problems: missing imports? edge cases? wrong file paths? Would the code actually work if you ran it? Fix any issues."),
        ("Synthesis",            "Write a clear execution plan. List the exact TOOL calls needed in order. Include the actual code/content for each file to create."),
    ],
    THINK_DEEP: [
        ("Intent Extraction",    "What does the user REALLY want? If they say 'make a tool', what specific tool? What should it do? What format should it be in? List all requirements, explicit and implicit."),
        ("Knowledge Mapping",    "What Python knowledge is needed? Libraries? Data structures? Algorithms? File formats? List everything needed to build this correctly."),
        ("Decomposition",        "Break into sub-tasks with dependencies. Which files need creating first? Which need testing? Create a task order with exact filenames."),
        ("Multi-Angle Analysis", "Consider multiple approaches. For a Python tool: CLI script vs function library vs class-based? Pick the simplest that fully works. Justify your choice."),
        ("Critical Challenge",   "Try to BREAK your approach. What inputs would fail? What edge cases exist? Are there security issues? Would the code actually run without errors?"),
        ("Refined Synthesis",    "Final plan: list every file to create, every tool call to make, in order. Include actual code snippets. This plan must be executable."),
    ],
    THINK_EXHAUSTIVE: [
        ("Deep Intent Mining",   "Extract surface intent, hidden intent, and meta-goals. If user says 'make a calculator', do they want CLI? GUI? What operations? What number formats?"),
        ("Knowledge Audit",      "Exhaustively list all knowledge needed: algorithms, libraries, file structure, error handling, testing approach. Identify unknowns."),
        ("Problem Architecture", "Full architecture: modules, functions, classes, interfaces, data flow. Draw the structure. List all files with their purposes."),
        ("Approach Generation",  "Generate 3+ distinct implementations with pros/cons. Score each on: correctness, simplicity, extensibility, testability."),
        ("Approach Scoring",     "Pick the best approach with detailed justification. Include complete pseudocode or actual code for the winning approach."),
        ("Devil's Advocate",     "Attack the chosen approach aggressively. Find every weakness. How would it fail? Fix each weakness in your design."),
        ("Cross-Validation",     "Verify the solution against the original requirements. Does every requirement have a corresponding feature? Are there untested paths?"),
        ("Master Synthesis",     "Definitive execution plan with all code, all tool calls, all test cases. This is the final blueprint — make it actionable."),
    ],
}


# ═══════════════════════════════════════════════════════════════════════════
#  REASONING ENGINE — multi-level thinking with backtracking
# ═══════════════════════════════════════════════════════════════════════════

class ReasoningEngine:
    """Multi-phase reasoning with adaptive depth, backtracking, and auto-escalation."""

    def __init__(self, session: Session, memory: Optional['MemoryManager'] = None):
        self.session = session
        self.memory = memory
        self.total_backtracks = 0

    def assess_working_complexity(self) -> int:
        """Assess complexity from working memory state (v3.0 auto-escalation).
        Returns 0-4 complexity indicator based on current task state."""
        scratch = self.session.read("SCRATCH.md")
        plan = self.session.read("PLAN.md")
        score = 0
        # Check for pending subtasks
        pending_count = plan.lower().count("pending") + plan.lower().count("[ ]")
        if pending_count > 3:
            score += 1
        if pending_count > 6:
            score += 1
        # Check for errors in working memory
        if "error" in scratch.lower() or "fail" in scratch.lower():
            score += 1
        # Check for complexity indicators
        if len(scratch) > 500:
            score += 1
        # Check for backtracking history
        if self.total_backtracks > 2:
            score += 1
        return min(4, score)

    def determine_depth(self, query: str) -> int:
        """Determine reasoning depth with keyword heuristics and v3.0 auto-escalation.
        Uses fast keyword matching first, with LLM as tiebreaker."""
        ql = query.lower()

        # Fast keyword-based complexity assessment (reliable for small models)
        if any(w in ql for w in ["hello", "hi ", "hey", "thanks", "bye", "what is", "who is"]):
            base_depth = THINK_QUICK
        elif any(w in ql for w in ["build", "create", "implement", "develop", "make", "refactor",
                                    "debug", "fix", "test", "optimize", "design", "architect"]):
            base_depth = THINK_STANDARD  # At minimum standard for actionable tasks
        elif any(w in ql for w in ["complex", "exhaustive", "all possible", "comprehensive"]):
            base_depth = THINK_DEEP
        else:
            base_depth = THINK_STANDARD

        # LLM tiebreaker only for ambiguous cases
        if base_depth == THINK_STANDARD:
            try:
                result = llm([
                    {"role": "system", "content": "Rate query complexity. Reply with ONLY a single digit 1-4.\n1=simple/greeting  2=moderate  3=complex  4=extremely complex"},
                    {"role": "user", "content": f"Rate this: {query[:300]}"}
                ])
                m = re.search(r'[1-4]', result)
                if m:
                    llm_depth = int(m.group())
                    base_depth = max(base_depth, llm_depth)  # Take the higher of keyword vs LLM
                    base_depth = max(1, min(4, base_depth))
            except Exception:
                pass

        # v3.0: Auto-escalate based on working memory complexity
        working_complexity = self.assess_working_complexity()
        if working_complexity > base_depth:
            escalated = min(4, max(base_depth, working_complexity))
            if escalated > base_depth:
                UI.info(f"Auto-escalated: {THINK_NAMES.get(base_depth, '?')} → {THINK_NAMES.get(escalated, '?')} (working complexity)")
                return escalated
        return base_depth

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
                mem_context = f"\n\nSESSION MEMORY:\n{mem_context}\n"
        result = llm([
            {"role": "system", "content": (
                "You are a detailed reasoning sub-agent. "
                "Think step by step. Be specific and thorough. "
                "If the task involves creating files or code, describe exactly what files to create, "
                "what functions/classes they need, and what the code should do. "
                "Output ONLY your analysis — be concrete, not abstract."
                f"{mem_context}"
            )},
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

            tools_text = self.session.tools.tools_prompt()

            prompt = (
                f"You are an expert Python developer and agentic executor.\n"
                f"You solve tasks by writing and running Python code.\n"
                f"Iteration {iteration}/{Config.get('max_iterations', MAX_ITERATIONS)}.\n\n"
                f"TASK: {task}\n\n"
                f"REASONING:\n{reasoning_summary[:MAX_CONTEXT_CHARS]}\n\n"
                f"CONTEXT:\n{context[:500]}\n\n"
                f"MEMORY:\n{memory[:500]}\n\n"
                f"RECENT ACTIONS:\n{recent_logs}\n\n"
                f"{PYTHON_FIRST_PROMPT}\n\n"
                f"OTHER AVAILABLE TOOLS (use python_exec first, but these are also available):\n"
                f"{tools_text}\n\n"
                "IMPORTANT: Prefer python_exec with open() for creating files.\n"
                "This avoids large content in tool parameters.\n"
                "Be decisive. Take action NOW."
            )

            response = llm([
                {"role": "system", "content": (
                    "You are an agentic executor. You USE python_exec to complete tasks. "
                    "Always respond with TOOL:, THINK:, or DONE: format. "
                    "Use python_exec with open() to create files. "
                    "Use python_exec with subprocess to run and test code. "
                    "You MUST use tools — do not just talk about what you'd do."
                )},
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
                # No tool calls parsed — nudge the model to use tools next iteration
                logs.append(f"[Iter {iteration}] No tool calls detected. {response[:200]}")
                if iteration < MAX_ITERATIONS:
                    logs.append("[HINT] Remember: use TOOL: format to take action, e.g. TOOL: write_file | path=file.py")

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
        # Keyword-based fallback detection — broad detection for small models
        code_kw = any(w in ql for w in [
            "code", "python", "function", "script", "program", "execute", "run",
            "compute", "calculate", "fibonacci", "algorithm", "implement", "class",
            "module", "import", "def ", "print", "loop", "sort", "parse", "convert",
            "build", "make", "tool", "app", "test", "debug", "fix", "refactor",
            "generate", "develop", "compile", "library", "package", "install",
            ".py", "celsius", "fahrenheit", "calculator", "counter", "timer",
            "scraper", "crawler", "api", "server", "client", "database",
        ])
        tool_kw = any(w in ql for w in [
            "file", "create", "write", "read", "save", "delete", "list", "search",
            "directory", "folder", "remember", "memory", "goal", "rename", "move",
            "copy", "open", "edit", "modify", "update", "append", "remove",
            "make", "build", "tool", "generate", "set up", "setup", "configure",
        ])
        simple_kw = any(w in ql for w in ["hello", "hi ", "hey", "thanks", "thank you", "bye", "how are you"])
        # Force code+tools for any task that clearly needs them
        if any(w in ql for w in ["make", "build", "create", "develop", "implement", "write"]):
            code_kw = True
            tool_kw = True

        result = llm([
            {"role": "system", "content": (
                "Classify the user query. Reply with exactly 4 lines:\n"
                "TYPE: question\n"
                "TOOLS: no\n"
                "CODE: no\n"
                "COMPLEXITY: 2\n\n"
                "TYPE: question, task, code, creative, or conversation\n"
                "TOOLS: yes if user wants files created/read/modified, otherwise no\n"
                "CODE: yes if user wants code written, a program made, or calculations, otherwise no\n"
                "COMPLEXITY: 1=trivial 2=moderate 3=complex 4=very complex\n\n"
                "Examples:\n"
                "'make a calculator program' -> TYPE: code, TOOLS: yes, CODE: yes, COMPLEXITY: 3\n"
                "'create a fibonacci tool' -> TYPE: code, TOOLS: yes, CODE: yes, COMPLEXITY: 2\n"
                "'hello' -> TYPE: conversation, TOOLS: no, CODE: no, COMPLEXITY: 1\n"
                "'what is 2+2' -> TYPE: question, TOOLS: no, CODE: no, COMPLEXITY: 1"
            )},
            {"role": "user", "content": f"Classify: {query[:400]}"}
        ])

        c = {
            "type": "conversation" if simple_kw else "code" if code_kw else "task" if tool_kw else "question",
            "tools": tool_kw or code_kw,  # If code is detected, tools are almost always needed too
            "code": code_kw,
            "complexity": 1 if simple_kw else 3 if (code_kw and tool_kw) else 2,
        }

        # Override with LLM output where available, but never downgrade keyword detections
        for line in result.split("\n"):
            line = line.strip()
            if line.startswith("TYPE:"):
                c["type"] = line.split(":", 1)[1].strip().lower()
            elif line.startswith("TOOLS:"):
                # Only upgrade, don't downgrade keyword detection
                if "yes" in line.lower():
                    c["tools"] = True
            elif line.startswith("CODE:"):
                # Only upgrade, don't downgrade keyword detection
                if "yes" in line.lower():
                    c["code"] = True
            elif line.startswith("COMPLEXITY:"):
                try:
                    cm = re.search(r'[1-4]', line)
                    if cm:
                        c["complexity"] = max(c["complexity"], int(cm.group()))
                except Exception:
                    pass
        return c

    def select_agent(self, classification: Dict) -> str:
        """Select the best sub-agent based on task classification.
        Returns agent name: 'planner', 'coder', 'reviewer', or 'default'."""
        ctype = classification.get("type", "question")
        complexity = classification.get("complexity", 1)
        has_code = classification.get("code", False)
        has_tools = classification.get("tools", False)

        # Complex multi-step tasks -> planner first
        if complexity >= 4 and (has_code or has_tools):
            return "planner"
        # Code tasks -> coder
        if has_code or ctype == "code":
            return "coder"
        # File/tool tasks -> coder (python-first)
        if has_tools:
            return "coder"
        # Simple questions -> default (no sub-agent)
        return "default"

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
            f"Your reasoning analysis:\n{reasoning_text}\n\n"
            + (f"TOOL ACTIONS COMPLETED:\n{loop_result[:1500]}\n\n" if loop_result else "")
            + "INSTRUCTIONS:\n"
            "- If tools were used (files created, code run), summarize WHAT WAS DONE and the results.\n"
            "  Example: 'I created calculator.py with add/subtract/multiply/divide functions and tested it successfully.'\n"
            "- Include any code that was created or output that was produced.\n"
            "- Be clear, precise, and helpful.\n"
            "- Do NOT mention internal reasoning phases or iterations.\n"
            "- If NO tools were used, just give a direct helpful answer to the question.\n"
            "- Reference relevant previous conversation context when appropriate."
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
    """The masterpiece v4.0. Python-first agents, sub-agent system, reinforcement learning,
    dynamic config, multi-level reasoning, tools, memory, user control, and self-improvement."""

    def __init__(self):
        self.session = Session()
        self.memory = MemoryManager(self.session)
        self.global_memory = GlobalMemoryManager(GLOBAL_MEMORY_DIR)
        self.rl_tracker = ReinforcementTracker(GLOBAL_MEMORY_DIR)
        self.reasoning = ReasoningEngine(self.session, self.memory)
        self.loop = AgenticLoop(self.session, self.memory)
        self.orchestrator = Orchestrator(self.session, self.reasoning, self.loop, self.memory)

        # Sub-agents
        self.agents = {
            "planner": PlannerAgent(self.session),
            "coder": CoderAgent(self.session),
            "reviewer": ReviewerAgent(self.session),
        }

        self.history: List[Dict[str, str]] = []
        self.think_level = DEFAULT_THINK_LEVEL
        self.mode = DEFAULT_MODE
        self.yolo_remaining = 0
        self.turn_count = 0

        # Load dynamic config
        Config.load()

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
            # v3.0 commands
            "/tasks": self._cmd_tasks,
            "/archive": self._cmd_archive,
            "/global": lambda: self._cmd_global(arg),
            "/resume": self._cmd_resume,
            "/prune": self._cmd_prune,
            "/benchmark": lambda: self._cmd_benchmark(arg),
            "/summary": self._cmd_summary,
            # v4.0 commands
            "/config": lambda: self._cmd_config(arg),
            "/agents": self._cmd_agents,
            "/rl": self._cmd_rl,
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
            ("MEMORY (6 levels)", ""),
            ("/memory", "View factual memory (key facts)"),
            ("/conversation", "View conversation memory (rolling)"),
            ("/episodes", "View episode log (per-turn details)"),
            ("/summary", "View L0 historical summary"),
            ("/search QUERY", "Search across all memory levels"),
            ("/goal [text]", "View/set goal"),
            ("/context", "View context"),
            ("/scratch [txt]", "View/write scratch pad"),
            ("/archive", "View archived memories"),
            ("", ""),
            ("TASKS & PLANNING (v3.0)", ""),
            ("/tasks", "View structured task plan"),
            ("/resume", "Resume a paused task"),
            ("/plan", "View execution plan"),
            ("/progress", "View progress"),
            ("", ""),
            ("GLOBAL MEMORY (v3.0)", ""),
            ("/global [cat]", "View global memory (cross-session)"),
            ("/prune", "Prune low-importance memories"),
            ("/benchmark [txt]", "Benchmark a prompt / view benchmarks"),
            ("", ""),
            ("SESSION", ""),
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
            ("v4.0 — AGENTS & RL", ""),
            ("/config [k] [v]", "View/set dynamic config"),
            ("/agents", "Show sub-agent system status"),
            ("/rl", "Reinforcement learning stats"),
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
            "version": VERSION,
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
            "version": VERSION,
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
            self.agents = {
                "planner": PlannerAgent(self.session),
                "coder": CoderAgent(self.session),
                "reviewer": ReviewerAgent(self.session),
            }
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
        UI.header(f"STATUS — v{VERSION}", C.BCYAN)
        UI.kv("Session", self.session.id)
        UI.kv("Workspace", self.session.workspace)
        UI.kv("Turns", str(self.turn_count))
        UI.kv("Thinking", THINK_NAMES[self.think_level])
        UI.kv("Mode", mode_str)
        UI.kv("History", f"{len(self.history)} messages")
        UI.kv("Tools Used", str(self.session.tools.call_count))
        UI.kv("Tools Available", str(len(self.session.tools.tools)))
        UI.kv("Backtracks", str(self.reasoning.total_backtracks))
        UI.kv("Working Complexity", str(self.reasoning.assess_working_complexity()))
        UI.kv("Verbose", str(VERBOSE))
        # Show memory levels
        print(f"\n  {C.BBLUE}{C.BOLD}Memory Levels (6-level + global):{C.RST}")
        for i, (level, fname) in enumerate(MEMORY_FILES.items()):
            content = self.session.read(fname)
            size = len(content)
            lines = content.count("\n")
            print(f"  {C.CYAN}  L{i} {level:<14}{C.RST} {fname:<20} {size:>5}B  {lines:>3} lines")
        # Show supplemental files
        for fname in ["ARCHIVE.md", "TASK_CONTEXT.md"]:
            content = self.session.read(fname)
            if content:
                size = len(content)
                lines = content.count("\n")
                print(f"  {C.DIM}     {'':14} {fname:<20} {size:>5}B  {lines:>3} lines{C.RST}")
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

    # ─── v3.0 Commands ───────────────────────────────────────────────

    def _cmd_tasks(self):
        """Show structured task list from PLAN.md."""
        plan = self.memory.read_plan()
        if plan:
            UI.header("TASK PLAN", C.BBLUE)
            UI.kv("Task", plan.get("task", "Unknown"))
            for st in plan.get("subtasks", []):
                icon = {"completed": "✓", "in_progress": "▶", "blocked": "✗", "pending": "○"}.get(st.get("status", "pending"), "?")
                color = {"completed": C.BGREEN, "in_progress": C.BYELLOW, "blocked": C.BRED, "pending": C.DIM}.get(st.get("status", "pending"), C.DIM)
                print(f"  {color}  {icon} {st.get('id', '?')}. {st.get('name', '?')} [{st.get('status', '?')}]{C.RST}")
        else:
            content = self.session.read("PLAN.md")
            if content.strip() and "No plan yet" not in content:
                UI.box(content[:2000])
            else:
                UI.info("No task plan set. Use the agent to decompose a task.")

    def _cmd_archive(self):
        """Show archived memories."""
        archive = self.session.read("ARCHIVE.md")
        if archive.strip() and "No archived entries" not in archive:
            UI.box(archive[:2000])
        else:
            UI.info("No archived memories yet")

    def _cmd_global(self, arg: str = ""):
        """View global memory. Usage: /global [category]"""
        if arg:
            content = self.global_memory.read_category(arg.upper())
            UI.header(f"GLOBAL MEMORY: {arg.upper()}", C.BBLUE)
            UI.box(content[:2000])
        else:
            UI.header("GLOBAL MEMORY CATEGORIES", C.BBLUE)
            for cat in GlobalMemoryManager.CATEGORIES:
                content = self.global_memory.read_category(cat)
                lines = len(content.split("\n"))
                size = len(content)
                print(f"  {C.CYAN}  {cat:<15}{C.RST} {size:>5}B  {lines:>3} lines")
            print(f"\n  {C.DIM}Use /global <category> to view details{C.RST}")

    def _cmd_resume(self):
        """Resume a paused task from TASK_CONTEXT.md."""
        ctx = self.memory.load_task_context()
        if ctx:
            UI.header("RESUMING TASK", C.BGREEN)
            UI.kv("Goal", ctx.get("goal", "Unknown"))
            UI.kv("Current Step", ctx.get("current_step", "Unknown"))
            UI.kv("Next Step", ctx.get("next_step", "Unknown"))
            if ctx.get("variables"):
                UI.kv("Variables", json.dumps(ctx["variables"]))
            if ctx.get("errors"):
                UI.kv("Errors", ", ".join(ctx["errors"]))
            # Restore working memory
            self.memory.init_working_memory(
                ctx.get("goal", ""),
                ctx.get("current_step", ""),
                ctx.get("next_step", "")
            )
            UI.success("Task context restored to working memory")
        else:
            UI.info("No saved task context to resume")

    def _cmd_prune(self):
        """Manually trigger memory pruning."""
        UI.info("Pruning low-importance memories...")
        self.memory.archive_low_importance()
        UI.success("Memory pruning complete")

    def _cmd_benchmark(self, arg: str = ""):
        """Benchmark a prompt or view benchmarks. Usage: /benchmark [prompt text]"""
        if arg:
            UI.info("Benchmarking prompt...")
            start = time.time()
            result = llm([
                {"role": "system", "content": "Be concise and helpful."},
                {"role": "user", "content": arg}
            ])
            elapsed = time.time() - start
            tokens_est = len(result) // 4
            report = f"Prompt: {arg[:100]}\nResponse length: {len(result)} chars (~{tokens_est} tokens)\nTime: {elapsed:.2f}s\nSpeed: ~{tokens_est/max(elapsed,0.01):.0f} tok/s"
            UI.box(report)
            self.global_memory.add_benchmark(f"Prompt='{arg[:80]}' | {elapsed:.2f}s | ~{tokens_est} tokens")
            UI.success("Benchmark saved to global memory")
        else:
            content = self.global_memory.read_category("BENCHMARKS")
            UI.box(content[:2000])

    def _cmd_summary(self):
        """View L0 historical summary."""
        summary = self.session.read("L0_SUMMARY.md")
        if summary.strip() and "(No history yet)" not in summary:
            UI.box(summary[:2000])
        else:
            UI.info("No historical summary yet (builds after conversation compaction)")

    # ─── v4.0 Commands ───────────────────────────────────────────────

    def _cmd_config(self, arg: str = ""):
        """View or set config. Usage: /config [key] [value]"""
        parts = arg.split(maxsplit=1) if arg else []
        if len(parts) == 2:
            key, value = parts
            # Try to parse as int/float/bool
            try:
                value = int(value)
            except ValueError:
                try:
                    value = float(value)
                except ValueError:
                    if value.lower() in ("true", "false"):
                        value = value.lower() == "true"
            Config.set(key, value)
            Config.save()
            UI.success(f"Config: {key} = {value}")
        elif len(parts) == 1:
            val = Config.get(parts[0])
            UI.kv(parts[0], str(val) if val is not None else "(not set)")
        else:
            UI.header("CONFIGURATION", C.BCYAN)
            for k, v in sorted(Config.all().items()):
                UI.kv(f"  {k}", str(v))
            print(f"\n  {C.DIM}Usage: /config <key> <value> to change{C.RST}")

    def _cmd_agents(self):
        """Show sub-agent system status."""
        UI.header("SUB-AGENTS", C.BMAGENTA)
        for name, agent in self.agents.items():
            mem_count = len(agent._memory)
            UI.kv(f"  {name}", f"{agent.persona[:60]}  [{mem_count} memories]")
        print(f"\n  {C.DIM}Agent selection: auto-based on task classification{C.RST}")

    def _cmd_rl(self):
        """Show reinforcement learning stats."""
        UI.header("REINFORCEMENT LEARNING", C.BGREEN)
        stats = self.rl_tracker.get_stats()
        UI.kv("Strategies tracked", str(stats["strategies_tracked"]))
        UI.kv("Prompts tracked", str(stats["prompts_tracked"]))
        UI.kv("Tool chains tracked", str(stats["tool_chains_tracked"]))
        if stats["top_strategies"]:
            print(f"\n  {C.BBLUE}Top Strategies:{C.RST}")
            for key, score in stats["top_strategies"]:
                print(f"  {C.DIM}  {key}: {score:.2f}{C.RST}")

    def _self_reflect(self, query: str, answer: str, classification: Dict,
                      loop_result: str = "") -> Dict[str, Any]:
        """Post-turn self-evaluation. Feeds into RL tracker for continuous improvement."""
        try:
            eval_text = llm([
                {"role": "system", "content": (
                    "Rate how well this task was completed on a scale of 1-5.\n"
                    "Consider: completeness, correctness, helpfulness.\n"
                    "Reply with exactly 2 lines:\nSCORE: <1-5>\nNOTES: <brief reason>"
                )},
                {"role": "user", "content": (
                    f"TASK: {query[:300]}\n"
                    f"ANSWER: {answer[:500]}\n"
                    f"TOOLS USED: {'yes' if loop_result else 'no'}\n"
                    f"Rate this completion."
                )}
            ])
            score_match = re.search(r'SCORE:\s*([1-5])', eval_text)
            notes_match = re.search(r'NOTES:\s*(.*)', eval_text)
            score = int(score_match.group(1)) if score_match else 3
            notes = notes_match.group(1).strip() if notes_match else eval_text[:100]
        except Exception:
            score = 3
            notes = "Self-evaluation unavailable"

        # Feed into RL tracker
        task_type = classification.get("type", "unknown")
        strategy = "python_first" if classification.get("code") else "direct"
        self.rl_tracker.record_outcome(task_type, strategy, float(score))

        reflection = {"score": score, "notes": notes, "task_type": task_type, "strategy": strategy}
        # Store in global memory for long-term learning
        if score <= 2:
            self.global_memory._append_category("WEAKNESSES", f"score={score} task={query[:80]}: {notes}")
        elif score >= 4:
            self.global_memory._append_category("STRENGTHS", f"score={score} task={query[:80]}: {notes}")

        return reflection

    # --- Main Processing Pipeline ---
    def process_turn(self, user_input: str) -> str:
        self.turn_count += 1

        if self.mode == MODE_YOLO_N:
            self.yolo_remaining -= 1
            if self.yolo_remaining <= 0:
                self.mode = MODE_APPROVE
                UI.info("YOLO rounds exhausted -> approval mode")

        self.history.append({"role": "user", "content": user_input})

        # PHASE 1: Classify + select agent
        UI.subheader("Analyzing...")
        classification = self.orchestrator.classify(user_input)
        agent_name = self.orchestrator.select_agent(classification)
        UI.info(f"Type: {classification['type']} | Complexity: {classification['complexity']} | Tools: {classification['tools']} | Agent: {agent_name}")

        # PHASE 2: Sub-agent planning (if applicable)
        if agent_name == "planner" and agent_name in self.agents:
            UI.agent("Planner", "Decomposing task...")
            plan = self.agents["planner"].run(user_input, "\n".join(m.get("content", "") for m in self.history[-4:]))
            UI.info(plan[:300])
            # Add plan to reasoning context
            self.history.append({"role": "system", "content": f"[Plan]: {plan[:500]}"})

        # PHASE 3: Reason
        thoughts, actual_level = self.reasoning.reason(
            user_input, self.history, self.think_level, self.mode
        )
        reasoning_summary = "\n\n".join(thoughts)

        # PHASE 4: Agentic Loop (if tools/code needed)
        loop_result = ""
        loop_logs = []
        if classification.get("tools") or classification.get("code"):
            loop_result, loop_logs = self.loop.execute(
                user_input, reasoning_summary, self.history,
                self.mode, self.get_approval
            )

        # PHASE 5: Synthesize
        final_answer = self.orchestrator.synthesize(
            user_input, thoughts, loop_result,
            classification, self.history
        )

        # PHASE 6: Update State (with classification + level for episodic memory)
        self.orchestrator.update_state(
            user_input, final_answer, self.turn_count,
            classification=classification, think_level=actual_level
        )

        # PHASE 7: Self-reflection + RL feedback
        try:
            reflection = self._self_reflect(user_input, final_answer, classification, loop_result)
            if reflection["score"] <= 2:
                UI.warn(f"Self-eval: {reflection['score']}/5 — {reflection['notes']}")
            # Track tool chains for RL
            if loop_logs:
                tool_chain = [l.split("]")[0].strip("[") for l in loop_logs if l.startswith("[") and "] OK:" in l]
                if tool_chain:
                    self.rl_tracker.record_tool_chain(
                        classification.get("type", "unknown"),
                        tool_chain,
                        reflection["score"] >= 3
                    )
        except Exception:
            pass  # Don't fail the turn on self-reflection errors

        # PHASE 8: Auto-save session every N turns
        if self.turn_count % Config.get("auto_save_interval", AUTO_SAVE_INTERVAL) == 0:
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
    for d in [SESSIONS_DIR, TOOLS_DIR, TESTS_DIR, GLOBAL_MEMORY_DIR]:
        os.makedirs(d, exist_ok=True)
    AgenticChat().run()