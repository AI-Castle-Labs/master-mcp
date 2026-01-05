#!/usr/bin/env python3
"""
Master MCP Server - Orchestrates multiple MCP servers and routes queries intelligently.
"""

import asyncio
import json
import time


# Debug log helper
def _debug_log_server(
    hypothesis_id: str, location: str, message: str, data: dict = None
):
    import time

    log_entry = {
        "hypothesisId": hypothesis_id,
        "location": location,
        "message": message,
        "data": data or {},
        "timestamp": int(time.time() * 1000),
        "sessionId": "debug-session",
        "runId": "run1",
    }
    try:
        with open(
            "/Users/ash/Desktop/RAGUIUC/internal-dev-tasks/.cursor/debug.log", "a"
        ) as f:
            f.write(json.dumps(log_entry) + "\n")
    except:
        pass


import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
import logging

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import Tool, TextContent

    HAS_MCP = True
except ImportError:
    HAS_MCP = False
    print("Warning: MCP SDK not installed. Install with: pip install mcp")

from src.mcp_client import MCPClient, MCPResponse, HTTPMCPClient, create_mcp_client
from src.query_analyzer import QueryAnalyzer, QueryIntent, QueryAnalysis
from src.ai_router import AIRouter
from src.learning_router import LearningRouter
from src.memory_logger import MemoryLogger
from src.usage_tracker import UsageTracker
from src.tool_registry import get_registry, ToolRegistry

# Try CrewAI orchestrator (primary implementation)
try:
    from src.agent_orchestrator_crewai import CrewAIOrchestrator

    # Import the actual HAS_CREWAI value from the module to check if CrewAI is really available
    import src.agent_orchestrator_crewai as crewai_module

    HAS_CREWAI = getattr(crewai_module, "HAS_CREWAI", False)
except (ImportError, AttributeError):
    HAS_CREWAI = False
    CrewAIOrchestrator = None

# Try simple multi-MCP handler (fallback/alternative)
try:
    from src.simple_multi_mcp import SimpleMultiMCPHandler

    HAS_SIMPLE_MULTI_MCP = True
except ImportError:
    HAS_SIMPLE_MULTI_MCP = False
    SimpleMultiMCPHandler = None

# Try batch MCP processor (for >5 MCPs)
try:
    from src.batch_mcp_sandbox.batch_mcp_processor import BatchMCPProcessor
    from src.batch_mcp_sandbox.batch_models import MCPCapabilities, ToolInfo

    HAS_BATCH_MCP = True
