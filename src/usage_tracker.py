#!/usr/bin/env python3
"""
MCP Usage Tracker - Tracks how often MCPs and tools are called.

Persists statistics to a JSON file for tracking across sessions.
"""

import json
import logging
from pathlib import Path
from typing import Dict, Optional
from datetime import datetime
from collections import defaultdict

logger = logging.getLogger(__name__)


class UsageTracker:
    """
    Tracks MCP and tool usage statistics.
    
    Stores:
    - MCP call counts
    - Tool call counts per MCP
    - Last call timestamps
    - Total calls
    """
    
    def __init__(self, stats_file: Optional[Path] = None):
        """
        Initialize usage tracker.
        
        Args:
            stats_file: Path to JSON file for persistence. 
                       Defaults to ~/.master-mcp/stats.json
        """
        if stats_file is None:
            stats_dir = Path.home() / ".master-mcp"
            stats_dir.mkdir(exist_ok=True)
            stats_file = stats_dir / "stats.json"
        
        self.stats_file = stats_file
        self.stats = self._load_stats()
    
    def _load_stats(self) -> Dict:
        """Load statistics from file."""
        if not self.stats_file.exists():
            return {
                "mcps": {},  # mcp_name -> count
                "tools": {},  # mcp_name -> {tool_name -> count}
                "last_called": {},  # mcp_name -> timestamp
                "total_calls": 0,
                "first_call": None,
                "last_call": None
            }
        
        try:
            with open(self.stats_file, 'r') as f:
                stats = json.load(f)
            
            # Ensure all required keys exist
            if "mcps" not in stats:
                stats["mcps"] = {}
            if "tools" not in stats:
                stats["tools"] = {}
            if "last_called" not in stats:
                stats["last_called"] = {}
            if "total_calls" not in stats:
                stats["total_calls"] = 0
            
            return stats
        except Exception as e:
            logger.error(f"Error loading stats: {e}")
            return {
                "mcps": {},
                "tools": {},
                "last_called": {},
                "total_calls": 0,
                "first_call": None,
                "last_call": None
            }
    
    def _save_stats(self):
        """Save statistics to file."""
        try:
            self.stats_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.stats_file, 'w') as f:
                json.dump(self.stats, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving stats: {e}")
    
    def track_call(self, mcp_name: str, tool_name: Optional[str] = None):
        """
        Track an MCP call.
        
        Args:
            mcp_name: Name of the MCP that was called
            tool_name: Optional name of the tool that was called
        """
        timestamp = datetime.now().isoformat()
        
        # Track MCP call
        if mcp_name not in self.stats["mcps"]:
            self.stats["mcps"][mcp_name] = 0
        self.stats["mcps"][mcp_name] += 1
        
        # Track tool call
        if tool_name:
            if mcp_name not in self.stats["tools"]:
                self.stats["tools"][mcp_name] = {}
            if tool_name not in self.stats["tools"][mcp_name]:
                self.stats["tools"][mcp_name][tool_name] = 0
            self.stats["tools"][mcp_name][tool_name] += 1
        
        # Update timestamps
        self.stats["last_called"][mcp_name] = timestamp
        self.stats["last_call"] = timestamp
        
        if self.stats["first_call"] is None:
            self.stats["first_call"] = timestamp
        
        # Update total
        self.stats["total_calls"] += 1
        
        # Save to file
        self._save_stats()
    
    def get_mcp_stats(self, mcp_name: Optional[str] = None) -> Dict:
        """
        Get statistics for an MCP or all MCPs.
        
        Args:
            mcp_name: Optional MCP name. If None, returns all MCPs.
        
        Returns:
            Dictionary with statistics
        """
        if mcp_name:
            return {
                "call_count": self.stats["mcps"].get(mcp_name, 0),
                "last_called": self.stats["last_called"].get(mcp_name),
                "tools": self.stats["tools"].get(mcp_name, {})
            }
        else:
            return {
                "mcps": self.stats["mcps"],
                "tools": self.stats["tools"],
                "last_called": self.stats["last_called"],
                "total_calls": self.stats["total_calls"],
                "first_call": self.stats["first_call"],
                "last_call": self.stats["last_call"]
            }
    
    def get_top_mcps(self, limit: int = 10) -> list:
        """
        Get top N most called MCPs.
        
        Args:
            limit: Number of MCPs to return
        
        Returns:
            List of tuples (mcp_name, count) sorted by count
        """
        mcps = list(self.stats["mcps"].items())
        mcps.sort(key=lambda x: x[1], reverse=True)
        return mcps[:limit]
    
    def get_top_tools(self, mcp_name: Optional[str] = None, limit: int = 10) -> list:
        """
        Get top N most called tools.
        
        Args:
            mcp_name: Optional MCP name. If None, returns across all MCPs.
            limit: Number of tools to return
        
        Returns:
            List of tuples ((mcp_name, tool_name), count) sorted by count
        """
        if mcp_name:
            if mcp_name not in self.stats["tools"]:
                return []
            tools = [(mcp_name, tool, count) 
                    for tool, count in self.stats["tools"][mcp_name].items()]
        else:
            tools = []
            for mcp, tool_dict in self.stats["tools"].items():
                for tool, count in tool_dict.items():
                    tools.append((mcp, tool, count))
        
        tools.sort(key=lambda x: x[2], reverse=True)
        return [(f"{mcp}.{tool}", count) for mcp, tool, count in tools[:limit]]
    
    def reset_stats(self):
        """Reset all statistics."""
        self.stats = {
            "mcps": {},
            "tools": {},
            "last_called": {},
            "total_calls": 0,
            "first_call": None,
            "last_call": None
        }
        self._save_stats()
        logger.info("Statistics reset")



