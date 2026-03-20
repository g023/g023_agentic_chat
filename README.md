# g023_agentic_chat

[![Version](https://img.shields.io/badge/version-2.0.0-blue.svg)](https://github.com/g023/g023_agentic_chat)
[![Python](https://img.shields.io/badge/python-3.8+-green.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-orange.svg)](LICENSE)

A sophisticated multi-level reasoning engine with agentic memory, tool integration, and user control modes. Built as a (primarily) single-file Python program using vanilla Python and local LLM integration.

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Usage](#usage)
- [Commands](#commands)
- [Memory System](#memory-system)
- [Testing](#testing)
- [Development](#development)
- [Contributing](#contributing)
- [License](#license)

## Overview

`g023_agentic_chat` is an advanced conversational AI system that combines multi-depth reasoning, persistent memory, tool execution, and user-guided interaction. Unlike simple chatbots, this system maintains conversation continuity across sessions, uses tools to perform actions, and adapts its reasoning depth based on query complexity.

The system is designed as a single-file Python application (`agentic_chat.py`) that integrates with a local Ollama server for LLM capabilities. It features a 5-level memory system, protected workspace management, and comprehensive testing.

## Key Features

### 🤖 Multi-Level Reasoning
- **Adaptive Depth**: Automatically selects reasoning complexity (Quick → Standard → Deep → Exhaustive)
- **Backtracking**: Agents can revise their reasoning if it goes off-track
- **Phase-Based Thinking**: Structured reasoning with query analysis, decomposition, evaluation, and synthesis

### 🧠 Agentic Memory System
- **5-Level Memory**: Conversation, Facts, Episodes, Working, and Identity
- **Persistent Sessions**: Memory survives across conversations and restarts
- **File-Backed Storage**: All memory stored as editable markdown files
- **Auto-Save**: Session state saved automatically every turn

### 🔧 Tool Integration
- **Protected Workspace**: Sandboxed file operations with path validation
- **Built-in Tools**: File I/O, Python execution, memory management, search
- **Tool Call Parsing**: Robust multi-format parsing for small models
- **User Approval**: Configurable approval modes (YOLO, Approve, Guided)

### 🎮 User Control
- **Interaction Modes**: YOLO (auto-approve), Approve (manual), Guided (step-by-step)
- **Command System**: Rich slash commands for session management
- **Beautiful UI**: ANSI-colored terminal output with progress indicators


![screenshot](screenshot.png)

## Architecture

### Core Components

```
agentic_chat.py (Main Application)
├── UI Class              # Terminal output and formatting
├── LLM Interface         # Wrapper for _new_ollama.py
├── Tool System           # ToolResult, Tool, ToolRegistry
├── MemoryManager         # 5-level memory orchestration
├── ReasoningEngine       # Multi-phase reasoning with backtracking
├── AgenticLoop           # Iterative tool execution
├── Orchestrator          # Classification, synthesis, state management
├── AgenticChat           # Main interface and command handling
└── Session Management    # Protected workspaces and state persistence
```

### Memory Architecture

The system uses a hierarchical memory system stored as markdown files in session directories:

- **L1 Conversation** (`CONVERSATION.md`): Rolling summary of recent exchanges
- **L2 Facts** (`MEMORY.md`): Key facts, preferences, and decisions
- **L3 Episodes** (`EPISODES.md`): Detailed per-turn records with metadata
- **L4 Working** (`SCRATCH.md`): Current task notes and scratch pad
- **L5 Identity** (`GOAL.md`, `CONTEXT.md`): Session goals and context

### Session Structure

```
sessions/
└── YYYYMMDD_HHMMSS_XXXXXX/
    ├── CONVERSATION.md    # L1 memory
    ├── MEMORY.md          # L2 memory
    ├── EPISODES.md        # L3 memory
    ├── SCRATCH.md         # L4 memory
    ├── GOAL.md            # L5a identity
    ├── CONTEXT.md         # L5b identity
    ├── PLAN.md            # Execution plans
    ├── PROGRESS.md        # Progress tracking
    └── session_state.json # Serialized state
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
║  AGENTIC CHAT MASTERPIECE v2.0.0                                       ║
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

The system supports rich slash commands for session management:

### Session Management
- `/save` - Save current session state
- `/load <session_id>` - Load a previous session
- `/sessions` - List all saved sessions
- `/clear` - Clear conversation history

### Memory & Context
- `/memory` - View factual memory (L2)
- `/conversation` - View conversation memory (L1)
- `/episodes` - View episode log (L3)
- `/search <query>` - Search across all memory levels
- `/goal [text]` - View/set current goal (L5a)
- `/context` - View session context (L5b)
- `/scratch [text]` - View/write working notes (L4)

### Thinking & Control
- `/think <level>` - Set thinking depth (quick/standard/deep/exhaustive/adaptive)
- `/yolo [N]` - Auto-approve tools (all or next N rounds)
- `/approve` - Require manual approval for tools
- `/guided` - Step-by-step reasoning guidance

### Information
- `/status` - Full system status with memory levels
- `/tools` - List available tools
- `/files` - List workspace files
- `/session` - Current session info
- `/history` - Recent conversation history
- `/verbose` - Toggle LLM output verbosity
- `/help` - Show all commands

## Memory System

The 5-level memory system ensures agents maintain continuity across conversations:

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

### Level 4: Working Memory
- **File**: `SCRATCH.md`
- **Purpose**: Agent's current task notes and scratch pad
- **Behavior**: Temporary working space for complex tasks

### Level 5: Identity Memory
- **Files**: `GOAL.md`, `CONTEXT.md`
- **Purpose**: Session goals and overall context
- **Behavior**: Defines who the agent is and what it's doing

## Development

### Code Structure

The entire core application is contained in `agentic_chat.py`. Key design principles:

- **Single File**: All logic in one file for simplicity 
- **Class-Based**: Clean separation of concerns
- **File-Backed**: Memory and state stored as editable files
- **Tool Pattern**: Extensible tool system
- **Session Isolation**: Each session in protected directory

### Key Classes

- `AgenticChat`: Main interface and command dispatcher
- `MemoryManager`: Orchestrates 5-level memory system
- `ReasoningEngine`: Multi-phase reasoning with backtracking
- `AgenticLoop`: Iterative tool execution
- `Orchestrator`: Query classification and synthesis
- `Session`: Protected workspace management
- `ToolRegistry`: Tool registration and execution

### Dependencies

- **External**: None (vanilla Python)
- **Local**: `_new_ollama.py` (LLM interface, not included)
- **System**: Ollama server with Qwen3 model

### Configuration

Key constants in `agentic_chat.py`:

```python
VERSION = "2.0.0"
THINK_QUICK = 1  # Reasoning depths
MAX_ITERATIONS = 10  # Agent loop limit
MAX_TOOL_CALLS = 15  # Tool call limit
AUTO_SAVE_INTERVAL = 1  # Save every turn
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
5. **Run tests**: `python TESTS/test_unit.py && python TESTS/test_integration.py`
6. **Commit** with clear messages: `git commit -m "Add my feature"`
7. **Push** and create a **Pull Request**

### Guidelines

- **TDD**: Write tests before code
- **Single File**: Keep all logic in `agentic_chat.py`
- **Documentation**: Update README and knowledge base files
- **Memory**: Consider how new features affect the 5-level memory system
- **Security**: Validate all file operations against workspace root

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Credits

**Author**: g023  
**Repository**: [https://github.com/g023/g023_agentic_chat](https://github.com/g023/g023_agentic_chat)

Built with vanilla Python and local LLM integration. Inspired by advanced reasoning systems and agentic AI architectures.