except ImportError:
    HAS_BATCH_MCP = False
    BatchMCPProcessor = None

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MasterMCPServer:
    """Master MCP server that orchestrates multiple MCP servers."""

    def __init__(
        self,
        config_path: Optional[str] = None,
        use_ai: bool = True,
        ai_model: str = "gpt-4o-mini",
        ai_provider: str = "openai",
        enable_memory_logging: bool = True,
        enable_learning: bool = True,
    ):
        """
        Initialize the master MCP server.

        Args:
            config_path: Path to MCP server configuration JSON
            use_ai: Use AI-powered routing instead of rule-based (default: True)
            ai_model: Model to use for AI routing (default: "gpt-4o-mini")
            ai_provider: Provider for AI routing ("openai" or "anthropic")
            enable_memory_logging: Enable automatic logging of MCP calls to supermemory (default: True)
            enable_learning: Enable learning router that adapts from feedback (default: True)
        """
        if not HAS_MCP:
            raise ImportError("MCP SDK required. Install with: pip install mcp")

        self.clients: Dict[str, Union[MCPClient, HTTPMCPClient]] = {}
        self.memory_logger: Optional[MemoryLogger] = None
        self.enable_memory_logging = enable_memory_logging
        self.enable_learning = enable_learning
        self.agent_orchestrator: Optional[Any] = None
        self.simple_mcp_handler: Optional[Any] = (
            None  # Simple multi-MCP handler (no sandbox)
        )
        self.batch_processor: Optional[Any] = None  # Batch MCP processor (for >5 MCPs)
        self.ai_model = ai_model
        self.ai_provider = ai_provider
        self.usage_tracker = UsageTracker()
        self.batch_mode_threshold = 5  # Use batch processing when >5 MCPs

        # Initialize analyzer with learning capabilities
        if use_ai:
            if enable_learning:
                self.analyzer = LearningRouter(
                    model=ai_model, provider=ai_provider, learning_enabled=True
                )
                self.use_ai = self.analyzer.is_available
                if self.use_ai:
                    logger.info(
                        f"✅ Learning-enabled AI routing with {ai_provider}/{ai_model}"
                    )
                else:
                    logger.info(
                        "ℹ️  Learning router not available (no API key). Using rule-based fallback."
                    )
            else:
                self.analyzer = AIRouter(model=ai_model, provider=ai_provider)
                self.use_ai = self.analyzer.is_available
                if self.use_ai:
                    logger.info(
                        f"✅ AI-powered routing enabled with {ai_provider}/{ai_model}"
                    )
                else:
                    logger.info(
                        "ℹ️  AI routing not available (no API key). Using rule-based fallback."
                    )
        else:
            self.analyzer = QueryAnalyzer()
            self.use_ai = False
            logger.info("Using rule-based routing (AI disabled by config)")

        # Load MCP server configurations
        # Always auto-detect first, then merge config if provided
        self._auto_detect_mcps()

        # Load additional MCPs from config (can override auto-detected ones)
        if config_path:
            self._load_config(config_path)

        # Initialize MCP server
        try:
            self.server = Server("master-mcp")
        except:
            self.server = Server()

        self._register_handlers()

    def _load_config(self, config_path: str):
        """
        Load MCP server configurations from JSON file.
        Can override auto-detected MCPs or add new ones.
        """
        try:
            with open(config_path, "r") as f:
                config = json.load(f)
        except Exception as e:
            logger.error(f"Failed to load config file {config_path}: {e}")
            return

        mcp_servers = config.get("mcp_servers", {}) or config.get("mcpServers", {})
        logger.info(
            f"Loading config from {config_path} with {len(mcp_servers)} MCP server(s)"
        )

        for name, server_config in mcp_servers.items():
            if name in self.clients:
                logger.info(f"Config overriding auto-detected MCP: {name}")
            else:
                logger.info(f"Config adding new MCP: {name}")

            # Validate required fields
            if "command" not in server_config:
                logger.error(
                    f"❌ Skipping MCP '{name}': missing required 'command' field. "
                    f"Config file: {config_path}. "
                    f"Available keys: {list(server_config.keys())}"
                )
                continue

            # Log the problematic MCP for debugging
            if not isinstance(server_config, dict):
                logger.error(
                    f"❌ Skipping MCP '{name}': invalid config type {type(server_config)}. "
                    f"Expected dict, got {type(server_config)}. Config file: {config_path}"
                )
                continue

            try:
                client = MCPClient(
                    name=name,
                    command=server_config["command"],
                    args=server_config.get("args", []),
                    env=server_config.get("env", {}),
                )
                self.clients[name] = client
                logger.info(f"✅ Successfully loaded MCP: {name}")
            except Exception as e:
                logger.error(
                    f"❌ Failed to create MCP client for '{name}': {e}. "
                    f"Config file: {config_path}. "
                    f"Config: {json.dumps(server_config, indent=2)}"
                )

    def _auto_detect_mcps(self):
        """
        Auto-detect MCP servers from:
        1. Cursor's mcp.json configuration
        2. Common workspace locations
        """
        workspace_root = Path(os.environ.get("CURSOR_WORKSPACE", os.getcwd()))
        parent_dir = (
            workspace_root.parent
            if workspace_root.name != "internal-dev-tasks"
            else workspace_root
        )

        # Try to read MCP configs from Cursor and Windsurf
        mcp_config_paths = [
            # Cursor paths
            Path.home() / ".cursor" / "mcp.json",
            Path.home()
            / "Library"
            / "Application Support"
            / "Cursor"
            / "User"
            / "globalStorage"
            / "mcp.json",
            workspace_root / ".cursor" / "mcp.json",
            # Windsurf paths
            Path.home() / ".codeium" / "windsurf" / "mcp_config.json",
            Path.home() / ".windsurf" / "mcp.json",
            workspace_root / ".windsurf" / "mcp.json",
        ]

        for cursor_config_path in mcp_config_paths:
            if cursor_config_path.exists():
                try:
                    with open(cursor_config_path, "r") as f:
                        cursor_config = json.load(f)

                    mcp_servers = cursor_config.get("mcpServers", {})
                    for name, server_config in mcp_servers.items():
                        # Skip if it's the master-mcp itself to avoid recursion
                        if name == "master-mcp":
                            continue

                        # Use factory to create appropriate client (HTTP or subprocess)
                        client = create_mcp_client(name, server_config)
                        if client:
                            self.clients[name] = client
                            client_type = (
                                "HTTP"
                                if isinstance(client, HTTPMCPClient)
                                else "subprocess"
                            )
                            logger.info(f"Auto-detected {client_type} MCP: {name}")
                        else:
                            logger.warning(f"Skipping MCP {name}: invalid config")

                    if mcp_servers:
                        detected_count = len(
                            [n for n in mcp_servers.keys() if n in self.clients]
                        )
                        logger.info(
                            f"Loaded {detected_count}/{len(mcp_servers)} MCPs from {cursor_config_path}"
                        )

                except Exception as e:
                    logger.warning(
                        f"Could not read config at {cursor_config_path}: {e}"
                    )

        # Then, check common workspace locations (can override Cursor config if paths are more specific)
        # Auto-detect mcp-router
        router_path = parent_dir / "mcp-router" / "src" / "mcp_server.py"
        if router_path.exists():
            if "mcp-router" not in self.clients:
                self.clients["mcp-router"] = MCPClient(
                    name="mcp-router",
                    command="python3",
                    args=[str(router_path)],
                    env={},
                )
                logger.info(f"Auto-detected mcp-router at {router_path}")
            else:
                logger.debug(f"mcp-router already loaded from Cursor config")

        # Auto-detect mcp-coding-agent
        coding_agent_path = parent_dir / "mcp-coding-agent" / "src" / "main.py"
        if coding_agent_path.exists():
            if "mcp-coding-agent" not in self.clients:
                self.clients["mcp-coding-agent"] = MCPClient(
                    name="mcp-coding-agent",
                    command="python3",
                    args=[str(coding_agent_path)],
                    env={},
                )
                logger.info(f"Auto-detected mcp-coding-agent at {coding_agent_path}")
            else:
                logger.debug(f"mcp-coding-agent already loaded from Cursor config")

    def _populate_tool_registry(self):
        """
        Populate the global tool registry with all discovered tools.

        This enables script-first tool matching in AIRouter:
        - Full tool schemas (name, description, input_schema)
        - Required/optional arguments
        - Enum constraints
        """
        registry = get_registry()
        tool_count = 0

        for mcp_name, client in self.clients.items():
            # Get MCP description from capabilities if available
            mcp_desc = ""
            if (
                hasattr(self.analyzer, "mcp_capabilities")
                and mcp_name in self.analyzer.mcp_capabilities
            ):
                mcp_desc = self.analyzer.mcp_capabilities[mcp_name].get(
                    "description", ""
                )

            # Register MCP
            registry.register_mcp(mcp_name, description=mcp_desc)

            # Register all tools with full schemas
            for tool in client.tools:
                registry.register_tool(
                    mcp_name=mcp_name,
                    tool_name=tool.name,
                    description=tool.description or "",
                    input_schema=tool.input_schema,
                )
                tool_count += 1

        stats = registry.get_stats()
        logger.info(
            f"✅ Tool registry populated: {stats['mcp_count']} MCPs, {stats['tool_count']} tools"
        )

    async def _connect_all_mcps(self):
        """Connect to all registered MCP servers."""
        tasks = [client.connect() for client in self.clients.values()]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        connected = []
        for client, result in zip(self.clients.values(), results):
            if result is True:
                connected.append(client.name)
            else:
                logger.warning(f"Failed to connect to {client.name}: {result}")

        logger.info(f"Connected to {len(connected)} MCP servers: {connected}")

        # Populate tool registry with all discovered tools
        self._populate_tool_registry()

        # Initialize memory logger after connecting to MCPs
        # Use api-supermemory-ai client if available
        supermemory_client = self.clients.get("api-supermemory-ai")
        if self.enable_memory_logging:
            self.memory_logger = MemoryLogger(
                supermemory_mcp_client=supermemory_client, enabled=True
            )
            if supermemory_client:
                logger.info("✅ Memory logging enabled (using api-supermemory-ai)")
            else:
                logger.info(
                    "ℹ️  Memory logging enabled but api-supermemory-ai not connected"
                )

        # Initialize agent orchestrator after MCPs are connected
        # Only need 1 MCP minimum now (specialists are selected dynamically based on query)
        if len(self.clients) >= 1:
            try:
                # Check if CrewAI is available before attempting to instantiate
                if HAS_CREWAI and CrewAIOrchestrator is not None:
                    self.agent_orchestrator = CrewAIOrchestrator(
                        mcp_clients=self.clients,
                        model=self.ai_model,
                        provider=self.ai_provider,
                        query_analyzer=self.analyzer,  # Pass the query analyzer for dynamic specialist selection
                    )
                    logger.info(
                        "✅ CrewAI multi-agent orchestrator initialized (dynamic specialist selection enabled)"
                    )
                else:
                    # CrewAI not available - this is OK, basic routing still works
                    logger.debug(
                        "ℹ️  CrewAI not available. Multi-agent features disabled. Basic routing still works."
                    )
                    self.agent_orchestrator = None
            except ImportError as e:
                # CrewAI import failed - this is expected if not installed
                logger.debug(
                    f"ℹ️  CrewAI not installed: {e}. Multi-agent features disabled. Basic routing still works."
                )
                self.agent_orchestrator = None
            except Exception as e:
                # Other errors during initialization
                logger.warning(
                    f"⚠️  Failed to initialize agent orchestrator: {e}. Multi-agent features disabled."
                )
                self.agent_orchestrator = None
        else:
            logger.info(
                f"ℹ️  Agent orchestrator requires at least 1 MCP. Current: {len(self.clients)}"
            )

        # Always initialize simple multi-MCP handler as fallback or alternative
        if HAS_SIMPLE_MULTI_MCP and SimpleMultiMCPHandler is not None:
            try:
                self.simple_mcp_handler = SimpleMultiMCPHandler(
                    mcp_clients=self.clients,
                    model=self.ai_model if self.ai_model else "gpt-4o",
                )
                logger.info("✅ Simple multi-MCP handler initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize simple MCP handler: {e}")
                self.simple_mcp_handler = None

        # Initialize batch MCP processor when >5 MCPs are connected
        if len(self.clients) > self.batch_mode_threshold:
            if HAS_BATCH_MCP and BatchMCPProcessor is not None:
                try:
                    self.batch_processor = BatchMCPProcessor()

                    # Register all MCP capabilities with batch processor
                    for mcp_name, client in self.clients.items():
                        # Convert MCPClient tools to MCPCapabilities format
                        tool_info_list = []
                        for tool in client.tools:
                            tool_info_list.append(
                                {
                                    "name": tool.name,
                                    "description": tool.description,
                                    "inputSchema": tool.input_schema,
                                }
                            )

                        mcp_capability = MCPCapabilities(
                            name=mcp_name,
                            tools=tool_info_list,
                            description=f"MCP server: {mcp_name}",
                        )
                        self.batch_processor.register_mcp(mcp_capability)

                    logger.info(
                        f"✅ Batch MCP processor initialized (>5 MCPs detected: {len(self.clients)})"
                    )
                except Exception as e:
                    logger.warning(f"Failed to initialize batch MCP processor: {e}")
                    self.batch_processor = None
            else:
                logger.debug(
                    f"ℹ️  Batch MCP processor not available ({len(self.clients)} MCPs connected, threshold: {self.batch_mode_threshold})"
                )
        else:
            logger.debug(
                f"ℹ️  Using standard processing ({len(self.clients)} MCPs ≤ threshold: {self.batch_mode_threshold})"
            )

        return connected

    def _register_handlers(self):
        """Register MCP server handlers."""

        @self.server.list_tools()
        async def list_tools() -> List[Tool]:
            """List all available tools from all connected MCPs."""
            tools = []

            # Add master orchestrator tools
            tools.extend(
                [
                    Tool(
                        name="query_mcp",
                        description=(
                            "Intelligent query router for MCP servers. Handles ANY general question or request - "
                            "automatically analyzes the query, determines user intent, selects the best MCP server(s) "
                            "and tool(s), executes them, and returns comprehensive results. Use this for general questions, "
                            "code analysis, model recommendations, memory operations, GitHub actions, or any other task. "
                            "The system intelligently routes to appropriate MCPs without needing to know which MCP to use. "
                            "Examples: 'What model should I use for debugging?', 'Analyze my codebase', 'Search my memory', "
                            "'List commits in my repo', 'What tools are in nia?'. Just ask naturally and the system routes intelligently."
                        ),
                        inputSchema={
                            "type": "object",
                            "properties": {
                                "query": {
                                    "type": "string",
                                    "description": "Your question or request. Can be any general query - the system will intelligently route it to the appropriate MCP(s). Examples: 'What is the best model for debugging?', 'What tools are available in nia?', 'Search my memory for X', 'Analyze my codebase dependencies'",
                                },
                                "mcp_name": {
                                    "type": "string",
                                    "description": "Optional: If you know which MCP to use, specify it here. Otherwise leave empty for intelligent routing.",
                                },
                                "tool_name": {
                                    "type": "string",
                                    "description": "Optional: If you know which specific tool to call, specify it here. Otherwise the system will select the best tool automatically.",
                                },
                            },
                            "required": ["query"],
                        },
                    ),
                    Tool(
                        name="list_mcps",
                        description="List all connected MCP servers and their available tools",
                        inputSchema={"type": "object", "properties": {}},
                    ),
                    Tool(
                        name="call_mcp_tool",
                        description="Directly call a specific tool on a specific MCP server",
                        inputSchema={
                            "type": "object",
                            "properties": {
                                "mcp_name": {
                                    "type": "string",
                                    "description": "Name of the MCP server",
                                },
                                "tool_name": {
                                    "type": "string",
                                    "description": "Name of the tool to call",
                                },
                                "arguments": {
                                    "type": "object",
                                    "description": "Arguments for the tool",
                                },
                            },
                            "required": ["mcp_name", "tool_name", "arguments"],
                        },
                    ),
                    Tool(
                        name="multi_agent_query",
                        description="Use multi-agent system: 1 generalist coordinates N specialists (dynamically selected based on query), each calls an MCP, analyzes results, generalist synthesizes final answer",
                        inputSchema={
                            "type": "object",
                            "properties": {
                                "query": {
                                    "type": "string",
                                    "description": "The user query to process with multi-agent system",
                                },
                                "force_mcps": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                    "description": 'Optional: Force specific MCPs to use (overrides query analysis). e.g., ["mcp-router", "api-supermemory-ai"]',
                                },
                                "mcp_assignments": {
                                    "type": "object",
                                    "description": "Optional: Map MCP names to tool configs (for future use)",
                                },
                            },
                            "required": ["query"],
                        },
                    ),
                ]
            )

            # Add learning-specific tools if learning is enabled
            if (
                self.enable_learning
                and hasattr(self.analyzer, "learning_enabled")
                and self.analyzer.learning_enabled
            ):
                tools.extend(
                    [
                        Tool(
                            name="record_feedback",
                            description="Record feedback on routing decisions to improve future routing. Use this when a routing decision was good or bad.",
                            inputSchema={
                                "type": "object",
                                "properties": {
                                    "query": {
                                        "type": "string",
                                        "description": "The original query that was routed",
                                    },
                                    "success": {
                                        "type": "boolean",
                                        "description": "Whether the routing was successful",
                                    },
                                    "user_satisfaction": {
                                        "type": "number",
                                        "minimum": 0.0,
                                        "maximum": 1.0,
                                        "description": "User satisfaction score (0.0 = very unsatisfied, 1.0 = very satisfied)",
                                    },
                                    "response_quality": {
                                        "type": "number",
                                        "minimum": 0.0,
                                        "maximum": 1.0,
                                        "description": "Quality of the response (0.0 = poor, 1.0 = excellent)",
                                    },
                                    "suggested_mcps": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                        "description": "MCPs that were suggested by the router",
                                    },
                                    "actual_mcps_used": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                        "description": "MCPs that were actually used",
                                    },
                                    "comments": {
                                        "type": "string",
                                        "description": "Optional comments about the routing decision",
                                    },
                                },
                                "required": ["query", "success"],
                            },
                        ),
                        Tool(
                            name="get_learning_metrics",
                            description="Get metrics about the learning router's performance and learned patterns",
                            inputSchema={"type": "object", "properties": {}},
                        ),
                        Tool(
                            name="export_learning_data",
                            description="Export learning data for analysis or backup",
                            inputSchema={
                                "type": "object",
                                "properties": {
                                    "filepath": {
                                        "type": "string",
                                        "description": "Path where to export the learning data (JSON format)",
                                    }
                                },
                                "required": ["filepath"],
                            },
                        ),
                    ]
                )

            return tools

        @self.server.call_tool()
        async def call_tool(name: str, arguments: Dict) -> List[TextContent]:
            """Handle tool calls."""
            try:
                if name == "query_mcp":
                    return await self._handle_query_mcp(arguments)
                elif name == "list_mcps":
                    return await self._handle_list_mcps()
                elif name == "call_mcp_tool":
                    return await self._handle_call_mcp_tool(arguments)
                elif name == "multi_agent_query":
                    return await self._handle_multi_agent_query(arguments)
                elif name == "record_feedback":
                    return await self._handle_record_feedback(arguments)
                elif name == "get_learning_metrics":
                    return await self._handle_get_learning_metrics()
                elif name == "export_learning_data":
                    return await self._handle_export_learning_data(arguments)
                else:
                    return [
                        TextContent(
                            type="text",
                            text=json.dumps({"error": f"Unknown tool: {name}"}),
                        )
                    ]
            except Exception as e:
                logger.error(f"Error handling tool {name}: {e}", exc_info=True)
                return [TextContent(type="text", text=json.dumps({"error": str(e)}))]

    async def _handle_query_mcp(self, arguments: Dict) -> List[TextContent]:
        """Handle intelligent query routing."""
        query = arguments.get("query", "")
        specified_mcp = arguments.get("mcp_name")
        specified_tool = arguments.get("tool_name")

        # Get available MCPs and tools
        available_mcps = list(self.clients.keys())
        available_tools = {}
        for mcp_name, client in self.clients.items():
            available_tools[mcp_name] = [tool.name for tool in client.tools]

        # Analyze query
        analysis = self.analyzer.analyze(query, available_mcps, available_tools)

        # If specific MCP/tool specified, use that
        if specified_mcp:
            target_mcps = [specified_mcp] if specified_mcp in available_mcps else []
        else:
            target_mcps = analysis.suggested_mcps

        if not target_mcps:
            return [
                TextContent(
                    type="text",
                    text=json.dumps(
                        {
                            "error": "No suitable MCP servers found",
                            "analysis": {
                                "intent": analysis.intent.value,
                                "confidence": analysis.confidence,
                            },
                        },
                        indent=2,
                    ),
                )
            ]

        # Call tools on selected MCPs
        results = []
        for mcp_name in target_mcps:
            if mcp_name not in self.clients:
                continue

            client = self.clients[mcp_name]

            # Determine which tool to call
            if specified_tool:
                tool_name = specified_tool
            else:
                # Find best matching tool
                tool_name = self._find_best_tool(query, client.tools)

            if not tool_name:
                # If no specific tool found, try to list tools or provide info
                # This helps with general queries like "what is in nia?"
                if (
                    "list" in query.lower()
                    or "what" in query.lower()
                    or "show" in query.lower()
                    or "tools" in query.lower()
                ):
                    # Try to find a list/list_tools tool
                    list_tool = next(
                        (t for t in client.tools if "list" in t.name.lower()), None
                    )
                    if list_tool:
                        tool_name = list_tool.name
                    else:
                        # Return available tools info instead
                        results.append(
                            {
                                "mcp": mcp_name,
                                "tool": None,
                                "success": True,
                                "content": f"Available tools on {mcp_name}: {', '.join([t.name for t in client.tools[:20]])}"
                                + (
                                    f" (and {len(client.tools) - 20} more)"
                                    if len(client.tools) > 20
                                    else ""
                                ),
                                "error": None,
                            }
                        )
                        continue
                else:
                    # For other queries, skip this MCP if no tool found
                    continue

            # Extract arguments from query if needed (using registry for schema-aware extraction)
            tool_args = self._extract_tool_arguments(
                query, tool_name, client.tools, mcp_name=mcp_name
            )

            # Call the tool
            response = await client.call_tool(tool_name, tool_args)

            # If tool call failed, use reflection to find a better tool
            if not response.success and response.error and self.use_ai:
                logger.info(
                    f"🔄 Tool {tool_name} failed, reflecting on error to find better tool..."
                )

                # Get tool descriptions for reflection
                available_tools_info = [
                    {"name": tool.name, "description": tool.description}
                    for tool in client.tools
                ]

                # Get MCP description if available
                mcp_description = None
                if (
                    hasattr(self.analyzer, "mcp_capabilities")
                    and mcp_name in self.analyzer.mcp_capabilities
                ):
                    mcp_description = self.analyzer.mcp_capabilities[mcp_name].get(
                        "description"
                    )

                # Reflect on the failure
                reflection_analysis = self.analyzer.reflect_on_failure(
                    query=query,
                    attempted_mcp=mcp_name,
                    attempted_tool=tool_name,
                    error_message=response.error,
                    available_tools=available_tools_info,
                    mcp_description=mcp_description,
                )

                # Try the suggested tools from reflection
                if reflection_analysis.suggested_tools:
                    logger.info(
                        f"💡 Reflection suggests: {reflection_analysis.suggested_tools}"
                    )

                    for suggested_tool_full in reflection_analysis.suggested_tools:
                        # Parse "mcp:tool" format
                        if ":" in suggested_tool_full:
                            suggested_tool = suggested_tool_full.split(":", 1)[1]
                        else:
                            suggested_tool = suggested_tool_full

                        # Skip if it's the same tool we already tried
                        if suggested_tool == tool_name:
                            continue

                        # Try the suggested tool
                        logger.info(
                            f"🔄 Retrying with suggested tool: {suggested_tool}"
                        )
                        tool_args_retry = self._extract_tool_arguments(
                            query, suggested_tool, client.tools, mcp_name=mcp_name
                        )
                        response_retry = await client.call_tool(
                            suggested_tool, tool_args_retry
                        )

                        if response_retry.success:
                            logger.info(
                                f"✅ Reflection successful! {suggested_tool} worked."
                            )
                            results.append(
                                {
                                    "mcp": mcp_name,
                                    "tool": suggested_tool,
                                    "success": response_retry.success,
                                    "content": response_retry.content,
                                    "error": response_retry.error,
                                    "reflection": {
                                        "original_tool": tool_name,
                                        "original_error": response.error,
                                        "reflection_reasoning": reflection_analysis.reasoning,
                                    },
                                }
                            )

                            # Track usage
                            if self.usage_tracker:
                                self.usage_tracker.track_call(mcp_name, suggested_tool)

                            # Log to memory
                            if self.memory_logger:
                                asyncio.create_task(
                                    self.memory_logger.log_mcp_call(
                                        mcp_name=mcp_name,
                                        tool_name=suggested_tool,
                                        tool_arguments=tool_args_retry,
                                        success=response_retry.success,
                                        response_content=response_retry.content,
                                        query=query,
                                        error=response_retry.error,
                                        routing_method="ai-powered-with-reflection",
                                        intent=analysis.intent.value
                                        if hasattr(analysis, "intent")
                                        else None,
                                    )
                                )

                            # Success, break out of retry loop
                            break
                        else:
                            logger.debug(
                                f"⚠️  Suggested tool {suggested_tool} also failed: {response_retry.error}"
                            )
                    else:
                        # All suggested tools failed, add original failure
                        results.append(
                            {
                                "mcp": mcp_name,
                                "tool": tool_name,
                                "success": response.success,
                                "content": response.content,
                                "error": response.error,
                                "reflection": {
                                    "attempted": True,
                                    "suggested_tools": reflection_analysis.suggested_tools,
                                    "reasoning": reflection_analysis.reasoning,
                                    "all_suggestions_failed": True,
                                },
                            }
                        )
                else:
                    # No suggestions from reflection, add original failure
                    results.append(
                        {
                            "mcp": mcp_name,
                            "tool": tool_name,
                            "success": response.success,
                            "content": response.content,
                            "error": response.error,
                            "reflection": {
                                "attempted": True,
                                "reasoning": reflection_analysis.reasoning,
                                "no_suggestions": True,
                            },
                        }
                    )
            else:
                # Tool succeeded or reflection not available, add result normally
                results.append(
                    {
                        "mcp": mcp_name,
                        "tool": tool_name,
                        "success": response.success,
                        "content": response.content,
                        "error": response.error,
                    }
                )

            # Track usage (non-blocking)
            if self.usage_tracker:
                self.usage_tracker.track_call(mcp_name, tool_name)

            # Track context efficiency for direct mode (baseline comparison)
            # This represents what would happen without master-mcp
            if (
                hasattr(self, "agent_orchestrator")
                and self.agent_orchestrator
                and hasattr(self.agent_orchestrator, "context_tracker")
                and self.agent_orchestrator.context_tracker
            ):
                import time

                start_time = time.time()
                response_length = len(response.content or "")
                execution_time = time.time() - start_time

                self.agent_orchestrator.context_tracker.track_execution(
                    mode="direct",
                    query=query,
                    mcp_count=1,  # One MCP per direct call
                    tools_called=1,  # One tool per call
                    response_length=response_length,
                    success=response.success,
                    execution_time=execution_time,
                )

            # Log to memory (non-blocking, fire and forget)
            if self.memory_logger:
                asyncio.create_task(
                    self.memory_logger.log_mcp_call(
                        mcp_name=mcp_name,
                        tool_name=tool_name,
                        tool_arguments=tool_args,
                        success=response.success,
                        response_content=response.content,
                        query=query,
                        error=response.error,
                        routing_method="ai-powered" if self.use_ai else "rule-based",
                        intent=analysis.intent.value
                        if hasattr(analysis, "intent")
                        else None,
                    )
                )

            # Auto-record feedback for learning (if enabled)
            if (
                self.enable_learning
                and hasattr(self.analyzer, "learning_enabled")
                and self.analyzer.learning_enabled
                and hasattr(self.analyzer, "record_feedback")
            ):
                # Determine success based on response
                auto_success = response.success and bool(
                    response.content and len(response.content.strip()) > 10
                )

                # Auto-record with conservative satisfaction scores
                auto_satisfaction = 0.8 if auto_success else 0.3
                auto_quality = 0.7 if auto_success else 0.2

                try:
                    self.analyzer.record_feedback(
                        query=query,
                        suggested_mcps=analysis.suggested_mcps,
                        suggested_tools=analysis.suggested_tools,
                        actual_mcps_used=[mcp_name],
                        actual_tools_used=[f"{mcp_name}:{tool_name}"],
                        success=auto_success,
                        user_satisfaction=auto_satisfaction,
                        response_quality=auto_quality,
                        intent=analysis.intent.value
                        if hasattr(analysis, "intent")
                        else "general",
                    )
                except Exception as e:
                    logger.debug(f"Failed to auto-record feedback: {e}")

        # Format response
        response_data = {
            "query": query,
            "analysis": {
                "intent": analysis.intent.value,
                "confidence": analysis.confidence,
                "suggested_mcps": analysis.suggested_mcps,
                "suggested_tools": analysis.suggested_tools,
                "reasoning": getattr(
                    analysis, "reasoning", None
                ),  # AI reasoning if available
                "routing_method": "ai-powered" if self.use_ai else "rule-based",
            },
            "results": results,
        }

        return [TextContent(type="text", text=json.dumps(response_data, indent=2))]

    async def _handle_list_mcps(self) -> List[TextContent]:
        """List all connected MCPs and their tools."""
        mcp_info = {}

        for mcp_name, client in self.clients.items():
            mcp_info[mcp_name] = {
                "connected": len(client.tools) > 0,
                "tools": [
                    {"name": tool.name, "description": tool.description}
                    for tool in client.tools
                ],
            }

        return [TextContent(type="text", text=json.dumps({"mcps": mcp_info}, indent=2))]

    async def _handle_call_mcp_tool(self, arguments: Dict) -> List[TextContent]:
        """Directly call a specific MCP tool."""
        mcp_name = arguments.get("mcp_name")
        tool_name = arguments.get("tool_name")
        tool_args = arguments.get("arguments", {})

        if mcp_name not in self.clients:
            return [
                TextContent(
                    type="text",
                    text=json.dumps({"error": f"MCP server '{mcp_name}' not found"}),
                )
            ]

        client = self.clients[mcp_name]
        response = await client.call_tool(tool_name, tool_args)

        result = {
            "mcp": mcp_name,
            "tool": tool_name,
            "success": response.success,
            "content": response.content,
        }

        if response.error:
            result["error"] = response.error

        # Track usage (non-blocking)
        if self.usage_tracker:
            self.usage_tracker.track_call(mcp_name, tool_name)

        # Log to memory (non-blocking, fire and forget)
        if self.memory_logger:
            asyncio.create_task(
                self.memory_logger.log_mcp_call(
                    mcp_name=mcp_name,
                    tool_name=tool_name,
                    tool_arguments=tool_args,
                    success=response.success,
                    response_content=response.content,
                    query=None,  # No query context for direct tool calls
                    error=response.error,
                    routing_method="direct",
                    intent=None,
                )
            )

        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    async def _handle_multi_agent_query(self, arguments: Dict) -> List[TextContent]:
        """Handle multi-agent query using generalist and specialist agents."""
        query = arguments.get("query", "")
        # #region agent log - multi_agent entry
        _debug_log_server(
            "C",
            "master_mcp_server.py:_handle_multi_agent_query",
            "Entry",
            {
                "has_orchestrator": bool(self.agent_orchestrator),
                "has_simple_handler": bool(self.simple_mcp_handler),
                "has_batch_processor": bool(self.batch_processor),
                "query": query[:50],
            },
        )
        # #endregion
        mcp_assignments = arguments.get("mcp_assignments", {})
        force_mcps = arguments.get("force_mcps", [])

        # Use batch processor if available (for >5 MCPs)
        if self.batch_processor:
            logger.info(
                f"🚀 Using batch MCP processor for query (optimized for {len(self.clients)} MCPs)"
            )
            try:
                # Enable batch mode
                self.batch_processor.enable_batch_mode()

                # Analyze query and collect required calls
                analysis_result = await self.batch_processor.analyze_query(
                    user_query=query,
                    context={"agent_type": "general", "force_mcps": force_mcps},
                )

                logger.info(f"Query analysis complete: {analysis_result}")

                # Execute batch and get aggregated results
                agent_context = await self.batch_processor.execute_and_aggregate(
                    agent_type="general"
                )

                # Disable batch mode
                self.batch_processor.disable_batch_mode()

                # Format response
                result = {
                    "success": True,
                    "mode": "batch_processing",
                    "mcps_used": len(self.clients),
                    "query": query,
                    "summary": agent_context.summary
                    if hasattr(agent_context, "summary")
                    else str(agent_context),
                    "analysis": analysis_result,
                    "context": agent_context.__dict__
                    if hasattr(agent_context, "__dict__")
                    else {},
                }

                return [TextContent(type="text", text=json.dumps(result, indent=2))]

            except Exception as e:
                logger.error(f"Batch processor failed: {e}", exc_info=True)
                # Fall through to other handlers
                logger.info("Falling back to standard multi-agent processing")

        if not self.agent_orchestrator:
            # Try simple multi-MCP handler as fallback
            if self.simple_mcp_handler:
                logger.info("Using simple multi-MCP handler (CrewAI not available)")
                try:
                    result = await self.simple_mcp_handler.process_query(
                        query=query, target_mcps=force_mcps if force_mcps else None
                    )
                    return [TextContent(type="text", text=json.dumps(result, indent=2))]
                except Exception as e:
                    logger.error(f"Simple handler failed: {e}")
                    return [
                        TextContent(
                            type="text",
                            text=json.dumps(
                                {
                                    "error": f"Simple handler failed: {e}",
                                    "query": query,
                                },
                                indent=2,
                            ),
                        )
                    ]
            else:
                return [
                    TextContent(
                        type="text",
                        text=json.dumps(
                            {
                                "error": "No multi-MCP handler available.",
                                "connected_mcps": len(self.clients),
                                "suggestion": "Install crewai or ensure simple_multi_mcp is available",
                            },
                            indent=2,
                        ),
                    )
                ]

        try:
            logger.info(f"🤖 Multi-agent system processing query: {query[:100]}...")

            # Process query through multi-agent system
            result = await self.agent_orchestrator.process_query(
                query=query,
                mcp_assignments=mcp_assignments if mcp_assignments else None,
                force_mcps=force_mcps if force_mcps else None,
            )

            # Log each specialist's MCP call to memory
            if self.memory_logger and result.get("success"):
                for agent_result in result.get("results", []):
                    if agent_result.get("success"):
                        asyncio.create_task(
                            self.memory_logger.log_mcp_call(
                                mcp_name=agent_result.get("mcp", ""),
                                tool_name=agent_result.get("tool", ""),
                                tool_arguments={},
                                success=True,
                                response_content=agent_result.get("analysis", ""),
                                query=query,
                                error=None,
                                routing_method="multi-agent",
                                intent="multi_agent_analysis",
                            )
                        )

            return [TextContent(type="text", text=json.dumps(result, indent=2))]

        except Exception as e:
            logger.error(f"Error in multi-agent query: {e}", exc_info=True)
            return [
                TextContent(
                    type="text",
                    text=json.dumps(
                        {"success": False, "error": str(e), "query": query}, indent=2
                    ),
                )
            ]

    def _find_best_tool(self, query: str, tools: List) -> Optional[str]:
        """Find the best matching tool for a query."""
        query_lower = query.lower()

        # Score tools based on name and description match
        scores = {}
        for tool in tools:
            score = 0
            tool_name_lower = tool.name.lower()
            desc_lower = tool.description.lower()

            # Check if query keywords match tool name
            for word in query_lower.split():
                if word in tool_name_lower:
                    score += 2
                if word in desc_lower:
                    score += 1

            scores[tool.name] = score

        if scores:
            return max(scores.items(), key=lambda x: x[1])[0]
        return None

    def _extract_tool_arguments(
        self, query: str, tool_name: str, tools: List, mcp_name: str = None
    ) -> Dict[str, Any]:
        """
        Extract tool arguments from query using ToolRegistry's schema-aware generation.

        NEW: Uses ToolRegistry for comprehensive argument extraction:
        - Required vs optional arguments
        - Enum constraints
        - Type-aware defaults
        """
        # Try registry-based extraction first (if mcp_name is known)
        if mcp_name:
            registry = get_registry()
            tool_schema = registry.get_tool(mcp_name, tool_name)
            if tool_schema:
                args = registry.generate_arguments(tool_schema, query)
                logger.debug(
                    f"Registry generated args for {mcp_name}:{tool_name}: {args}"
                )
                return args

        # Fallback: Find the tool schema from the list
        tool_input_schema = None
        for tool in tools:
            if tool.name == tool_name:
                tool_input_schema = tool.input_schema
                break

        if not tool_input_schema:
            return {}

        # Fallback extraction logic
        args = {}
        properties = tool_input_schema.get("properties", {})
        required = set(tool_input_schema.get("required", []))

        for arg_name, arg_info in properties.items():
            arg_type = arg_info.get("type", "string")
            enum_vals = arg_info.get("enum", [])
            default = arg_info.get("default")

            # Handle common argument patterns
            if arg_name in ["query", "informationToGet", "text", "input", "message"]:
                args[arg_name] = query
            elif arg_name == "strategy":
                query_lower = query.lower()
                if "cost" in query_lower and (not enum_vals or "cost" in enum_vals):
                    args[arg_name] = "cost"
                elif ("speed" in query_lower or "fast" in query_lower) and (
                    not enum_vals or "speed" in enum_vals
                ):
                    args[arg_name] = "speed"
                elif ("quality" in query_lower or "best" in query_lower) and (
                    not enum_vals or "quality" in enum_vals
                ):
                    args[arg_name] = "quality"
                else:
                    args[arg_name] = (
                        "balanced"
                        if (not enum_vals or "balanced" in enum_vals)
                        else (enum_vals[0] if enum_vals else "balanced")
                    )
            elif arg_name == "action":
                query_lower = query.lower()
                if "list" in query_lower and (not enum_vals or "list" in enum_vals):
                    args[arg_name] = "list"
                elif ("add" in query_lower or "create" in query_lower) and (
                    not enum_vals or "add" in enum_vals
                ):
                    args[arg_name] = "add"
                else:
                    args[arg_name] = enum_vals[0] if enum_vals else "list"
            elif default is not None:
                args[arg_name] = default
            elif enum_vals and arg_name in required:
                args[arg_name] = enum_vals[0]  # Use first enum value for required args

        return args

    async def _handle_record_feedback(self, arguments: Dict) -> List[TextContent]:
        """Handle feedback recording for learning."""
        if not (
            self.enable_learning
            and hasattr(self.analyzer, "learning_enabled")
            and self.analyzer.learning_enabled
        ):
            return [
                TextContent(
                    type="text",
                    text=json.dumps(
                        {
                            "error": "Learning is not enabled",
                            "suggestion": "Enable learning when initializing MasterMCPServer",
                        }
                    ),
                )
            ]

        try:
            query = arguments.get("query", "")
            success = arguments.get("success", False)
            user_satisfaction = arguments.get("user_satisfaction")
            response_quality = arguments.get("response_quality")
            suggested_mcps = arguments.get("suggested_mcps", [])
            actual_mcps_used = arguments.get("actual_mcps_used", [])
            comments = arguments.get("comments", "")

            # Record feedback
            self.analyzer.record_feedback(
                query=query,
                suggested_mcps=suggested_mcps,
                suggested_tools=[],  # Could be enhanced to track tools
                actual_mcps_used=actual_mcps_used,
                actual_tools_used=[],  # Could be enhanced to track tools
                success=success,
                user_satisfaction=user_satisfaction,
                response_quality=response_quality,
                intent="general",  # Could be enhanced to detect intent
            )

            result = {
                "success": True,
                "message": "Feedback recorded successfully",
                "query": query,
                "feedback": {
                    "success": success,
                    "user_satisfaction": user_satisfaction,
                    "response_quality": response_quality,
                    "comments": comments,
                },
            }

            return [TextContent(type="text", text=json.dumps(result, indent=2))]

        except Exception as e:
            logger.error(f"Error recording feedback: {e}")
            return [
                TextContent(
                    type="text",
                    text=json.dumps({"error": f"Failed to record feedback: {str(e)}"}),
                )
            ]

    async def _handle_get_learning_metrics(self) -> List[TextContent]:
        """Handle learning metrics request."""
        if not (
            self.enable_learning
            and hasattr(self.analyzer, "learning_enabled")
            and self.analyzer.learning_enabled
        ):
            return [
                TextContent(
                    type="text",
                    text=json.dumps(
                        {
                            "error": "Learning is not enabled",
                            "suggestion": "Enable learning when initializing MasterMCPServer",
                        }
                    ),
                )
            ]

        try:
            metrics = self.analyzer.get_learning_metrics()

            # Convert to serializable format
            result = {
                "learning_metrics": {
                    "total_queries": metrics.total_queries,
                    "feedback_count": metrics.feedback_count,
                    "average_satisfaction": round(metrics.average_satisfaction, 3),
                    "success_rate": round(metrics.success_rate, 3),
                    "improvement_rate": round(metrics.improvement_rate, 3),
                    "top_patterns": [
                        {
                            "intent": pattern.intent,
                            "keywords": pattern.query_keywords[
                                :5
                            ],  # Limit for readability
                            "preferred_mcps": pattern.preferred_mcps,
                            "success_rate": round(pattern.success_rate, 3),
                            "usage_count": pattern.usage_count,
                            "confidence": round(pattern.confidence, 3),
                        }
                        for pattern in metrics.top_patterns
                    ],
                },
                "learning_status": {
                    "enabled": True,
                    "database_path": self.analyzer.db.db_path
                    if hasattr(self.analyzer, "db")
                    else None,
                    "cache_size": len(self.analyzer._pattern_cache)
                    if hasattr(self.analyzer, "_pattern_cache")
                    else 0,
                },
            }

            return [TextContent(type="text", text=json.dumps(result, indent=2))]

        except Exception as e:
            logger.error(f"Error getting learning metrics: {e}")
            return [
                TextContent(
                    type="text",
                    text=json.dumps(
                        {"error": f"Failed to get learning metrics: {str(e)}"}
                    ),
                )
            ]

    async def _handle_export_learning_data(self, arguments: Dict) -> List[TextContent]:
        """Handle learning data export."""
        if not (
            self.enable_learning
            and hasattr(self.analyzer, "learning_enabled")
            and self.analyzer.learning_enabled
        ):
            return [
                TextContent(
                    type="text",
                    text=json.dumps(
                        {
                            "error": "Learning is not enabled",
                            "suggestion": "Enable learning when initializing MasterMCPServer",
                        }
                    ),
                )
            ]

        try:
            filepath = arguments.get("filepath")
            if not filepath:
                return [
                    TextContent(
                        type="text", text=json.dumps({"error": "filepath is required"})
                    )
                ]

            # Export learning data
            self.analyzer.export_learning_data(filepath)

            result = {
                "success": True,
                "message": f"Learning data exported successfully to {filepath}",
                "filepath": filepath,
                "export_timestamp": time.time(),
            }

            return [TextContent(type="text", text=json.dumps(result, indent=2))]

        except Exception as e:
            logger.error(f"Error exporting learning data: {e}")
            return [
                TextContent(
                    type="text",
                    text=json.dumps(
                        {"error": f"Failed to export learning data: {str(e)}"}
                    ),
                )
            ]

    async def run(self):
        """Run the master MCP server."""
        # Connect to all MCPs
        await self._connect_all_mcps()

        # Run the server
        async with stdio_server() as (read_stream, write_stream):
            init_options = self.server.create_initialization_options()
            await self.server.run(
                read_stream, write_stream, init_options, raise_exceptions=False
            )


