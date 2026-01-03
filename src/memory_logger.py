#!/usr/bin/env python3
"""
Memory Logger - Logs MCP calls to supermemory for use by other coding agents.
"""

import json
import os
import logging
from datetime import datetime
from typing import Dict, Any, Optional
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)

try:
    import httpx
    HAS_HTTPX = True
except ImportError:
    HAS_HTTPX = False
    logger.warning("httpx not installed. Memory logging will use MCP client instead.")


@dataclass
class MCPCallLog:
    """Represents a logged MCP call."""
    timestamp: str
    query: Optional[str]
    mcp_name: str
    tool_name: str
    tool_arguments: Dict[str, Any]
    success: bool
    response_content: str
    error: Optional[str] = None
    routing_method: Optional[str] = None
    intent: Optional[str] = None


class MemoryLogger:
    """
    Logs MCP calls to supermemory for use by other coding agents like Claude Code.
    
    Can use either direct HTTP API calls or MCP client to store memories.
    """
    
    def __init__(self, supermemory_mcp_client=None, enabled: bool = True):
        """
        Initialize memory logger.
        
        Args:
            supermemory_mcp_client: Optional MCPClient instance for api-supermemory-ai
            enabled: Whether memory logging is enabled (default: True)
        """
        self.enabled = enabled
        self.supermemory_client = supermemory_mcp_client
        self.use_mcp_client = supermemory_mcp_client is not None
        
        # Supermemory API configuration (if using direct HTTP)
        self.supermemory_api_url = os.environ.get("SUPERMEMORY_API_URL", "https://api.supermemory.ai/mcp")
        self.supermemory_project = os.environ.get("SUPERMEMORY_PROJECT", "default")
        self.supermemory_api_key = os.environ.get("SUPERMEMORY_API_KEY")
        
        if not self.enabled:
            logger.info("Memory logging is disabled")
        elif self.use_mcp_client:
            logger.info("Memory logger initialized with MCP client")
        elif HAS_HTTPX and self.supermemory_api_key:
            logger.info("Memory logger initialized with HTTP client")
        else:
            logger.warning("Memory logger initialized but no storage method available. Set SUPERMEMORY_API_KEY or provide MCP client.")
    
    async def log_mcp_call(
        self,
        mcp_name: str,
        tool_name: str,
        tool_arguments: Dict[str, Any],
        success: bool,
        response_content: str,
        query: Optional[str] = None,
        error: Optional[str] = None,
        routing_method: Optional[str] = None,
        intent: Optional[str] = None
    ):
        """
        Log an MCP call to supermemory.
        
        Args:
            mcp_name: Name of the MCP server
            tool_name: Name of the tool called
            tool_arguments: Arguments passed to the tool
            success: Whether the call was successful
            response_content: Response content from the tool
            query: Original user query (if available)
            error: Error message (if call failed)
            routing_method: Method used for routing (ai-powered/rule-based)
            intent: Detected intent of the query
        """
        if not self.enabled:
            return
        
        # Create log entry
        log_entry = MCPCallLog(
            timestamp=datetime.utcnow().isoformat(),
            query=query,
            mcp_name=mcp_name,
            tool_name=tool_name,
            tool_arguments=tool_arguments,
            success=success,
            response_content=response_content,
            error=error,
            routing_method=routing_method,
            intent=intent
        )
        
        # Format memory content for supermemory
        memory_content = self._format_memory_content(log_entry)
        
        # Store to supermemory
        try:
            if self.use_mcp_client:
                await self._store_via_mcp(memory_content)
            elif HAS_HTTPX and self.supermemory_api_key:
                await self._store_via_http(memory_content)
            else:
                logger.debug("No storage method available for memory logging")
        except Exception as e:
            logger.error(f"Failed to log MCP call to memory: {e}", exc_info=True)
    
    def _format_memory_content(self, log_entry: MCPCallLog) -> str:
        """
        Format the log entry into a searchable memory string.
        
        Args:
            log_entry: The MCP call log entry
            
        Returns:
            Formatted string for supermemory
        """
        parts = []
        
        # Header
        parts.append(f"MCP Call Log - {log_entry.timestamp}")
        parts.append("=" * 50)
        
        # Query (if available)
        if log_entry.query:
            parts.append(f"\nQuery: {log_entry.query}")
        
        # MCP and Tool info
        parts.append(f"\nMCP Server: {log_entry.mcp_name}")
        parts.append(f"Tool: {log_entry.tool_name}")
        
        # Routing info
        if log_entry.routing_method:
            parts.append(f"Routing Method: {log_entry.routing_method}")
        if log_entry.intent:
            parts.append(f"Intent: {log_entry.intent}")
        
        # Arguments
        if log_entry.tool_arguments:
            parts.append(f"\nTool Arguments:")
            parts.append(json.dumps(log_entry.tool_arguments, indent=2))
        
        # Result
        parts.append(f"\nResult: {'SUCCESS' if log_entry.success else 'FAILED'}")
        
        # Response content
        if log_entry.success and log_entry.response_content:
            # Truncate very long responses
            content = log_entry.response_content
            if len(content) > 2000:
                content = content[:2000] + "... [truncated]"
            parts.append(f"\nResponse:")
            parts.append(content)
        
        # Error (if any)
        if log_entry.error:
            parts.append(f"\nError: {log_entry.error}")
        
        # Metadata for searchability
        parts.append(f"\n---")
        parts.append(f"Tags: mcp_call, {log_entry.mcp_name}, {log_entry.tool_name}")
        if log_entry.success:
            parts.append("success")
        else:
            parts.append("failed")
        
        return "\n".join(parts)
    
    async def _store_via_mcp(self, memory_content: str):
        """Store memory using MCP client."""
        if not self.supermemory_client:
            return
        
        try:
            # Call addMemory tool via MCP client
            # Note: api-supermemory-ai uses "thingToRemember" parameter
            response = await self.supermemory_client.call_tool(
                "addMemory",
                {
                    "thingToRemember": memory_content
                }
            )
            
            if response.success:
                logger.debug(f"Successfully logged MCP call to memory")
            else:
                logger.warning(f"Failed to log to memory via MCP: {response.error}")
        except Exception as e:
            logger.error(f"Error storing memory via MCP: {e}")
    
    async def _store_via_http(self, memory_content: str):
        """Store memory using direct HTTP API call."""
        if not HAS_HTTPX or not self.supermemory_api_key:
            return
        
        try:
            async with httpx.AsyncClient() as client:
                # Note: This is a placeholder - actual API may differ
                # You may need to adjust based on supermemory API documentation
                response = await client.post(
                    f"{self.supermemory_api_url}/memories",
                    json={
                        "content": memory_content,
                        "project": self.supermemory_project
                    },
                    headers={
                        "Authorization": f"Bearer {self.supermemory_api_key}",
                        "x-sm-project": self.supermemory_project
                    },
                    timeout=10.0
                )
                
                if response.status_code == 200:
                    logger.debug("Successfully logged MCP call to memory via HTTP")
                else:
                    logger.warning(f"Failed to log to memory via HTTP: {response.status_code} - {response.text}")
        except Exception as e:
            logger.error(f"Error storing memory via HTTP: {e}")

