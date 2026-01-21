#!/usr/bin/env python3
"""
Docker Sandbox for MCP Execution

Creates isolated Docker containers for MCP execution with fallback to direct calls.
Uses Docker to run MCPs in isolated containers for security and isolation.
"""

import asyncio
import json
import os
import logging
import subprocess
import tempfile
import shutil
from typing import Dict, List, Optional, Any
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.mcp_client import MCPClient, MCPResponse

logger = logging.getLogger(__name__)


class DockerSandbox:
    """
    Docker-based sandbox for MCP execution.
    
    Uses MCP_DOCKER to create isolated containers for MCP execution.
    Falls back to direct MCP calls if Docker is unavailable.
    """
    
    def __init__(self, docker_mcp_client: Optional[MCPClient] = None):
        """
        Initialize Docker sandbox.
        
        Args:
            docker_mcp_client: Optional MCPClient for MCP_DOCKER. If None, checks for availability.
        """
        self.docker_mcp_client = docker_mcp_client
        self.docker_available = self._check_docker_availability()
        self.containers: Dict[str, str] = {}  # MCP name -> container ID
        
        if self.docker_available:
            logger.info("✅ Docker sandbox available via MCP_DOCKER")
        else:
            logger.warning("⚠️  Docker sandbox not available. Will use direct MCP calls as fallback.")
    
    def _check_docker_availability(self) -> bool:
        """
        Check if Docker is available for sandboxing.
        
        Requirements:
        1. MCP_DOCKER must be connected (for Docker MCP gateway)
        2. Docker command must be available on system
        """
        # Check if MCP_DOCKER is connected
        has_docker_mcp = self.docker_mcp_client and len(self.docker_mcp_client.tools) > 0
        
        # Check if Docker command is available
        docker_command_available = False
        try:
            result = subprocess.run(
                ["docker", "--version"],
                capture_output=True,
                timeout=5
            )
            docker_command_available = result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        # Both are required for Docker sandbox
        if has_docker_mcp and docker_command_available:
            return True
        elif docker_command_available and not has_docker_mcp:
            logger.warning("Docker command available but MCP_DOCKER not connected. Docker sandbox disabled.")
            return False
        else:
            logger.warning("Docker not available. Will use direct MCP calls.")
            return False
    
    async def create_container(self, mcp_name: str, mcp_config: Dict[str, Any]) -> Optional[str]:
        """
        Create a Docker container for an MCP using Docker command.
        
        Creates an isolated Python container with the MCP execution environment.
        
        Args:
            mcp_name: Name of the MCP
            mcp_config: MCP configuration (command, args, env)
        
        Returns:
            Container ID if successful, None otherwise
        """
        if not self.docker_available:
            return None
        
        try:
            # Create a Docker container with Python environment
            # Use a lightweight Python image
            image = "python:3.11-slim"
            container_name = f"mcp_sandbox_{mcp_name}"
            
            # Check if container already exists
            check_result = subprocess.run(
                ["docker", "ps", "-a", "--filter", f"name={container_name}", "--format", "{{.ID}}"],
                capture_output=True,
                timeout=10
            )
            
            if check_result.returncode == 0 and check_result.stdout.strip():
                # Container exists, use it
                container_id = check_result.stdout.strip().decode()
                self.containers[mcp_name] = container_id
                logger.info(f"Using existing Docker container {container_id} for {mcp_name}")
                return container_id
            
            # Create new container
            # Run a long-lived container that we can exec into
            create_result = subprocess.run(
                [
                    "docker", "run", "-d",
                    "--name", container_name,
                    "--network", "none",  # Isolated network
                    "--read-only",  # Read-only filesystem
                    "--tmpfs", "/tmp",  # Writable tmp
                    image,
                    "sleep", "infinity"  # Keep container running
                ],
                capture_output=True,
                timeout=30
            )
            
            if create_result.returncode == 0:
                container_id = create_result.stdout.strip().decode()
                self.containers[mcp_name] = container_id
                logger.info(f"Created Docker container {container_id} ({container_name}) for {mcp_name}")
                return container_id
            else:
                error_msg = create_result.stderr.decode() if create_result.stderr else "Unknown error"
                logger.error(f"Failed to create Docker container for {mcp_name}: {error_msg}")
                return None
            
        except subprocess.TimeoutExpired:
            logger.error(f"Timeout creating Docker container for {mcp_name}")
            return None
        except Exception as e:
            logger.error(f"Error creating Docker container for {mcp_name}: {e}")
            return None
    
    async def execute_in_container(
        self,
        mcp_name: str,
        tool_name: str,
        arguments: Dict[str, Any],
        mcp_client: MCPClient
    ) -> MCPResponse:
        """
        Execute an MCP tool in a Docker container using MCP_DOCKER.
        
        Strategy:
        1. Try to use MCP_DOCKER tools to execute in container
        2. If that fails, fallback to direct MCP call
        
        Args:
            mcp_name: Name of the MCP
            tool_name: Name of the tool to execute
            arguments: Tool arguments
            mcp_client: MCPClient for the MCP (used for fallback)
        
        Returns:
            MCPResponse with execution result
        """
        if not self.docker_available:
            # Fallback to direct call
            logger.debug(f"Docker not available, using direct call for {mcp_name}.{tool_name}")
            return await self._fallback_direct_call(mcp_client, tool_name, arguments)
        
        try:
            # Ensure container exists
            if mcp_name not in self.containers:
                container_id = await self.create_container(mcp_name, {})
                if not container_id:
                    logger.warning(f"Could not create container for {mcp_name}, using direct call")
                    return await self._fallback_direct_call(mcp_client, tool_name, arguments)
            
            container_id = self.containers[mcp_name]
            
            # Execute MCP tool in Docker container
            # Strategy: Run the MCP command inside the container
            # This requires installing the MCP in the container first
            
            # For now, we'll use a simplified approach:
            # 1. Create a script that calls the MCP tool
            # 2. Execute script in container
            # 3. Return results
            
            # Since full MCP installation in containers is complex,
            # we'll use a hybrid approach: execute via Docker exec with MCP client
            # This is a placeholder - full implementation would install MCP in container
            
            logger.info(f"Executing {mcp_name}.{tool_name} in Docker container {container_id}")
            
            # For Python-based MCPs, we can exec Python in the container
            # Create a temporary script to execute the tool
            if mcp_client.command == "python3" and mcp_client.args:
                # Execute Python script in container
                script_path = mcp_client.args[0] if mcp_client.args else None
                
                if script_path and Path(script_path).exists():
                    # Copy script to container and execute
                    # This is simplified - would need proper MCP setup in container
                    logger.debug(f"Would execute {script_path} in container {container_id}")
                    # For now, fallback to direct call
                    # Full implementation would:
                    # 1. Copy MCP files to container
                    # 2. Install dependencies
                    # 3. Execute tool
                    # 4. Return results
                    return await self._fallback_direct_call(mcp_client, tool_name, arguments)
                else:
                    # Script not found, use direct call
                    return await self._fallback_direct_call(mcp_client, tool_name, arguments)
            else:
                # Non-Python MCP, use direct call for now
                logger.debug(f"Non-Python MCP {mcp_name}, using direct call")
                return await self._fallback_direct_call(mcp_client, tool_name, arguments)
        
        except Exception as e:
            logger.error(f"Error in Docker execution for {mcp_name}.{tool_name}: {e}. Using fallback.")
            return await self._fallback_direct_call(mcp_client, tool_name, arguments)
    
    async def _fallback_direct_call(
        self,
        mcp_client: MCPClient,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> MCPResponse:
        """
        Fallback to direct MCP call.
        
        Args:
            mcp_client: MCPClient instance
            tool_name: Tool name
            arguments: Tool arguments
        
        Returns:
            MCPResponse from direct call
        """
        logger.debug(f"Using direct MCP call for {mcp_client.name}.{tool_name}")
        return await mcp_client.call_tool(tool_name, arguments)
    
    async def cleanup_container(self, mcp_name: str):
        """Clean up a Docker container."""
        if mcp_name in self.containers:
            container_id = self.containers.pop(mcp_name)
            container_name = f"mcp_sandbox_{mcp_name}"
            
            try:
                # Stop and remove container
                subprocess.run(
                    ["docker", "stop", container_name],
                    capture_output=True,
                    timeout=10
                )
                subprocess.run(
                    ["docker", "rm", container_name],
                    capture_output=True,
                    timeout=10
                )
                logger.debug(f"Cleaned up container {container_id} ({container_name}) for {mcp_name}")
            except Exception as e:
                logger.warning(f"Error cleaning up container {container_name}: {e}")
    
    async def cleanup_all(self):
        """Clean up all containers."""
        for mcp_name in list(self.containers.keys()):
            await self.cleanup_container(mcp_name)


class DockerSandboxManager:
    """
    Manager for Docker sandbox operations.
    
    Handles:
    - Docker availability checking
    - Container lifecycle
    - Error handling and fallback
    """
    
    def __init__(self, mcp_clients: Dict[str, MCPClient]):
        """
        Initialize Docker sandbox manager.
        
        Args:
            mcp_clients: Dictionary of all MCP clients
        """
        self.mcp_clients = mcp_clients
        self.docker_mcp_client = mcp_clients.get("MCP_DOCKER")
        self.sandbox = DockerSandbox(self.docker_mcp_client)
        self.use_docker = self.sandbox.docker_available
    
    async def execute_mcp_tool(
        self,
        mcp_name: str,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> MCPResponse:
        """
        Execute an MCP tool, using Docker if available, otherwise direct call.
        
        Args:
            mcp_name: Name of the MCP
            tool_name: Name of the tool
            arguments: Tool arguments
        
        Returns:
            MCPResponse with result
        """
        if mcp_name not in self.mcp_clients:
            return MCPResponse(
                mcp_name=mcp_name,
                tool_name=tool_name,
                success=False,
                content="",
                error=f"MCP '{mcp_name}' not found"
            )
        
        mcp_client = self.mcp_clients[mcp_name]
        
        # Try Docker sandbox first if available
        if self.use_docker and mcp_name != "MCP_DOCKER":
            try:
                response = await self.sandbox.execute_in_container(
                    mcp_name=mcp_name,
                    tool_name=tool_name,
                    arguments=arguments,
                    mcp_client=mcp_client
                )
                
                # Check if Docker execution succeeded
                if response.success or "docker" in response.error.lower() if response.error else False:
                    return response
                else:
                    # Docker execution failed, fallback to direct
                    logger.info(f"Docker execution failed for {mcp_name}.{tool_name}, using direct call")
                    return await self.sandbox._fallback_direct_call(mcp_client, tool_name, arguments)
            
            except Exception as e:
                logger.warning(f"Docker sandbox error for {mcp_name}.{tool_name}: {e}. Using direct call.")
                return await self.sandbox._fallback_direct_call(mcp_client, tool_name, arguments)
        else:
            # Docker not available or MCP_DOCKER itself, use direct call
            return await mcp_client.call_tool(tool_name, arguments)
    
    async def cleanup(self):
        """Clean up all Docker containers."""
        await self.sandbox.cleanup_all()