async def main():
    """Main entry point."""
    if not HAS_MCP:
        print("Error: MCP SDK not installed.", file=sys.stderr)
        print("Install with: pip install mcp", file=sys.stderr)
        sys.exit(1)

    # Configuration from environment
    config_path = os.environ.get("MASTER_MCP_CONFIG", None)
    use_ai = os.environ.get("MASTER_MCP_USE_AI", "true").lower() == "true"
    ai_model = os.environ.get("MASTER_MCP_AI_MODEL", "gpt-4o-mini")
    ai_provider = os.environ.get("MASTER_MCP_AI_PROVIDER", "openai")
    enable_memory_logging = (
        os.environ.get("MASTER_MCP_ENABLE_MEMORY_LOGGING", "true").lower() == "true"
    )
    enable_learning = (
        os.environ.get("MASTER_MCP_ENABLE_LEARNING", "true").lower() == "true"
    )

    # Try to load config, otherwise auto-detect
    if config_path and Path(config_path).exists():
        server = MasterMCPServer(
            config_path=config_path,
            use_ai=use_ai,
            ai_model=ai_model,
            ai_provider=ai_provider,
            enable_memory_logging=enable_memory_logging,
            enable_learning=enable_learning,
        )
    else:
        server = MasterMCPServer(
            use_ai=use_ai,
            ai_model=ai_model,
            ai_provider=ai_provider,
            enable_memory_logging=enable_memory_logging,
            enable_learning=enable_learning,
        )

    try:
        await server.run()
    except KeyboardInterrupt:
        # Graceful shutdown
        for client in server.clients.values():
            await client.disconnect()
    except Exception as e:
        import traceback

        print(f"Error starting Master MCP server: {e}", file=sys.stderr)
        print(f"Traceback:\n{traceback.format_exc()}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
