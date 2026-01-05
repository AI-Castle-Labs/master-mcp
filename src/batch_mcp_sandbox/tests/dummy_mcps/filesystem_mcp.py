"""
Dummy Filesystem MCP Server for testing
Simulates file system operations
"""
import asyncio
import json
from datetime import datetime
from typing import Dict, Any, List
from pathlib import Path


class FilesystemMCP:
    """Simulated filesystem MCP server"""

    def __init__(self, name: str = "filesystem"):
        self.name = name
        self.connected = False
        self.call_count = 0
        # Simulated file system
        self.files = {
            "/etc/config.json": {"content": '{"app": "test", "version": "1.0"}'},
            "/var/log/app.log": {"content": "2024-01-01 INFO: Application started\n2024-01-01 DEBUG: Processing request"},
            "/home/user/data.txt": {"content": "Sample data content"},
        }
        self.directories = {
            "/etc": ["config.json", "settings.ini"],
            "/var/log": ["app.log", "error.log", "access.log"],
            "/home/user": ["data.txt", "notes.md", "script.py"]
        }

    async def connect(self):
        """Connect to MCP server"""
        await asyncio.sleep(0.05)  # Simulate connection time
        self.connected = True
        print(f"✅ {self.name} MCP connected")

    async def disconnect(self):
        """Disconnect from MCP server"""
        self.connected = False
        print(f"Disconnected from {self.name} MCP")

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Call a tool on the MCP server"""
        if not self.connected:
            raise RuntimeError(f"{self.name} MCP is not connected")

        self.call_count += 1
        await asyncio.sleep(0.1)  # Simulate processing time

        # Route to appropriate tool handler
        if tool_name == "read_file":
            return await self._read_file(arguments)
        elif tool_name == "write_file":
            return await self._write_file(arguments)
        elif tool_name == "list_directory":
            return await self._list_directory(arguments)
        elif tool_name == "search_files":
            return await self._search_files(arguments)
        else:
            raise ValueError(f"Unknown tool: {tool_name}")

    async def _read_file(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Read file tool"""
        path = arguments.get("path")
        if not path:
            return {"error": "Missing 'path' argument"}

        if path in self.files:
            return {
                "status": "success",
                "tool": "read_file",
                "path": path,
                "content": self.files[path]["content"],
                "size": len(self.files[path]["content"]),
                "timestamp": datetime.now().isoformat()
            }
        else:
            return {
                "status": "error",
                "error": f"File not found: {path}",
                "timestamp": datetime.now().isoformat()
            }

    async def _write_file(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Write file tool"""
        path = arguments.get("path")
        content = arguments.get("content", "")

        if not path:
            return {"error": "Missing 'path' argument"}

        self.files[path] = {"content": content}

        return {
            "status": "success",
            "tool": "write_file",
            "path": path,
            "bytes_written": len(content),
            "timestamp": datetime.now().isoformat()
        }

    async def _list_directory(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """List directory tool"""
        path = arguments.get("path")
        if not path:
            return {"error": "Missing 'path' argument"}

        if path in self.directories:
            return {
                "status": "success",
                "tool": "list_directory",
                "path": path,
                "files": self.directories[path],
                "count": len(self.directories[path]),
                "timestamp": datetime.now().isoformat()
            }
        else:
            return {
                "status": "error",
                "error": f"Directory not found: {path}",
                "timestamp": datetime.now().isoformat()
            }

    async def _search_files(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Search files tool"""
        pattern = arguments.get("pattern", "")
        directory = arguments.get("directory", "/")

        matching_files = []
        for path in self.files.keys():
            if pattern.lower() in path.lower():
                matching_files.append(path)

        return {
            "status": "success",
            "tool": "search_files",
            "pattern": pattern,
            "matches": matching_files,
            "count": len(matching_files),
            "timestamp": datetime.now().isoformat()
        }

    def get_capabilities(self) -> Dict[str, Any]:
        """Get MCP capabilities"""
        return {
            "name": self.name,
            "description": "Filesystem operations MCP",
            "tools": [
                {
                    "name": "read_file",
                    "description": "Read contents of a file",
                    "parameters": ["path"]
                },
                {
                    "name": "write_file",
                    "description": "Write content to a file",
                    "parameters": ["path", "content"]
                },
                {
                    "name": "list_directory",
                    "description": "List files in a directory",
                    "parameters": ["path"]
                },
                {
                    "name": "search_files",
                    "description": "Search for files matching a pattern",
                    "parameters": ["pattern", "directory"]
                }
            ]
        }
