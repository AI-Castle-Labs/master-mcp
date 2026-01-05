# Quick Start Guide

## Installation

```bash
cd master-mcp
pip install -r requirements.txt
```

## Configuration

### Option 1: Auto-Detection (Recommended)

The master MCP will automatically detect MCP servers in your workspace:

- `mcp-router` - Auto-detected if exists
- `mcp-coding-agent` - Auto-detected if exists

### Option 2: Manual Configuration

Create `config.json`:

```json
{
  "mcp_servers": {
    "mcp-router": {
      "command": "python3",
      "args": ["/path/to/mcp-router/src/mcp_server.py"],
      "env": {}
    },
    "mcp-coding-agent": {
      "command": "python3",
      "args": ["/path/to/mcp-coding-agent/src/main.py"],
      "env": {}
    }
  }
}
```

Set environment variable:
```bash
export MASTER_MCP_CONFIG=/path/to/config.json
```

## Cursor Integration

Add to `~/.cursor/mcp.json`:

```json
{
  "version": "1.0",
  "mcpServers": {
    "master-mcp": {
      "command": "python3",
      "args": ["/path/to/master-mcp/src/master_mcp_server.py"],
      "env": {}
    }
  }
}
```

## Usage Examples

### In Cursor

```
@master-mcp query_mcp "What model should I use for debugging?"
```

### Direct Tool Call

```
@master-mcp call_mcp_tool mcp_name="mcp-router" tool_name="get_model_recommendation" arguments={"query": "debugging code"}
```

### List All MCPs

```
@master-mcp list_mcps
```

## How It Works

1. **Query Analysis**: Analyzes your query to determine intent
2. **MCP Selection**: Selects appropriate MCP(s) based on query keywords
3. **Tool Selection**: Chooses the best tool from selected MCPs
4. **Execution**: Calls the tool(s) and gets responses
5. **Aggregation**: Combines responses if multiple MCPs were queried
6. **Response**: Returns formatted result

## Example Flow

**Query**: "What model should I use for debugging?"

1. Analyzer detects: `MODEL_SELECTION` intent
2. Routes to: `mcp-router`
3. Selects tool: `get_model_recommendation`
4. Calls tool with: `{"query": "debugging code", "strategy": "quality"}`
5. Returns: Model recommendation with reasoning





