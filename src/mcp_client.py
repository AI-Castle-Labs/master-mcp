#!/usr/bin/env python3
"""
MCP Client - Connects to and communicates with MCP servers.
Supports both subprocess-based and HTTP/SSE-based MCP servers.
"""

import asyncio
import json
import os
import subprocess
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
import logging

# Optional HTTP dependencies
try:
    import aiohttp

    HAS_AIOHTTP = True
except ImportError:
    HAS_AIOHTTP = False

logger = logging.getLogger(__name__)


@dataclass
class MCPTool:
    """Represents a tool from an MCP server."""

    name: str
    description: str
    input_schema: Dict[str, Any]
    mcp_name: str  # Which MCP server this tool belongs to


@dataclass
class MCPResponse:
    """Response from an MCP server."""

    mcp_name: str
    tool_name: str
    success: bool
    content: str
    error: Optional[str] = None


class MCPClient:
    """Client for connecting to and communicating with MCP servers."""

    def __init__(
        self, name: str, command: str, args: List[str], env: Dict[str, str] = None
    ):
        """
        Initialize MCP client.

        Args:
            name: Name of the MCP server
            command: Command to run (e.g., "python3")
            args: Arguments for the command
            env: Environment variables
        """
        self.name = name
        self.command = command
        self.args = args
        self.env = env or {}
        self.process: Optional[subprocess.Popen] = None
        self.tools: List[MCPTool] = []
        self._initialized = False

    async def connect(self):
        """Connect to the MCP server."""
        try:
            # Start the MCP server process
            env = {**os.environ, **self.env}
            self.process = await asyncio.create_subprocess_exec(
                self.command,
                *self.args,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )

            # Initialize MCP protocol
            await self._initialize()
            await self._discover_tools()

            logger.info(f"Connected to MCP server: {self.name}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to {self.name}: {e}")
            return False

    async def _initialize(self):
        """Initialize MCP protocol handshake."""
        init_request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "master-mcp", "version": "0.1.0"},
            },
        }

        await self._send_request(init_request)
        self._initialized = True

    async def _discover_tools(self):
        """Discover available tools from the MCP server."""
        tools_request = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {},
        }

        response = await self._send_request(tools_request)

        if response and "result" in response:
            tools = response["result"].get("tools", [])
            for tool in tools:
                self.tools.append(
                    MCPTool(
                        name=tool["name"],
                        description=tool.get("description", ""),
                        input_schema=tool.get("inputSchema", {}),
                        mcp_name=self.name,
                    )
                )

    async def _send_request(self, request: Dict) -> Optional[Dict]:
        """Send a JSON-RPC request to the MCP server."""
        if not self.process or not self.process.stdin:
            return None

        request_json = json.dumps(request) + "\n"
        self.process.stdin.write(request_json.encode())
        await self.process.stdin.drain()

        # Read response
        if self.process.stdout:
            line = await self.process.stdout.readline()
            if line:
                return json.loads(line.decode())
        return None

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> MCPResponse:
        """
        Call a tool on the MCP server.

        Args:
            tool_name: Name of the tool to call
            arguments: Arguments for the tool

        Returns:
            MCPResponse with the result
        """
        request = {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        }

        try:
            response = await self._send_request(request)

            if response and "result" in response:
                result = response["result"]
                content = result.get("content", [])

                # Extract text content
                text_content = ""
                for item in content:
                    if item.get("type") == "text":
                        text_content += item.get("text", "")

                return MCPResponse(
                    mcp_name=self.name,
                    tool_name=tool_name,
                    success=True,
                    content=text_content,
                )
            else:
                error = (
                    response.get("error", {}).get("message", "Unknown error")
                    if response
                    else "No response"
                )
                return MCPResponse(
                    mcp_name=self.name,
                    tool_name=tool_name,
                    success=False,
                    content="",
                    error=error,
                )
        except Exception as e:
            return MCPResponse(
                mcp_name=self.name,
                tool_name=tool_name,
                success=False,
                content="",
                error=str(e),
            )

    async def disconnect(self):
        """Disconnect from the MCP server."""
        if self.process:
            self.process.terminate()
            await self.process.wait()
            self.process = None
        logger.info(f"Disconnected from MCP server: {self.name}")


