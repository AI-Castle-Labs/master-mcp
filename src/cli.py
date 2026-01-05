import os
import sys
import json
import asyncio
import logging
import time
from pathlib import Path
from typing import Dict, List, Optional, Any

# Configure logging - show INFO for our modules, suppress verbose external libraries
logging.basicConfig(level=logging.INFO, format='%(name)s: %(message)s')
for logger_name in ['httpx', 'openai', 'anthropic', 'httpcore']:
    logging.getLogger(logger_name).setLevel(logging.ERROR)
# Show INFO level for our modules to help debug issues
for logger_name in ['src.simple_multi_mcp', 'src.master_mcp_server']:
    logging.getLogger(logger_name).setLevel(logging.INFO)

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import required libraries
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.prompt import Prompt, Confirm
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich.live import Live
    from rich.text import Text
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
    
    def _get_source_type(self, path: Path) -> str:
        """Determine the source type based on config file path."""
        path_str = str(path).lower()
        if ".cursor" in path_str:
            return "Cursor"
        elif "claude" in path_str:
            return "Claude Desktop"
        elif ".vscode" in path_str or "code" in path_str:
            return "VS Code"
        elif "windsurf" in path_str or "codeium" in path_str:
            return "Windsurf"
        elif "zed" in path_str:
            return "Zed"
        elif ".mcp" in path_str:
            return "MCP Config"
        else:
            return "Config"
    
    def scan_for_mcps(self) -> Dict[str, Dict]:
        """Scan file system for MCP servers from multiple IDE/editor configs."""
        discovered = {}
        
        # MCP config locations for various editors/IDEs
        mcp_config_paths = [
            # Cursor
            Path.home() / ".cursor" / "mcp.json",
            # VS Code (Claude Dev / Cline extension)
            Path.home() / ".vscode" / "mcp.json",
            Path.home() / "Library" / "Application Support" / "Code" / "User" / "globalStorage" / "saoudrizwan.claude-dev" / "settings" / "cline_mcp_settings.json",
            # Windsurf
            Path.home() / ".codeium" / "windsurf" / "mcp_config.json",
            Path.home() / ".windsurf" / "mcp.json",
            # Claude Desktop
            Path.home() / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json",
            Path.home() / ".config" / "claude" / "claude_desktop_config.json",  # Linux
            Path.home() / "AppData" / "Roaming" / "Claude" / "claude_desktop_config.json",  # Windows
            # Zed
            Path.home() / ".config" / "zed" / "mcp.json",
            Path.home() / "Library" / "Application Support" / "Zed" / "mcp.json",
            # Generic/workspace-level configs
            self.workspace_root / "mcp.json",
            self.workspace_root / ".mcp" / "config.json",
            self.workspace_root / ".cursor" / "mcp.json",
            self.workspace_root / ".vscode" / "mcp.json",
        ]
        
        for mcp_json_path in mcp_config_paths:
            if mcp_json_path.exists():
                try:
                    with open(mcp_json_path, 'r') as f:
                        config = json.load(f)
                        # Handle different config formats
                        mcp_servers = config.get("mcpServers", {}) or config.get("mcp_servers", {})
                        for name, server_config in mcp_servers.items():
                            if name not in discovered:
                                discovered[name] = {
                                    "name": name,
                                    "config": server_config,
                                    "source": str(mcp_json_path),
                                    "type": self._get_source_type(mcp_json_path)
                                }
                except Exception:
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
        self.debug_mode: bool = False

    def print(self, *args, **kwargs):
        if self.console: self.console.print(*args, **kwargs)
        else: print(*args)

    def show_banner(self):
        banner_lines = [
            "███╗   ███╗ █████╗ ███████╗████████╗███████╗██████╗ ",
            "████╗ ████║██╔══██╗██╔════╝╚══██╔══╝██╔════╝██╔══██╗",
            "██╔████╔██║███████║███████╗   ██║   █████╗  ██████╔╝",
            "██║╚██╔╝██║██╔══██║╚════██║   ██║   ██╔══╝  ██╔══██╗",
            "██║ ╚═╝ ██║██║  ██║███████║   ██║   ███████╗██║  ██║",
            "╚═╝     ╚═╝╚═╝  ╚═╝╚══════╝   ╚═╝   ╚══════╝╚═╝  ╚═╝",
            "",
            "███╗   ███╗ ██████╗██████╗ ",
            "████╗ ████║██╔════╝██╔══██╗",
            "██╔████╔██║██║     ██████╔╝",
            "██║╚██╔╝██║██║     ██╔═══╝ ",
            "██║ ╚═╝ ██║╚██████╗██║     ",
            "╚═╝     ╚═╝ ╚═════╝╚═╝     ",
        ]
        subtitle = "Master MCP - Unified Control Terminal"
        version = "v1.0.0 - Orchestrating your MCP Ecosystem"
        
        if not self.console:
            for line in banner_lines:
                print(line)
            print(subtitle)
            print(version)
            return
        
        self.print()
        
        # Animate banner with line-by-line reveal
        with Live(console=self.console, refresh_per_second=30, transient=False) as live:
            displayed = []
            for line in banner_lines:
                displayed.append(line)
                frame = Text()
                for l in displayed:
                    frame.append(l + "\n", style="bold cyan")
                live.update(frame)
                time.sleep(0.05)
        
        # Animate subtitle with typewriter effect
        with Live(console=self.console, refresh_per_second=60, transient=True) as live:
            current = ""
            for char in subtitle:
                current += char
                live.update(Text(current + "█", style="bold white"))
                time.sleep(0.025)
        self.print(f"[bold white]{subtitle}[/bold white]")
        
        # Animate version line
        with Live(console=self.console, refresh_per_second=60, transient=True) as live:
            current = ""
            for char in version:
                current += char
                live.update(Text(current + "█", style="dim"))
                time.sleep(0.015)
        self.print(f"[dim]{version}[/dim]")
        self.print()

    def collect_api_keys(self):
        self.print("\n[bold yellow]🔑 API Key Configuration[/bold yellow]")
        if "OPENAI_API_KEY" not in os.environ:
            self.print("  OpenAI API Key not found in environment")
            try:
                key = Prompt.ask("  Enter OpenAI API Key (or press Enter to skip)")
                if key and key.strip():
                    os.environ["OPENAI_API_KEY"] = key.strip()
                    self.api_keys["openai"] = key.strip()
                    self.print("  [green]✓ OpenAI API Key set[/green]")
                else:
                    self.print("  [dim]Skipped OpenAI API Key[/dim]")
            except Exception as e:
                self.print(f"  [yellow]Could not read input: {e}[/yellow]")
        else:
            self.print("  [green]✓ OpenAI API Key found in environment[/green]")

        if "ANTHROPIC_API_KEY" not in os.environ:
            try:
                if Confirm.ask("  Add an Anthropic API Key?", default=False):
                    key = Prompt.ask("  Enter Anthropic API Key")
                    if key and key.strip():
                        os.environ["ANTHROPIC_API_KEY"] = key.strip()
                        self.api_keys["anthropic"] = key.strip()
                        self.print("  [green]✓ Anthropic API Key set[/green]")
            except Exception:
                pass
        else:
            self.print("  [green]✓ Anthropic API Key found in environment[/green]")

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
        # Normalize configs to ensure they have required fields
        normalized_servers = {}
        for name in selected:
            server_config = mcps[name]["config"]
            if isinstance(server_config, dict):
                normalized = {
                    "command": server_config.get("command", ""),
                    "args": server_config.get("args", []),
                    "env": server_config.get("env", {})
                }
                if normalized["command"]:
                    normalized_servers[name] = normalized
        
        config = {"mcp_servers": normalized_servers}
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

                # Show batch processing info if enabled
                if hasattr(self.server, 'batch_processor') and self.server.batch_processor:
                    self.print(f"[bold cyan]🚀 Batch Processing Mode Enabled[/bold cyan] (Optimized for {len(self.server.clients)} MCPs)")

                return True
            except Exception as e:
                self.print(f"[bold red]❌ Failed to initialize: {e}[/bold red]")
                return False

    def show_status(self):
        if not self.server: return
        connected = len(self.server.clients)
        mcp_names = ", ".join(self.server.clients.keys())

        # Check if batch processing is enabled
        processing_mode = "Standard"
        if hasattr(self.server, 'batch_processor') and self.server.batch_processor:
            processing_mode = "Batch Processing (Optimized)"
        elif hasattr(self.server, 'simple_mcp_handler') and self.server.simple_mcp_handler:
            processing_mode = "Simple Multi-MCP"

        # Check learning status
        learning_status = "Disabled"
        if (hasattr(self.server, 'enable_learning') and self.server.enable_learning and 
            hasattr(self.server.analyzer, 'learning_enabled') and self.server.analyzer.learning_enabled):
            learning_status = "Enabled"

        self.print(f"\n[bold green]✅ Connected to {connected} MCP(s):[/bold green] {mcp_names}")
        self.print(f"[dim]Processing Mode: {processing_mode}[/dim]")
        self.print(f"[dim]Learning Router: {learning_status}[/dim]")
        
        # Show learning metrics if available
        if learning_status == "Enabled":
            try:
                metrics = self.server.analyzer.get_learning_metrics()
                if metrics.total_queries > 0:
                    self.print(f"[dim]Learning Stats: {metrics.total_queries} queries, {metrics.success_rate:.1%} success rate[/dim]")
            except:
                pass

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
                if query.strip().lower() == "debug": self.toggle_debug(); continue
                if query.strip().lower() == "learning": await self.show_learning_metrics(); continue
                if query.strip().lower().startswith("feedback"): await self.record_feedback(query); continue
                await self.process_query(query)
            except KeyboardInterrupt:
                self.print("\n[dim]Interrupted. Type 'exit' to quit.[/dim]")
            except EOFError: break

    def toggle_debug(self):
        """Toggle debug mode on/off."""
        self.debug_mode = not self.debug_mode
        status = "enabled" if self.debug_mode else "disabled"
        icon = "🐛" if self.debug_mode else "✨"
        self.print(f"\n{icon} [bold]Debug mode {status}[/bold]")
        if self.debug_mode:
            self.print("[dim]Raw tool outputs will be shown before summaries[/dim]\n")
        else:
            self.print("[dim]Only summaries will be shown[/dim]\n")

    def print_help(self):
        help_text = """
[bold cyan]Commands:[/bold cyan]
  [green]help[/green]      - Show this help
  [green]status[/green]    - Show connection status
  [green]list[/green]      - List connected MCPs and tools
  [green]debug[/green]     - Toggle debug mode (show raw tool outputs)
  [green]learning[/green]  - Show learning router metrics and patterns
  [green]feedback[/green]  - Record feedback on last response (feedback good/bad/excellent)
  [green]clear[/green]     - Clear screen
  [green]exit[/green]      - Exit

[bold cyan]Usage:[/bold cyan]
  Just type your question naturally!

  Examples:
    "What model should I use for debugging?"
    "Search my memory for previous conversations"
    "Recommend a model for code analysis"

[bold cyan]Learning Features:[/bold cyan]
  The system learns from your usage patterns and feedback to improve routing decisions.
  Use 'feedback good' or 'feedback bad' after queries to help it learn.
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

                    # Show which tools were called for transparency
                    if result_dict.get("results"):
                        tools_called = []
                        for r in result_dict["results"]:
                            status = "✓" if r.get("success") else "✗"
                            tools_called.append(f"{status} {r['mcp']}.{r['tool']}")
                        if tools_called:
                            self.print(f"\n[dim]Tools called: {', '.join(tools_called)}[/dim]")

                        # Debug mode: Show raw tool outputs
                        if self.debug_mode:
                            self.print("\n[bold yellow]🐛 RAW TOOL OUTPUTS (Debug Mode)[/bold yellow]")
                            for r in result_dict["results"]:
                                status_icon = "✅" if r.get("success") else "❌"
                                self.print(f"\n[bold cyan]{status_icon} {r['mcp']}.{r['tool']}[/bold cyan]")

                                if r.get("success"):
                                    content = r.get("content", "")
                                    if content:
                                        # Show raw content in a panel
                                        preview = content[:1500] if len(content) > 1500 else content
                                        if len(content) > 1500:
                                            preview += f"\n\n[dim]... ({len(content) - 1500} more characters)[/dim]"
                                        self.print(Panel(preview, border_style="yellow", padding=(1, 2)))
                                    else:
                                        self.print("[dim]  (empty response)[/dim]")
                                else:
                                    error = r.get("error", "Unknown error")
                                    self.print(f"  [red]Error: {error}[/red]")

                            self.print("\n[bold yellow]📝 LLM SUMMARY:[/bold yellow]")
                else:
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

    async def show_learning_metrics(self):
        """Show learning router metrics and patterns."""
        if not self.server:
            self.print("[red]No server connection[/red]")
            return
        
        # Check if learning is enabled
        if not (hasattr(self.server, 'enable_learning') and self.server.enable_learning and 
                hasattr(self.server.analyzer, 'learning_enabled') and self.server.analyzer.learning_enabled):
            self.print("[yellow]Learning router is not enabled[/yellow]")
            return
        
        try:
            metrics = self.server.analyzer.get_learning_metrics()
            
            # Create metrics table
            table = Table(title="🧠 Learning Router Metrics", box=box.ROUNDED)
            table.add_column("Metric", style="cyan")
            table.add_column("Value", style="green")
            
            table.add_row("Total Queries", str(metrics.total_queries))
            table.add_row("Feedback Count", str(metrics.feedback_count))
            table.add_row("Average Satisfaction", f"{metrics.average_satisfaction:.2f}")
            table.add_row("Success Rate", f"{metrics.success_rate:.1%}")
            table.add_row("Improvement Rate", f"{metrics.improvement_rate:+.1%}")
            
            self.print(table)
            
            # Show top patterns
            if metrics.top_patterns:
                self.print("\n[bold cyan]🎯 Top Learned Patterns:[/bold cyan]")
                for i, pattern in enumerate(metrics.top_patterns[:3], 1):
                    keywords = ", ".join(pattern.query_keywords[:3])
                    mcps = ", ".join(pattern.preferred_mcps)
                    self.print(f"  {i}. [dim]{pattern.intent}[/dim] | Keywords: {keywords} | MCPs: {mcps} | Success: {pattern.success_rate:.1%}")
            else:
                self.print("\n[dim]No learned patterns yet. Keep using the system to build patterns![/dim]")
                
        except Exception as e:
            self.print(f"[red]Error getting learning metrics: {e}[/red]")

    async def record_feedback(self, feedback_command: str):
        """Record user feedback on the last response."""
        if not self.server:
            self.print("[red]No server connection[/red]")
            return
        
        # Check if learning is enabled
        if not (hasattr(self.server, 'enable_learning') and self.server.enable_learning and 
                hasattr(self.server.analyzer, 'learning_enabled') and self.server.analyzer.learning_enabled):
            self.print("[yellow]Learning router is not enabled[/yellow]")
            return
        
        # Parse feedback command
        parts = feedback_command.lower().split()
        if len(parts) < 2:
            self.print("[yellow]Usage: feedback [good/bad/excellent/poor][/yellow]")
            return
        
        feedback_type = parts[1]
        
        # Map feedback to satisfaction scores
        feedback_mapping = {
            "excellent": (True, 1.0, 0.9),
            "good": (True, 0.8, 0.7),
            "okay": (True, 0.6, 0.5),
            "bad": (False, 0.3, 0.2),
            "poor": (False, 0.1, 0.1),
            "terrible": (False, 0.0, 0.0)
        }
        
        if feedback_type not in feedback_mapping:
            self.print(f"[yellow]Unknown feedback type: {feedback_type}. Use: {', '.join(feedback_mapping.keys())}[/yellow]")
            return
        
        success, satisfaction, quality = feedback_mapping[feedback_type]
        
        # For now, we'll use a placeholder query since we don't track the last query
        # In a real implementation, you'd store the last query and routing decisions
        placeholder_query = "user feedback on recent query"
        
        try:
            # Record the feedback
            result = await self.server._handle_record_feedback({
                "query": placeholder_query,
                "success": success,
                "user_satisfaction": satisfaction,
                "response_quality": quality,
                "suggested_mcps": [],  # Would need to track from last query
                "actual_mcps_used": [],  # Would need to track from last query
                "comments": f"User feedback: {feedback_type}"
            })
            
            feedback_icon = "👍" if success else "👎"
            self.print(f"\n{feedback_icon} [green]Feedback recorded: {feedback_type}[/green] (satisfaction: {satisfaction:.1f})")
            self.print("[dim]Thank you! This helps improve future routing decisions.[/dim]\n")
            
        except Exception as e:
            self.print(f"[red]Error recording feedback: {e}[/red]")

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
