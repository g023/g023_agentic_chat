# g023's Agentic Chat

[![Version](https://img.shields.io/badge/version-4.0.0-blue.svg)](https://github.com/g023/g023_agentic_chat)
[![Python](https://img.shields.io/badge/python-3.8+-green.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-orange.svg)](LICENSE)

A sophisticated multi-level reasoning engine with agentic memory, tool integration, user control modes, and self-improving AI agents. Built as a (primarily) single-file Python program using vanilla Python and local LLM integration.

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Usage](#usage)
- [Commands](#commands)
- [Memory System](#memory-system)
- [Global Memory](#global-memory)
- [Task Management](#task-management)
- [Testing](#testing)
- [Development](#development)
- [Contributing](#contributing)
- [License](#license)

## Overview

`g023's Agentic Chat` is an advanced conversational AI system that combines multi-depth reasoning, persistent memory, tool execution, user-guided interaction, and self-improvement capabilities. Unlike simple chatbots, this system maintains conversation continuity across sessions, uses tools to perform actions, adapts its reasoning depth based on query complexity, and learns from experience through reinforcement learning. 

The system is designed as a single-file Python application (`agentic_chat.py`) that integrates with a local Ollama server for LLM capabilities. It features a **6-level memory system**, **global cross-session memory**, **structured task decomposition**, **memory pruning/archiving**, **37+ agent tools**, **dynamic configuration**, **sub-agent system**, **reinforcement learning**, and comprehensive testing with **120 tests**.

## Key Features

### 🤖 Multi-Level Reasoning (v4.0 Enhanced)
- **Adaptive Depth**: Automatically selects reasoning complexity (Quick → Standard → Deep → Exhaustive)
- **Auto-Escalation**: Reasoning depth auto-escalates when working memory indicates complexity
- **Backtracking**: Agents can revise their reasoning if it goes off-track
- **Phase-Based Thinking**: Structured reasoning with query analysis, decomposition, evaluation, and synthesis

### 🧠 Agentic Memory System (v4.0 — 6 Levels + Global + Self-Reflection)
- **6-Level Memory**: Summary, Conversation, Facts, Episodes, Working, and Identity
- **LLM Compaction**: Token-count based compaction with LLM summarization of older entries
- **Global Memory**: Cross-session persistent memory for self-improvement over time
- **Memory Pruning**: Importance scoring, archiving, and configurable memory budgets
- **Persistent Sessions**: Memory survives across conversations and restarts
- **File-Backed Storage**: All memory stored as editable markdown files
- **Auto-Save**: Session state saved automatically every turn
- **Self-Reflection**: Post-turn evaluation feeds into reinforcement learning

### 🔧 Tool Integration (v4.0 Python-First Philosophy)
- **Protected Workspace**: Sandboxed file operations with path validation
- **Enhanced File Tools**: Read, write, append, delete, move, replace, insert, info, create directory
- **Python Execution**: Agents can use Python naturally to solve any problem
- **Shell Commands**: Run system commands (pip, git, etc.) with safety checks
- **Memory Tools**: Read/write all memory levels, search, global memory access
- **Task Tools**: Plan management, task decomposition, task context save/resume
- **Tool Call Parsing**: Robust multi-format parsing optimized for small models (7 formats including code blocks, triple quotes, case-insensitive matching, deduplication)
- **Examples in Prompts**: Tool listings include concrete usage examples so small models reliably call tools
- **User Approval**: Configurable approval modes (YOLO, Approve, Guided)
- **Python-First**: Agents prefer `python_exec` for all operations, avoiding large content in tool params

### 🎮 User Control & Dynamic Configuration
- **Interaction Modes**: YOLO (auto-approve), Approve (manual), Guided (step-by-step)
- **Dynamic Config**: Runtime-modifiable settings via `/config` command
- **Command System**: 33+ slash commands for session management
- **Task Management**: Structured task plans, pause/resume, progress tracking
- **Benchmarking**: Benchmark prompts and system messages to improve performance
- **Beautiful UI**: ANSI-colored terminal output with progress indicators

### 🤖 Sub-Agent System (v4.0 NEW)
- **PlannerAgent**: Task decomposition and step planning specialist
- **CoderAgent**: Python-first code writing and testing specialist
- **ReviewerAgent**: Code quality verification and testing specialist
- **Agent Memory**: Each sub-agent has private memory for specialization
- **Auto-Dispatch**: Orchestrator selects appropriate agent based on task classification

### 🧠 Reinforcement Learning (v4.0 NEW)
- **Outcome Tracking**: Scores strategy effectiveness per task type
- **EMA Smoothing**: Exponential Moving Average for stable learning
- **Strategy Selection**: Recommends best approaches based on past success
- **Prompt Evolution**: Tracks and improves prompt performance
- **Tool Chain Learning**: Learns which tool sequences work best
- **Self-Improvement**: Agents adapt based on cumulative experience

### 📊 Self-Improvement (v4.0 Enhanced)
- **Global Learning**: Agent accumulates insights, skills, and patterns across sessions
- **Tool Usage Tracking**: Logs tool effectiveness for optimization
- **Benchmark History**: Tracks prompt performance over time
- **Memory Pruning**: Automatically archives low-importance memories
- **Reinforcement Feedback**: Self-reflection after each turn improves future performance

## Screenshot
![screenshot](screenshot.png)

## Architecture

### Core Components

```
agentic_chat.py (Main Application — v4.0)
├── Config Class            # Dynamic runtime configuration (NEW v4.0)
├── UI Class                # Terminal output and formatting
├── LLM Interface           # Wrapper for _new_ollama.py
├── Tool System             # ToolResult, Tool, ToolRegistry (37+ tools)
├── ReinforcementTracker    # Self-improvement via RL (NEW v4.0)
├── SubAgent System         # PlannerAgent, CoderAgent, ReviewerAgent (NEW v4.0)
├── GlobalMemoryManager     # Cross-session persistent memory
├── MemoryManager           # 6-level memory with compaction & pruning
├── ReasoningEngine         # Multi-phase reasoning with auto-escalation
├── AgenticLoop             # Iterative tool execution with Python-first prompts
├── Orchestrator            # Classification, synthesis, state management, agent dispatch
├── AgenticChat             # Main interface and commands
└── Session Management      # Protected workspaces and state persistence
```

### Memory Architecture (v4.0)

The system uses a hierarchical memory system stored as files in session directories, plus a global memory layer:

- **L0 Summary** (`L0_SUMMARY.md`): LLM-compressed historical context
- **L1 Conversation** (`CONVERSATION.md`): Rolling summary of recent exchanges
- **L2 Facts** (`MEMORY.md`): Key facts, preferences, and decisions
- **L3 Episodes** (`EPISODES.md`): Detailed per-turn records with metadata
- **L4 Working** (`SCRATCH.md`): Structured working notes (goal, steps, vars, errors)
- **L5 Identity** (`GOAL.md`, `CONTEXT.md`): Session goals and context
- **Agent Memory** (`.agent_<name>_memory.json`): Sub-agent private memory (NEW v4.0)
- **Global** (`agentic_memory/`): Cross-session insights, skills, benchmarks, preferences

### Session Structure

```
sessions/
└── YYYYMMDD_HHMMSS_XXXXXX/
    ├── L0_SUMMARY.md      # L0 compressed history
    ├── CONVERSATION.md    # L1 conversation memory
    ├── MEMORY.md          # L2 factual memory
    ├── EPISODES.md        # L3 episode log
    ├── SCRATCH.md         # L4 working memory (structured template)
    ├── GOAL.md            # L5a identity/goal
    ├── CONTEXT.md         # L5b session context
    ├── PLAN.md            # Structured task plan
    ├── PROGRESS.md        # Progress tracking
    ├── TASK_CONTEXT.md    # Pause/resume state
    ├── ARCHIVE.md         # Pruned memories
    └── session_state.json # Serialized state

agentic_memory/                # Global memory (NEW v4.0)
├── INDEX.md               # Master index
├── INSIGHTS.md            # Cross-session lessons
├── USER_PREFS.md          # User preferences
├── BENCHMARKS.md          # Prompt benchmarks
├── SKILLS.md              # Agent capabilities
├── ISSUES.md              # Known issues
├── STRENGTHS.md           # What works well
├── WEAKNESSES.md          # Areas for improvement
└── TOOLS_LOG.md           # Tool usage patterns
```

## Installation

### Prerequisites

- **Python 3.8+**: Vanilla Python (no external dependencies)
- **Ollama Server**: Running locally at `http://localhost:11434`
- **g023's Qwen3 1.77B Model**: Loaded in Ollama 

*note:* you can **set the server for Ollama** in the **_new_ollama.py** file at top

*note:* you can install the 1.77B Qwen3 model with 

`ollama pull hf.co/g023/Qwen3-1.77B-g023-GGUF:Q8_0`

### Setup Steps

1. **Clone the repository**:
   ```bash
   git clone https://github.com/g023/g023_agentic_chat.git
   cd g023_agentic_chat
   ```

2. **Verify Ollama**:
   ```bash
   # Ensure Ollama server is running
   curl http://localhost:11434/api/tags
   ```


## Quick Start

1. **Start the chat**:
   ```bash
   python agentic_chat.py
   ```

2. **Set a goal** (optional):
   ```
   You > /goal Build a Python calculator application
   ```

3. **Ask questions or give tasks**:
   ```
   You > Create a simple calculator that can add and subtract numbers
   ```

4. **Use commands**:
   ```
   You > /status    # View current state
   You > /memory    # View factual memory
   You > /save      # Save session
   ```

## Usage

### Basic Interaction

The system responds to natural language queries and can perform tasks using tools. It automatically classifies queries and selects appropriate reasoning depth.

### Example Session

```
$ python agentic_chat.py

╔══════════════════════════════════════════════════════════════════════════╗
║  AGENTIC CHAT MASTERPIECE v4.0.0                                       ║
║  by g023                                                                ║
╚══════════════════════════════════════════════════════════════════════════╝

Session: 20260320_143000_abc123
Workspace: /path/to/sessions/20260320_143000_abc123
Thinking: ADAPTIVE | Mode: approve
Type /help for commands

You > What is the capital of France?

  ┌─ Analyzing...
  │ Type: question | Complexity: 1 | Tools: no

  ▶ Direct Response

  ✓ Reasoning done: 1 phases, 0 backtracks

  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   ANSWER

   The capital of France is Paris.

  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

You > /status

  ┌─ STATUS
  │ Session: 20260320_143000_abc123
  │ Workspace: /path/to/sessions/20260320_143000_abc123
  │ Turns: 1
  │ Thinking: ADAPTIVE
  │ Mode: approve
  │ History: 2 messages
  │ Tools Used: 0
  │ Backtracks: 0
  │ Verbose: OFF
  │
  │ Memory Levels:
  │   L1 conversation: CONVERSATION.md (1.2KB, 15 lines)
  │   L2 facts: MEMORY.md (0.8KB, 12 lines)
  │   L3 episodes: EPISODES.md (2.1KB, 28 lines)
  │   L4 working: SCRATCH.md (0.3KB, 5 lines)
  │   L5 goal: GOAL.md (0.1KB, 3 lines)
  │   L5 context: CONTEXT.md (1.5KB, 22 lines)
  │
  │ Recent Facts:
  │   - [14:30:15] User asked about France capital
  │   - [14:30:15] AI responded with Paris

You >
```

### Tool Usage

The system can execute tools when needed. For example:

```
You > Create a file called hello.txt with "Hello World"

  ┌─ Analyzing...
  │ Type: task | Complexity: 2 | Tools: yes

  ▶ Query Analysis
  ▶ Decomposition
  ▶ Critical Evaluation
  ▶ Synthesis

  ✓ Reasoning done: 4 phases, 0 backtracks

  ┌─ AGENTIC EXECUTION LOOP
  │ 🤖 Loop: Iteration 1/10

  🔧 Tool: write_file
     Args: path=hello.txt, content=Hello World

  Approve? [y/n/yolo/yolo N]: y

  ✓ Result: Written 11 chars to hello.txt

  🤖 Loop: Iteration 2/10

  DONE: File created successfully.

  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   ANSWER

   I've created the file `hello.txt` with the content "Hello World".

  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

## Commands

The system supports 30+ slash commands for session management:

### Session Management
- `/save` - Save current session state
- `/load <session_id>` - Load a previous session
- `/sessions` - List all saved sessions
- `/clear` - Clear conversation history

### Memory & Context (6 Levels)
- `/summary` - View L0 historical summary (compressed context)
- `/memory` - View factual memory (L2)
- `/conversation` - View conversation memory (L1)
- `/episodes` - View episode log (L3)
- `/search <query>` - Search across all memory levels
- `/goal [text]` - View/set current goal (L5a)
- `/context` - View session context (L5b)
- `/scratch [text]` - View/write working notes (L4)
- `/archive` - View archived (pruned) memories

### Task Management (v4.0)
- `/tasks` - View structured task plan with subtask statuses
- `/resume` - Resume a paused task from saved context
- `/plan` - View execution plan (raw)
- `/progress` - View progress tracker

### Global Memory (v4.0)
- `/global [category]` - View global cross-session memory
- `/prune` - Manually trigger memory pruning
- `/benchmark [prompt]` - Benchmark a prompt or view benchmark history

### Thinking & Control
- `/think <level>` - Set thinking depth (quick/standard/deep/exhaustive/adaptive)
- `/yolo [N]` - Auto-approve tools (all or next N rounds)
- `/approve` - Require manual approval for tools
- `/guided` - Step-by-step reasoning guidance

### Information
- `/status` - Full system status with memory levels
- `/config [key] [value]` - View or set runtime config values
- `/agents` - Show the sub-agent system status
- `/rl` - View reinforcement learning stats
- `/tools` - List available tools
- `/files` - List workspace files
- `/session` - Current session info
- `/history` - Recent conversation history
- `/verbose` - Toggle LLM output verbosity
- `/help` - Show all commands

## Memory System (v4.0 — 6 Levels + Global + Agent Memory)

The enhanced memory system ensures agents maintain continuity across conversations and learn over time:

### Level 0: Historical Summary (v4.0)
- **File**: `L0_SUMMARY.md`
- **Purpose**: LLM-compressed historical context from older conversations
- **Behavior**: When conversation memory exceeds token threshold (~8000 tokens), older entries are summarized by the LLM and stored here. Always included in agent context.

### Level 1: Conversation Memory
- **File**: `CONVERSATION.md`
- **Purpose**: Rolling summary of recent exchanges
- **Behavior**: Auto-compacts after 20 entries, keeps last 15
- **Example**:
  ```
  - [14:30:15] T1 User: What is Python?
    AI: Python is a programming language.
  - [14:31:22] T2 User: Show me an example
    AI: print("Hello, World!")
  ```

### Level 2: Factual Memory
- **File**: `MEMORY.md`
- **Purpose**: Key facts, preferences, and decisions
- **Behavior**: LLM-extracted important information
- **Example**:
  ```
  - [14:30:15] User prefers Python over JavaScript
  - [14:31:22] User is building a calculator app
  ```

### Level 3: Episode Memory
- **File**: `EPISODES.md`
- **Purpose**: Detailed per-turn records with metadata
- **Behavior**: Comprehensive log for debugging and analysis
- **Example**:
  ```
  ### Turn 1 — 2026-03-20 14:30:15
  **User**: What is Python?
  **Type**: question | **Complexity**: 1 | **Think**: QUICK
  **AI**: Python is a programming language.
  ---
  ```

### Level 4: Working Memory (v4.0 — Structured)
- **File**: `SCRATCH.md`
- **Purpose**: Structured working notes with template
- **Behavior**: Auto-populated with goal, current step, next step, variables, and errors
- **Template**:
  ```
  # Working Memory
  ## Current Goal
  Build a calculator
  ## Current Step
  Implementing addition
  ## Next Step
  Add subtraction
  ## Variables
  (none)
  ## Errors
  (none)
  ```

### Level 5: Identity Memory
- **Files**: `GOAL.md`, `CONTEXT.md`
- **Purpose**: Session goals and overall context
- **Behavior**: Defines who the agent is and what it's doing

### Agent Memory (v4.0)
- **Files**: `.agent_planner_memory.json`, `.agent_coder_memory.json`, `.agent_reviewer_memory.json`
- **Purpose**: Private per-sub-agent memory for specialization and continuity
- **Behavior**: Each sub-agent persists its own learned details

### Supplemental Memory Files (v4.0)
- **`ARCHIVE.md`**: Pruned low-importance memories (preserved for reference)
- **`TASK_CONTEXT.md`**: Saved task state for pause/resume capability
- **`PLAN.md`**: Structured task decomposition with subtask statuses

### Memory Compaction (v4.0)
When conversation memory exceeds the token threshold (~8000 tokens), the system:
1. Uses the LLM to summarize older conversation entries
2. Stores the summary in `L0_SUMMARY.md`
3. Keeps only the most recent 15 entries in `CONVERSATION.md`
4. The summary is always included in context, preventing loss of important information

### Memory Pruning (v4.0)
The system assigns importance scores to facts using heuristics:
- Higher scores for entries containing project details, preferences, decisions
- Lower scores for trivial entries (greetings, simple acknowledgments)
- Low-importance entries are moved to `ARCHIVE.md`
- Use `/prune` to manually trigger pruning

## Global Memory (v4.0)

Cross-session persistent memory stored in `agentic_memory/`:

| File | Purpose |
|------|---------|
| `INDEX.md` | Master index of all categories |
| `INSIGHTS.md` | Lessons learned across sessions |
| `USER_PREFS.md` | User preferences and patterns |
| `BENCHMARKS.md` | Prompt performance benchmarks |
| `SKILLS.md` | Accumulated agent capabilities |
| `ISSUES.md` | Known issues and workarounds |
| `STRENGTHS.md` | What the agent does well |
| `WEAKNESSES.md` | Areas for improvement |
| `TOOLS_LOG.md` | Tool usage patterns |

Global memory enables the agent to **learn over time** — insights from one session inform future sessions.

## Task Management (v4.0)

### Structured Task Decomposition
When the agent identifies a complex task, it can decompose it into subtasks with statuses:
- **pending** — Not yet started
- **in_progress** — Currently being worked on
- **completed** — Done
- **blocked** — Waiting on something

### Pause/Resume
Tasks can be paused and resumed across sessions:
1. Agent saves task context (goal, current step, variables, errors) to `TASK_CONTEXT.md`
2. Use `/resume` to reload the task context into working memory
3. The agent picks up exactly where it left off

### Structured Working Memory
`SCRATCH.md` uses a template with:
- **Current Goal**: What the agent is trying to accomplish
- **Current Step**: What it's doing right now
- **Next Step**: What comes next
- **Variables**: Key values being tracked
- **Errors**: Any errors encountered

## Tool System (v4.0)

### File Operations
| Tool | Description |
|------|-------------|
| `read_file` | Read a file from workspace |
| `write_file` | Create/overwrite a file (any type: .py, .txt, .md, etc.) |
| `append_file` | Append text to a file |
| `delete_file` | Delete a file |
| `list_files` | List directory contents |
| `search_files` | Search text in files |
| `create_directory` | Create directories (with parents) |
| `move_file` | Move or rename files |
| `file_info` | Get file metadata (size, dates, type) |
| `file_replace` | Find and replace text in files |
| `file_insert` | Insert content at a specific line |

### Execution
| Tool | Description |
|------|-------------|
| `python_exec` | Execute Python code (most powerful tool) |
| `run_shell` | Execute shell commands with safety checks |

### Memory
| Tool | Description |
|------|-------------|
| `memory_read/write/append` | Manage factual memory (L2) |
| `memory_search` | Search across all memory levels |
| `conversation_read` | Read conversation memory (L1) |
| `episodes_read` | Read episode log (L3) |
| `scratch_read/write` | Manage working memory (L4) |
| `goal_read/write` | Manage goals (L5a) |
| `context_read/write` | Manage context (L5b) |
| `summary_read` | Read L0 historical summary |
| `archive_read` | Read archived memories |

### Task Management
| Tool | Description |
|------|-------------|
| `plan_read/write` | Manage execution plan |
| `task_decompose` | Create task decomposition |
| `task_context_read/write` | Manage pause/resume state |

### Global Memory
| Tool | Description |
|------|-------------|
| `global_memory_read` | Read global memory by category |
| `global_memory_write` | Write to global memory |
| `global_memory_search` | Search across all global categories |

### Tool Call Format

The parser supports 7 formats for maximum compatibility with small models:

```
# Format 1: Pipe-separated (most common)
TOOL: write_file | path=hello.py | content=print("hello")

# Format 2: Function-call style
TOOL_CALL: read_file(path="hello.py")

# Format 3: Python exec with code block
TOOL: python_exec
```python
print(2 + 2)
```

# Format 4: Simple key=value (fallback)
TOOL: list_files path=.

# Format 5: write_file with code block for multi-line content
TOOL: write_file | path=my_tool.py
```python
def hello():
    print("Hello World")
```

# Format 6: Triple-quoted multi-line content
TOOL: write_file | path=script.py | content="""
def main():
    print("multi-line works!")
"""

# Format 7: No-space fallback
TOOL:write_file|path=test.txt|content=hello
```

The parser is case-insensitive (`Tool:`, `TOOL:`, `tool:` all work) and deduplicates calls.

## Development

### Code Structure

The entire core application is contained in `agentic_chat.py`. Key design principles:

- **Single File**: All logic in one file for simplicity 
- **Class-Based**: Clean separation of concerns
- **File-Backed**: Memory and state stored as editable files
- **Tool Pattern**: Extensible tool system
- **Session Isolation**: Each session in protected directory
- **Global Learning**: Cross-session memory for self-improvement

### Key Classes

- `AgenticChat`: Main interface and 33+ command dispatcher
- `Config`: Dynamic runtime configuration for agent-tunable settings
- `GlobalMemoryManager`: Cross-session persistent memory
- `MemoryManager`: 6-level memory with compaction, pruning, and task management
- `ReinforcementTracker`: EMA-based learning for prompts, strategies, and tool chains
- `SubAgent`: Base class for specialized Planner/Coder/Reviewer agents
- `ReasoningEngine`: Multi-phase reasoning with auto-escalation
- `AgenticLoop`: Iterative Python-first execution with enhanced agent prompts
- `Orchestrator`: Query classification, synthesis, and agent dispatch
- `Session`: Protected workspace management
- `ToolRegistry`: Registered tools

### Dependencies

- **External**: None (vanilla Python)
- **Local**: `_new_ollama.py` (LLM interface, not included)
- **System**: Ollama server with Qwen3 model

### Configuration

Key settings in `agentic_chat.py`:

```python
VERSION = "4.0.0"
MAX_ITERATIONS = 1         # Agent loop limit (runtime-configurable via Config)
MAX_TOOL_CALLS = 1255      # Tool call limit
AUTO_SAVE_INTERVAL = 1    # Save every turn
MEMORY_BUDGET = 16000     # Max chars for assembled memory
COMPACTION_TOKEN_THRESHOLD = 8000  # Trigger LLM compaction
MEMORY_ARCHIVE_THRESHOLD = 0.3     # Archive entries below this importance
SHELL_EXEC_TIMEOUT = 15    # Shell command timeout
```

### Testing

Five test suites with **120 total tests**:

```bash
# Unit tests (24 tests)
python TESTS/test_unit.py

# v3/v4 compatibility tests (33 tests)
python TESTS/test_v3_upgrade.py

# Integration tests (7 tests — requires Ollama)
python TESTS/test_integration.py

# Parser, prompts, classification, and workflow tests (23 tests)
python TESTS/test_fixes.py

# 100x upgrade tests (33 tests)
python TESTS/test_100x.py
```

### Extending the System

#### Adding Tools
```python
# In ToolRegistry._register_builtins()
r(Tool("my_tool", "Description", "param1, param2", my_function))
```

#### Adding Commands
```python
# In AgenticChat.handle_command()
handlers["/mycommand"] = self._cmd_mycommand
```

#### Adding Memory Levels
```python
# In MemoryManager
MEMORY_FILES["new_level"] = "NEW_LEVEL.md"
```

## Contributing

1. **Fork** the repository
2. **Create** a feature branch: `git checkout -b feature/my-feature`
3. **Write tests** for new functionality
4. **Implement** changes with TDD approach
5. **Run tests**: `python TESTS/test_unit.py && python TESTS/test_v3_upgrade.py && python TESTS/test_fixes.py && python TESTS/test_100x.py && python TESTS/test_integration.py`
6. **Commit** with clear messages: `git commit -m "Add my feature"`
7. **Push** and create a **Pull Request**

### Guidelines

- **TDD**: Write tests before code
- **Single File**: Keep all logic in `agentic_chat.py`
- **Documentation**: Update README and knowledge base files
- **Memory**: Consider how new features affect the 6-level memory system and sub-agent memory
- **Security**: Validate all file operations against workspace root

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Credits

**Author**: g023  
**Repository**: [https://github.com/g023/g023_agentic_chat](https://github.com/g023/g023_agentic_chat)

Built with vanilla Python and local LLM integration. Inspired by advanced reasoning systems and agentic AI architectures.
