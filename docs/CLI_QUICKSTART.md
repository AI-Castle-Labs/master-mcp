# Master MCP CLI - Quick Start Guide

## Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Make CLI executable (optional)
chmod +x src/cli.py
```

## Usage

### Start Interactive CLI

```bash
python src/cli.py
```

### Step-by-Step Flow

1. **Enter API Keys** (optional, but recommended)
   - OpenAI API Key
   - Anthropic API Key  
   - Supermemory API Key (optional)

2. **MCP Discovery**
   - System automatically scans for MCP servers
   - Shows discovered MCPs in a table

3. **Select MCPs**
   - Choose "all" to connect to all discovered MCPs
   - Or select specific MCPs by number/name

4. **Server Initialization**
   - System connects to selected MCPs
   - Shows connection status and tool counts

5. **Interactive Query Shell**
   - Enter queries directly
   - Use commands: `help`, `status`, `list`, `exit`

## Example Session

```
╔═══════════════════════════════════════════════════════════╗
║          Master MCP Server - Interactive CLI              ║
╚═══════════════════════════════════════════════════════════╝

📝 API Key Configuration
Enter your API keys (press Enter to skip):

OpenAI API Key: sk-...
✅ Configured 1 API key(s)

🔍 Scanning for MCP Servers...
✅ Discovered 2 MCP server(s)

📋 MCP Selection
Connect to all discovered MCPs? [Y/n]: y
✅ Selected all 2 MCP(s)

🚀 Initializing Master MCP Server...
🔌 Connecting to MCP servers...
✅ Connected to 2 MCP server(s):
  • mcp-router (5 tools)
  • api-supermemory-ai (3 tools)

✅ Server ready! Entering interactive mode...
Type 'help' for commands, 'exit' to quit

master-mcp> What's the best model for debugging?
```

## CLI Commands

- `help` - Show help message
- `status` - Show server status  
- `list` - List all connected MCPs and tools
- `exit` - Exit the CLI

## Query Examples

```
master-mcp> What's the best model for debugging?
master-mcp> Search my memory for previous conversations
master-mcp> Analyze my codebase structure
```

## Features

- ✅ **Auto-Discovery**: Automatically finds MCP servers
- ✅ **Interactive Setup**: Guided API key and MCP selection
- ✅ **File System Scanning**: Discovers MCPs from files
- ✅ **Real-Time Queries**: Interactive query shell
- ✅ **Rich UI**: Beautiful terminal interface

## Troubleshooting

### No MCPs Found
- Check `~/.cursor/mcp.json` exists
- Verify MCP server scripts are in workspace
- Check file permissions

### Connection Failures
- Verify MCP server scripts are executable
- Check Python paths are correct
- Review error messages in status

### API Key Issues
- Keys are optional (uses rule-based routing if missing)
- Keys are stored in session only (not saved)
- Check key format and permissions

## Advanced Usage

### Skip API Keys
Press Enter to skip API key prompts. System will use rule-based routing.

### Select Specific MCPs
When prompted, enter numbers or names:
```
Enter selection: 1,3
# or
Enter selection: mcp-router,api-supermemory-ai
```

### Environment Variables
You can also set API keys via environment variables:
```bash
export OPENAI_API_KEY=sk-...
export ANTHROPIC_API_KEY=sk-ant-...
python src/cli.py
```

## Next Steps

- Read the full [README.md](README.md) for detailed documentation
- Check [CLI workflow documentation](personal/cli-terminal-setup.md) for implementation details
- Explore multi-agent queries with `@multi_agent_query`



