import os
import sys
import json
import asyncio
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any

# Suppress verbose logging from all modules
logging.basicConfig(level=logging.ERROR)
for logger_name in ['src.master_mcp_server', 'src.mcp_client', 'src.ai_router',
                    'src.docker_sandbox',
                    'src.simple_multi_mcp', 'httpx', 'openai', 'anthropic']:
    logging.getLogger(logger_name).setLevel(logging.ERROR)

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import required libraries
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.prompt import Prompt, Confirm
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich import box
    HAS_RICH = True
except ImportError:
    HAS_RICH = False

from src.master_mcp_server import MasterMCPServer
from src.mcp_client import MCPClient

logger = logging.getLogger(__name__)


class FileSystemAgent:
    """Agent that checks computer files and discovers MCPs."""
    
    def __init__(self, workspace_root: Path):
        self.workspace_root = workspace_root
        self.discovered_mcps: Dict[str, Dict] = {}
    
    def scan_for_mcps(self) -> Dict[str, Dict]:
        """Scan file system for MCP servers."""
        discovered = {}
        search_paths = [
            self.workspace_root,
            self.workspace_root.parent if self.workspace_root.parent else Path.cwd(),
            Path.home() / ".cursor",
        ]
        
        for search_path in search_paths:
            mcp_json_paths = [
                search_path / "mcp.json",
                search_path / ".cursor" / "mcp.json",
                Path.home() / ".cursor" / "mcp.json",
            ]
            
            for mcp_json_path in mcp_json_paths:
                if mcp_json_path.exists():
                    try:
                        with open(mcp_json_path, 'r') as f:
                            config = json.load(f)
                            mcp_servers = config.get("mcpServers", {})
                            for name, server_config in mcp_servers.items():
                                if name not in discovered:
                                    discovered[name] = {
                                        "name": name,
                                        "config": server_config,
                                        "source": str(mcp_json_path),
                                        "type": "mcp.json"
                                    }
                    except Exception as e:
                        pass
        
        workspace_dirs = [self.workspace_root]
        for workspace_dir in workspace_dirs:
            if not workspace_dir.exists(): continue
            for item in workspace_dir.iterdir():
                if item.is_dir():
                    mcp_files = [item / "src" / "mcp_server.py", item / "src" / "main.py", item / "main.py"]
                    for mcp_file in mcp_files:
                        if mcp_file.exists():
                            mcp_name = item.name
                            if mcp_name not in discovered:
                                discovered[mcp_name] = {
                                    "name": mcp_name,
                                    "config": {"command": "python3", "args": [str(mcp_file)], "env": {}},
                                    "source": str(item),
                                    "type": "python_script"
                                }
        self.discovered_mcps = discovered
        return discovered