class HTTPMCPClient:
    """Client for HTTP/SSE-based MCP servers (like context7)."""

    def __init__(self, name: str, url: str, headers: Dict[str, str] = None):
        self.name = name
        self.url = url.rstrip("/")
        self.headers = headers or {}
        self.tools: List[MCPTool] = []
        self._initialized = False
        self._session: Optional[Any] = None
        self._request_id = 0

    def _next_id(self) -> int:
        self._request_id += 1
        return self._request_id

    async def connect(self) -> bool:
        if not HAS_AIOHTTP:
            logger.error(
                f"Cannot connect to HTTP MCP {self.name}: aiohttp not installed. Run: pip install aiohttp"
            )
            return False

        try:
            self._session = aiohttp.ClientSession(headers=self.headers)
            await self._initialize()
            await self._discover_tools()
            logger.info(
                f"Connected to HTTP MCP server: {self.name} ({len(self.tools)} tools)"
            )
            return True
        except Exception as e:
            logger.error(f"Failed to connect to HTTP MCP {self.name}: {e}")
            if self._session:
                await self._session.close()
                self._session = None
            return False

    async def _initialize(self):
        init_request = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "master-mcp", "version": "0.1.0"},
            },
        }
        await self._send_request(init_request)
        self._initialized = True

    async def _discover_tools(self):
        tools_request = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": "tools/list",
            "params": {},
        }

        response = await self._send_request(tools_request)

        if response and "result" in response:
            tools = response["result"].get("tools", [])
            for tool in tools:
                self.tools.append(
                    MCPTool(
                        name=tool["name"],
                        description=tool.get("description", ""),
                        input_schema=tool.get("inputSchema", {}),
                        mcp_name=self.name,
                    )
                )

    async def _send_request(self, request: Dict) -> Optional[Dict]:
        if not self._session:
            return None

        try:
            async with self._session.post(
                self.url, json=request, headers={"Content-Type": "application/json"}
            ) as resp:
                if resp.status == 200:
                    return await resp.json()
                else:
                    error_text = await resp.text()
                    logger.error(
                        f"HTTP MCP {self.name} returned {resp.status}: {error_text}"
                    )
                    return None
        except Exception as e:
            logger.error(f"HTTP MCP {self.name} request failed: {e}")
            return None

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> MCPResponse:
        request = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        }

        try:
            response = await self._send_request(request)

            if response and "result" in response:
                result = response["result"]
                content = result.get("content", [])

                text_content = ""
                for item in content:
                    if item.get("type") == "text":
                        text_content += item.get("text", "")

                return MCPResponse(
                    mcp_name=self.name,
                    tool_name=tool_name,
                    success=True,
                    content=text_content,
                )
            else:
                error = (
                    response.get("error", {}).get("message", "Unknown error")
                    if response
                    else "No response"
                )
                return MCPResponse(
                    mcp_name=self.name,
                    tool_name=tool_name,
                    success=False,
                    content="",
                    error=error,
                )
        except Exception as e:
            return MCPResponse(
                mcp_name=self.name,
                tool_name=tool_name,
                success=False,
                content="",
                error=str(e),
            )

    async def disconnect(self):
        if self._session:
            await self._session.close()
            self._session = None
        logger.info(f"Disconnected from HTTP MCP server: {self.name}")


def create_mcp_client(
    name: str, config: Dict[str, Any]
) -> Optional[Union[MCPClient, HTTPMCPClient]]:
    """Factory function to create appropriate MCP client based on config."""
    if "url" in config:
        return HTTPMCPClient(
            name=name, url=config["url"], headers=config.get("headers", {})
        )
    elif "command" in config:
        return MCPClient(
            name=name,
            command=config["command"],
            args=config.get("args", []),
            env=config.get("env", {}),
        )
    else:
        logger.error(f"Invalid MCP config for {name}: must have 'url' or 'command'")
        return None
