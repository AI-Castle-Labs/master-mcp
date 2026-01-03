#!/usr/bin/env python3
"""
MCP Sandbox Tool - Represents an entire MCP server as a tool for agent execution.

When MCPs exceed 5, this system allows specialists to dynamically select and run MCPs
as tools in a sandboxed environment.
"""

import asyncio
import json
import os
import logging
from typing import Dict, List, Optional, Any, Tuple
import sys
from pathlib import Path
from pydantic import BaseModel, Field
import nest_asyncio

# Apply nest_asyncio to allow nested event loops
# This is needed because CrewAI runs in an async context, but our _run() method is sync
nest_asyncio.apply()

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.mcp_client import MCPClient, MCPResponse
from src.docker_sandbox import DockerSandboxManager

logger = logging.getLogger(__name__)

try:
    from crewai.tools import BaseTool
    HAS_CREWAI = True
except ImportError:
    HAS_CREWAI = False


class MCPSandboxTool(BaseTool):
    """
    Tool that represents an entire MCP server.
    
    Allows agents to:
    1. Select which MCP to use
    2. Choose which tool on that MCP to call
    3. Execute in Docker sandboxed environment (if available)
    4. Fallback to direct MCP calls if Docker unavailable
    5. Get results back
    """
    
    name: str = "mcp_sandbox"
    description: str = "Execute tools on an MCP server in a Docker sandboxed environment (with fallback to direct calls)"
    args_schema: Optional[type[BaseModel]] = None  # Will be set dynamically in __init__
    
    def __init__(self, mcp_client: MCPClient, docker_manager: Optional[DockerSandboxManager] = None):
        """
        Initialize MCP sandbox tool.
        
        Args:
            mcp_client: MCPClient instance for the MCP server
            docker_manager: Optional DockerSandboxManager for Docker execution
        """
        # Build name and description first
        tool_name = f"mcp_sandbox_{mcp_client.name}"
        tool_description = self._build_description_static(mcp_client, docker_manager)
        
        # Define flexible input schema that accepts both instruction string and explicit parameters
        # This allows agents to provide tool_name/arguments directly OR use instruction format
        class MCPSandboxToolSchema(BaseModel):
            """Schema for MCP Sandbox Tool - accepts flexible input formats."""
            instruction: Optional[str] = Field(
                default=None,
                description="Natural language instruction or 'tool_name: <name>, arguments: <json>' format"
            )
            tool_name: Optional[str] = Field(
                default=None,
                description="Explicit tool name to call (if provided, instruction is optional)"
            )
            arguments: Optional[Dict[str, Any]] = Field(
                default=None,
                description="Explicit tool arguments as dictionary (if provided, tool_name is required)"
            )

        # Initialize with args_schema passed as parameter
        # This ensures args_schema is set during Pydantic initialization
        super().__init__(args_schema=MCPSandboxToolSchema)

        # Store non-field attributes using object.__setattr__ to bypass Pydantic
        object.__setattr__(self, '_mcp_client', mcp_client)
        object.__setattr__(self, '_docker_manager', docker_manager)

        # Update name and description
        object.__setattr__(self, 'name', tool_name)
        object.__setattr__(self, 'description', tool_description)
    
    @property
    def mcp_client(self) -> MCPClient:
        """Get the MCP client."""
        return getattr(self, '_mcp_client', None)
    
    @property
    def docker_manager(self) -> Optional[DockerSandboxManager]:
        """Get the Docker manager."""
        return getattr(self, '_docker_manager', None)
    
    @staticmethod
    def _build_description_static(mcp_client: MCPClient, docker_manager: Optional[DockerSandboxManager]) -> str:
        """Build description statically (before object creation)."""
        tool_names = [tool.name for tool in mcp_client.tools[:10]]
        tool_list = ", ".join(tool_names)
        if len(mcp_client.tools) > 10:
            tool_list += f", ... ({len(mcp_client.tools)} total)"
        
        docker_status = "Docker sandbox available" if docker_manager and docker_manager.use_docker else "Direct execution (Docker not available)"
        
        return (
            f"MCP Server: {mcp_client.name}\n"
            f"Available tools: {tool_list}\n"
            f"Execution mode: {docker_status}\n"
            f"Use this tool to execute any tool on the {mcp_client.name} MCP server. "
            f"Format: 'tool_name: <tool_name>, arguments: <json_arguments>'. "
            f"If Docker execution fails, the system will automatically fallback to direct execution."
        )
    
    def _build_description(self) -> str:
        """Build description of available tools on this MCP."""
        return self._build_description_static(self.mcp_client, self.docker_manager)
    
    def _run(
        self,
        instruction: Optional[str] = None,
        tool_name: Optional[str] = None,
        arguments: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> str:
        """
        Execute a tool on the MCP server based on agent instruction.
        
        Accepts either:
        - instruction: free-form or "tool_name: <name>, arguments: <json>"
        - tool_name + arguments: explicit tool call (preferred)
        - Schema-based input: CrewAI may pass all fields as kwargs
        """
        # Handle schema-based input from CrewAI (all fields may be in kwargs)
        if not instruction and not tool_name:
            # Check if CrewAI passed schema fields directly
            if 'instruction' in kwargs:
                instruction = kwargs['instruction']
            if 'tool_name' in kwargs:
                tool_name = kwargs['tool_name']
            if 'arguments' in kwargs:
                arguments = kwargs['arguments']
        
        # If tool_name not provided, try to parse from instruction
        if not tool_name:
            tool_name, parsed_args = self._parse_instruction(instruction or "")
            if arguments is None:
                arguments = parsed_args
        # If still missing, error out
        if not tool_name:
            return (
                f"Error: No tool_name provided for {self.mcp_client.name}. "
                f"Available tools: {', '.join([t.name for t in self.mcp_client.tools[:5]])}"
            )
        
        # Default arguments to empty dict
        arguments = arguments or {}

        logger.debug(f"MCPSandboxTool._run() called: tool_name={tool_name}, mcp={self.mcp_client.name}")

        # Execute in sandbox (async call in sync context)
        # Use nest_asyncio to handle existing event loops properly
        try:
            # Try to use existing event loop (CrewAI may have one)
            try:
                loop = asyncio.get_event_loop()
                if loop.is_closed():
                    raise RuntimeError("Event loop is closed")
                should_close = False
                logger.debug("Using existing event loop")
            except RuntimeError:
                # No event loop exists or it's closed, create new one
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                should_close = True
                logger.debug("Created new event loop")

            try:
                # Try Docker sandbox first if available
                if self.docker_manager and self.docker_manager.use_docker:
                    try:
                        logger.debug(f"Attempting Docker sandbox execution for {tool_name}")
                        response = loop.run_until_complete(
                            self.docker_manager.execute_mcp_tool(
                                mcp_name=self.mcp_client.name,
                                tool_name=tool_name,
                                arguments=arguments
                            )
                        )

                        if response.success:
                            execution_mode = "Docker sandbox" if self.docker_manager.use_docker else "Direct"
                            logger.debug(f"Docker sandbox success for {tool_name}")
                            return f"[{execution_mode}] MCP: {self.mcp_client.name}\nTool: {tool_name}\nResult: {response.content}"
                        else:
                            # Docker failed, fallback already handled by manager
                            return f"Error calling {tool_name} on {self.mcp_client.name}: {response.error or 'Unknown error'}"
                    except Exception as e:
                        logger.warning(f"Docker sandbox error for {self.mcp_client.name}.{tool_name}: {e}. Using direct call.")
                        # Fallback to direct call
                        response = loop.run_until_complete(
                            self.mcp_client.call_tool(tool_name, arguments)
                        )
                else:
                    # Docker not available, use direct call
                    logger.debug(f"Using direct MCP call for {tool_name}")
                    response = loop.run_until_complete(
                        self.mcp_client.call_tool(tool_name, arguments)
                    )

                if response.success:
                    return f"[Direct] MCP: {self.mcp_client.name}\nTool: {tool_name}\nResult: {response.content}"
                else:
                    return f"Error calling {tool_name} on {self.mcp_client.name}: {response.error or 'Unknown error'}"
            finally:
                # Only close the loop if we created it
                if should_close:
                    loop.close()
                    logger.debug("Closed event loop")
        except RecursionError as e:
            error_msg = f"Error: Maximum recursion depth exceeded in tool {tool_name}. This may indicate an infinite retry loop."
            logger.error(error_msg)
            return error_msg
        except RuntimeError as e:
            if "different loop" in str(e) or "attached to" in str(e):
                error_msg = f"Error: Event loop conflict in tool {tool_name}: {str(e)}"
                logger.error(error_msg)
                return error_msg
            else:
                raise
        except Exception as e:
            error_msg = f"Error: Unexpected error in MCPSandboxTool for {tool_name}: {str(e)}"
            logger.error(error_msg)
            return error_msg
    
    def _parse_instruction(self, instruction: str) -> Tuple[Optional[str], Dict[str, Any]]:
        """
        Parse agent instruction to extract tool name and arguments.
        
        Supports multiple formats:
        1. "tool_name: search, arguments: {\"query\": \"test\"}"
        2. "call search tool with query test"
        3. "use search to find information about test"
        """
        instruction_lower = instruction.lower()
        
        # Format 1: Explicit format
        if "tool_name:" in instruction_lower:
            try:
                parts = instruction.split("tool_name:")[1].strip()
                if "arguments:" in parts:
                    tool_part, args_part = parts.split("arguments:", 1)
                    tool_name = tool_part.strip().rstrip(",")
                    args_str = args_part.strip()
                    try:
                        arguments = json.loads(args_str)
                    except:
                        arguments = self._extract_args_from_text(args_str)
                else:
                    tool_name = parts.strip()
                    arguments = {}
                return tool_name, arguments
            except Exception as e:
                logger.debug(f"Error parsing explicit format: {e}")
        
        # Format 2 & 3: Natural language - match tool names
        # Find best matching tool
        best_match = None
        best_score = 0
        
        for tool in self.mcp_client.tools:
            tool_name_lower = tool.name.lower()
            score = 0
            
            # Check if tool name appears in instruction
            if tool_name_lower in instruction_lower:
                score += 10
            
            # Check if tool description keywords match
            desc_lower = tool.description.lower()
            for word in instruction_lower.split():
                if word in desc_lower:
                    score += 1
            
            if score > best_score:
                best_score = score
                best_match = tool
        
        if best_match:
            # Extract arguments from instruction
            arguments = self._extract_args_from_text(instruction)
            return best_match.name, arguments
        
        return None, {}
    
    def _extract_args_from_text(self, text: str) -> Dict[str, Any]:
        """Extract tool arguments from natural language text."""
        args = {}
        text_lower = text.lower()
        
        # Common patterns
        if "query" in text_lower or "search" in text_lower:
            # Try to extract query value
            for keyword in ["query", "search", "find", "look for"]:
                if keyword in text_lower:
                    # Extract text after keyword
                    parts = text_lower.split(keyword, 1)
                    if len(parts) > 1:
                        query_text = parts[1].strip()
                        # Clean up common phrases
                        for phrase in ["is", "for", "about", "with", ":", "-"]:
                            query_text = query_text.replace(phrase, " ").strip()
                        if query_text:
                            args["query"] = query_text
                            break
        
        # Try to extract JSON if present
        if "{" in text and "}" in text:
            try:
                json_start = text.find("{")
                json_end = text.rfind("}") + 1
                json_str = text[json_start:json_end]
                json_args = json.loads(json_str)
                args.update(json_args)
            except:
                pass
        
        return args


class MCPSandboxExecutor:
    """
    Sandbox execution environment for MCP tools.
    
    Provides:
    - Docker-based sandbox execution (if available)
    - Fallback to direct MCP calls
    - Isolated execution context
    - Error handling
    - Result aggregation
    """
    
    def __init__(self, mcp_clients: Dict[str, MCPClient]):
        """
        Initialize sandbox executor.
        
        Args:
            mcp_clients: Dictionary of MCP name -> MCPClient
        """
        self.mcp_clients = mcp_clients
        self.execution_history: List[Dict[str, Any]] = []
        
        # Initialize Docker sandbox manager
        try:
            from src.docker_sandbox import DockerSandboxManager
            self.docker_manager = DockerSandboxManager(mcp_clients)
            if self.docker_manager.use_docker:
                logger.info("✅ Docker sandbox manager initialized")
            else:
                logger.info("ℹ️  Docker sandbox not available, will use direct MCP calls")
        except Exception as e:
            logger.warning(f"Could not initialize Docker sandbox manager: {e}. Using direct calls.")
            self.docker_manager = None
    
    def get_available_mcp_tools(self) -> List[MCPSandboxTool]:
        """Get all MCP sandbox tools."""
        tools = []
        for mcp_name, client in self.mcp_clients.items():
            # Skip MCP_DOCKER itself from tools
            if mcp_name == "MCP_DOCKER":
                continue
            tool = MCPSandboxTool(client, docker_manager=self.docker_manager)
            tools.append(tool)
        return tools
    
    async def execute_mcp_tool(
        self,
        mcp_name: str,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute a tool on an MCP in the sandbox.
        
        Args:
            mcp_name: Name of the MCP server
            tool_name: Name of the tool to call
            arguments: Tool arguments
        
        Returns:
            Execution result dictionary
        """
        if mcp_name not in self.mcp_clients:
            return {
                "success": False,
                "error": f"MCP '{mcp_name}' not found",
                "mcp": mcp_name,
                "tool": tool_name
            }
        
        client = self.mcp_clients[mcp_name]
        
        try:
            # Execute using Docker sandbox manager if available
            if self.docker_manager and self.docker_manager.use_docker:
                try:
                    response = await self.docker_manager.execute_mcp_tool(
                        mcp_name=mcp_name,
                        tool_name=tool_name,
                        arguments=arguments
                    )
                    execution_mode = "docker"
                except Exception as e:
                    logger.warning(f"Docker execution failed for {mcp_name}.{tool_name}: {e}. Using direct call.")
                    # Fallback to direct call
                    response = await client.call_tool(tool_name, arguments)
                    execution_mode = "direct_fallback"
            else:
                # Docker not available, use direct call
                response = await client.call_tool(tool_name, arguments)
                execution_mode = "direct"
            
            result = {
                "success": response.success,
                "mcp": mcp_name,
                "tool": tool_name,
                "arguments": arguments,
                "result": response.content if response.success else None,
                "error": response.error if not response.success else None,
                "execution_mode": execution_mode,
                "timestamp": asyncio.get_event_loop().time()
            }
            
            # Record in history
            self.execution_history.append(result)
            
            return result
            
        except Exception as e:
            result = {
                "success": False,
                "mcp": mcp_name,
                "tool": tool_name,
                "error": str(e),
                "execution_mode": "error",
                "timestamp": asyncio.get_event_loop().time()
            }
            self.execution_history.append(result)
            return result
    
    def get_execution_summary(self) -> str:
        """Get summary of all executions."""
        if not self.execution_history:
            return "No executions yet"
        
        successful = sum(1 for e in self.execution_history if e.get("success"))
        total = len(self.execution_history)
        
        summary = f"Executions: {successful}/{total} successful\n"
        summary += "Recent executions:\n"
        
        for exec_result in self.execution_history[-5:]:
            status = "✅" if exec_result.get("success") else "❌"
            summary += f"  {status} {exec_result.get('mcp')}.{exec_result.get('tool')}\n"
        
        return summary

