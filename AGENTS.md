# MASTER MCP ORCHESTRATOR

**Generated:** 2026-01-03T09:49:08Z
**Parent:** ../AGENTS.md

## OVERVIEW

Central MCP server orchestrating multiple MCP servers with AI-powered query routing, multi-agent coordination (CrewAI), and automatic MCP discovery from Cursor config.

## STRUCTURE

```
master-mcp/
├── src/
│   ├── master_mcp_server.py   # Core orchestrator (972 lines)
│   ├── mcp_client.py          # JSON-RPC client for MCP servers
│   ├── ai_router.py           # AI-powered routing with fallback
│   ├── query_analyzer.py      # Intent detection, MCP suggestion
│   ├── cli.py                 # Interactive CLI with Rich UI
│   ├── simple_multi_mcp.py    # Fallback multi-MCP handler
│   ├── memory_logger.py       # Supermemory integration
│   ├── usage_tracker.py       # Call statistics
│   ├── context_efficiency_tracker.py
│   ├── docker_sandbox.py      # Placeholder for sandboxing
│   └── mcp_sandbox_tool.py    # MCP tool sandboxing
├── tests/                     # Pytest-based tests
│   ├── conftest.py
│   └── test_memory_logger.py
├── examples/
│   └── ai_routing_example.py
├── search_memory.py           # Memory search utilities
└── personal/                  # Workflow docs (gitignored)
```

## WHERE TO LOOK

| Task | File | Key Symbol |
|------|------|------------|
| Main server entry | master_mcp_server.py:925 | `main()` |
| Query routing | master_mcp_server.py:447 | `_handle_query_mcp()` |
| Multi-agent orchestration | master_mcp_server.py:768 | `_handle_multi_agent_query()` |
| AI routing logic | ai_router.py:34 | `AIRouter` class |
| Rule-based routing | query_analyzer.py:31 | `QueryAnalyzer` class |
| MCP auto-discovery | master_mcp_server.py:174 | `_auto_detect_mcps()` |
| Tool selection | master_mcp_server.py:851 | `_find_best_tool()` |
| Reflection on failure | master_mcp_server.py:524 | Retry with suggested tools |
| MCP client | mcp_client.py:36 | `MCPClient` class |

## CODE MAP

### Core Classes

| Symbol | Location | Role |
|--------|----------|------|
| `MasterMCPServer` | master_mcp_server.py:64 | Main orchestrator class |
| `MCPClient` | mcp_client.py:36 | JSON-RPC client for MCP servers |
| `MCPTool` | mcp_client.py:17 | Tool metadata dataclass |
| `MCPResponse` | mcp_client.py:26 | Response dataclass |
| `AIRouter` | ai_router.py:34 | AI-powered routing with fallback |
| `QueryAnalyzer` | query_analyzer.py:31 | Rule-based intent detection |
| `QueryIntent` | query_analyzer.py:11 | Intent enum (MODEL_SELECTION, CODE_ANALYSIS, etc.) |
| `QueryAnalysis` | query_analyzer.py:20 | Analysis result dataclass |

### Query Intent Types
```python
QueryIntent.MODEL_SELECTION    # "which model", "best model for X"
QueryIntent.CODE_ANALYSIS      # "analyze codebase", "dependencies"
QueryIntent.CODE_GENERATION    # "generate code", "implement X"
QueryIntent.MEMORY_MANAGEMENT  # "remember", "recall", "store"
QueryIntent.GENERAL            # Default fallback
```

### MCP Capabilities (ai_router.py:89)
| MCP Name | Intents | Key Tools |
|----------|---------|-----------|
| mcp-router | MODEL_SELECTION | route_query, get_model_recommendation |
| mcp-coding-agent | CODE_ANALYSIS | analyze_codebase, rag_search |
| api-supermemory-ai | MEMORY_MANAGEMENT | search, addMemory |
| MCP_DOCKER | CODE_ANALYSIS, GENERAL | list_commits, get_file_contents |

## CONVENTIONS

### MCP Server Registration
```python
# In config.json
{
  "mcp_servers": {
    "name": {
      "command": "python3",
      "args": ["/path/to/server.py"],
      "env": {}
    }
  }
}
```

### Query Routing Flow
1. `QueryAnalyzer.analyze()` or `AIRouter.analyze()` determines intent
2. `_handle_query_mcp()` selects MCP and tool
3. `_find_best_tool()` matches query to tool
4. `_extract_tool_arguments()` builds tool args from query
5. On failure: `reflect_on_failure()` suggests alternative tools

### Environment Variables
```bash
MASTER_MCP_CONFIG=/path/to/config.json
MASTER_MCP_USE_AI=true                    # Enable AI routing
MASTER_MCP_AI_MODEL=gpt-4o-mini          # Model for routing
MASTER_MCP_AI_PROVIDER=openai            # openai or anthropic
MASTER_MCP_ENABLE_MEMORY_LOGGING=true    # Log to supermemory
```

## ANTI-PATTERNS

- **NEVER** skip `_auto_detect_mcps()` - always auto-detect first, then merge config
- **NEVER** block on MCP connections - use async/await properly
- **NEVER** route to "master-mcp" itself - causes recursion
- **AVOID** CrewAI when not installed - check `HAS_CREWAI` flag first
- **AVOID** logging tokens/secrets in memory logger
- **AVOID** hardcoded debug paths (currently writes to `.cursor/debug.log`)

## TOOLS EXPOSED

| Tool | Description |
|------|-------------|
| `query_mcp` | Intelligent routing to best MCP/tool |
| `list_mcps` | List connected MCPs and their tools |
| `call_mcp_tool` | Direct tool call on specific MCP |
| `multi_agent_query` | CrewAI multi-agent orchestration |

## COMMANDS

```bash
# Interactive CLI (recommended)
python src/cli.py

# MCP server mode (for Cursor integration)
python src/master_mcp_server.py

# With custom config
MASTER_MCP_CONFIG=./config.json python src/master_mcp_server.py

# AI routing with Anthropic
MASTER_MCP_AI_PROVIDER=anthropic ANTHROPIC_API_KEY=xxx python src/cli.py
```

## NOTES

- **Fallback chain**: AIRouter → QueryAnalyzer (rule-based) → direct tool match
- **CrewAI optional**: Falls back to `SimpleMultiMCPHandler` if not installed
- **Auto-discovers MCPs** from `~/.cursor/mcp.json` on startup
- **Reflection**: On tool failure, AI analyzes error and suggests alternatives
- **Debug logging**: Hardcoded path `.cursor/debug.log` in `_debug_log_server()`
- **Protocol version**: Uses MCP protocol `2024-11-05`