class MCPCLI:
    """Interactive CLI for Master MCP Server."""
    
    def __init__(self):
        self.console = Console() if HAS_RICH else None
        self.server: Optional[MasterMCPServer] = None
        self.workspace_root = Path.cwd()
        self.fs_agent = FileSystemAgent(self.workspace_root)
        self.api_keys: Dict[str, str] = {}

    def print(self, *args, **kwargs):
        if self.console: self.console.print(*args, **kwargs)
        else: print(*args)

    def show_banner(self):
        banner = """
[bold cyan]
 ███╗   ███╗ █████╗ ███████╗████████╗███████╗██████╗       ███╗   ███╗ ██████╗██████╗ 
 ████╗ ████║██╔══██╗██╔════╝╚══██╔══╝██╔════╝██╔══██╗      ████╗ ████║██╔════╝██╔══██╗
 ██╔████╔██║███████║███████╗   ██║   █████╗  ██████╔╝█████╗██╔████╔██║██║     ██████╔╝
 ██║╚██╔╝██║██╔══██║╚════██║   ██║   ██╔══╝  ██╔══██╗╚════╝██║╚██╔╝██║██║     ██╔═══╝ 
 ██║ ╚═╝ ██║██║  ██║███████║   ██║   ███████╗██║  ██║      ██║ ╚═╝ ██║╚██████╗██║     
 ╚═╝     ╚═╝╚═╝  ╚═╝╚══════╝   ╚═╝   ╚══════╝╚═╝  ╚═╝      ╚═╝     ╚═╝ ╚═════╝╚═╝     
[/bold cyan]
[bold white]Master MCP - Unified Control Terminal[/bold white]
[dim]v1.0.0 - Orchestrating your MCP Ecosystem[/dim]
"""
        self.print(banner)

    def collect_api_keys(self):
        self.print("\n[bold yellow]🔑 API Key Configuration[/bold yellow]")
        if "OPENAI_API_KEY" not in os.environ:
            key = Prompt.ask("Enter [bold green]OpenAI API Key[/bold green]", password=True)
            if key: os.environ["OPENAI_API_KEY"] = key
            self.api_keys["openai"] = key
        else:
            self.print("  ✅ OpenAI API Key found in environment")

        if "ANTHROPIC_API_KEY" not in os.environ:
            if Confirm.ask("  Add an Anthropic API Key?", default=False):
                key = Prompt.ask("  Enter [bold green]Anthropic API Key[/bold green]", password=True)
                if key: os.environ["ANTHROPIC_API_KEY"] = key
                self.api_keys["anthropic"] = key

    def discover_mcps(self) -> Dict[str, Dict]:
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as progress:
            progress.add_task(description="Scanning for MCP servers...", total=None)
            return self.fs_agent.scan_for_mcps()

    def display_mcps(self, mcps: Dict[str, Dict]):
        self.print()
        table = Table(title="🔍 Discovered MCP Servers", box=box.ROUNDED)
        table.add_column("Name", style="cyan")
        table.add_column("Type", style="green")
        table.add_column("Source", style="dim", max_width=50)
        for name, info in mcps.items():
            source = info["source"]
            if len(source) > 50:
                source = "..." + source[-47:]
            table.add_row(name, info["type"], source)
        self.print(table)

    def select_mcps(self, mcps: Dict[str, Dict]) -> List[str]:
        if not mcps: return []
        self.print()
        selected_raw = Prompt.ask("[bold]Select MCPs[/bold] (comma-separated or 'all')", default="all")
        if selected_raw.strip().lower() == "all": return list(mcps.keys())
        return [s.strip() for s in selected_raw.split(",") if s.strip() in mcps]

    def create_config(self, mcps: Dict[str, Dict], selected: List[str]) -> Path:
        config = {"mcpServers": {name: mcps[name]["config"] for name in selected}}
        config_path = Path.home() / ".master-mcp" / "config.json"
        config_path.parent.mkdir(exist_ok=True)
        with open(config_path, 'w') as f: json.dump(config, f, indent=2)
        return config_path

    async def initialize_server(self, config_path: Path) -> bool:
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as progress:
            progress.add_task(description="Connecting to MCP servers...", total=None)
            try:
                self.server = MasterMCPServer(config_path=str(config_path))
                await self.server._connect_all_mcps()
                return True
            except Exception as e:
                self.print(f"[bold red]❌ Failed to initialize: {e}[/bold red]")
                return False

    def show_status(self):
        if not self.server: return
        connected = len(self.server.clients)
        mcp_names = ", ".join(self.server.clients.keys())
        self.print(f"\n[bold green]✅ Connected to {connected} MCP(s):[/bold green] {mcp_names}")

    async def interactive_shell(self):
        if not self.server: return
        self.print("\n[bold green]Ready![/bold green] Type your questions below. Type [bold]help[/bold] for commands.\n")
        
        while True:
            try:
                query = Prompt.ask("[bold cyan]>[/bold cyan]")
                if not query or query.strip().lower() == "exit": break
                if query.strip().lower() == "help": self.print_help(); continue
                if query.strip().lower() == "status": self.show_status(); continue
                if query.strip().lower() == "list": await self.list_mcps(); continue
                if query.strip().lower() == "clear": os.system('clear' if os.name != 'nt' else 'cls'); continue
                await self.process_query(query)
            except KeyboardInterrupt: 
                self.print("\n[dim]Interrupted. Type 'exit' to quit.[/dim]")
            except EOFError: break

    def print_help(self):
        help_text = """
[bold cyan]Commands:[/bold cyan]
  [green]help[/green]    - Show this help
  [green]status[/green]  - Show connection status
  [green]list[/green]    - List connected MCPs and tools
  [green]clear[/green]   - Clear screen
  [green]exit[/green]    - Exit

[bold cyan]Usage:[/bold cyan]
  Just type your question naturally!
  
  Examples:
    "What model should I use for debugging?"
    "Search my memory for previous conversations"
    "Recommend a model for code analysis"
"""
        self.print(Panel(help_text.strip(), title="Help", border_style="cyan"))

    async def list_mcps(self):
        if not self.server: return
        table = Table(title="Connected MCPs", box=box.ROUNDED)
        table.add_column("MCP", style="cyan")
        table.add_column("Tools", style="green")
        for name, client in self.server.clients.items():
            tools = ", ".join([t.name for t in client.tools[:4]])
            if len(client.tools) > 4: tools += f" (+{len(client.tools)-4} more)"
            table.add_row(name, tools)
        self.print(table)

    async def process_query(self, query: str):
        if not self.server: return
        try:
            with Progress(SpinnerColumn(), TextColumn("[dim]Thinking...[/dim]"), transient=True) as progress:
                progress.add_task(description="", total=None)
                
                # Use simple handler for clean chat experience
                if self.server.simple_mcp_handler:
                    result_dict = await self.server.simple_mcp_handler.process_query(query)
                    response_text = result_dict.get("summary", str(result_dict))
                else:
                    from mcp.types import TextContent
                    result = await self.server._handle_multi_agent_query({
                        "query": query,
                        "force_mcps": None,
                        "mcp_assignments": {}
                    })
                    response_text = result[0].text if result else "No response"
                    try:
                        data = json.loads(response_text)
                        if isinstance(data, dict) and "summary" in data:
                            response_text = data["summary"]
                    except: pass
            
            # Display response
            self.print()
            self.print(Panel(response_text, border_style="green", padding=(1, 2)))
            self.print()
            
        except Exception as e:
            self.print(f"\n[bold red]❌ Error: {e}[/bold red]\n")

    async def run(self):
        try:
            self.show_banner()
            self.collect_api_keys()
            mcps = self.discover_mcps()
            self.display_mcps(mcps)
            selected = self.select_mcps(mcps)
            if not selected: 
                self.print("[yellow]No MCPs selected. Exiting.[/yellow]")
                return
            config_path = self.create_config(mcps, selected)
            if await self.initialize_server(config_path):
                self.show_status()
                await self.interactive_shell()
        except KeyboardInterrupt: 
            self.print("\n[bold yellow]👋 Goodbye![/bold yellow]")
        except Exception as e: 
            self.print(f"[bold red]❌ Fatal error: {e}[/bold red]")
        finally:
            if self.server:
                for client in self.server.clients.values(): 
                    await client.disconnect()
            self.print("[dim]Disconnected.[/dim]")


async def main():
    if not HAS_RICH:
        print("Error: rich library required. Install with: pip install rich")
        sys.exit(1)
    cli = MCPCLI()
    await cli.run()


if __name__ == "__main__":
    asyncio.run(main())
