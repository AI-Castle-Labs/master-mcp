"""
Dummy Database MCP Server for testing
Simulates database operations
"""
import asyncio
from datetime import datetime
from typing import Dict, Any, List


class DatabaseMCP:
    """Simulated database MCP server"""

    def __init__(self, name: str = "database"):
        self.name = name
        self.connected = False
        self.call_count = 0
        # Simulated database
        self.tables = {
            "users": [
                {"id": 1, "name": "Alice", "email": "alice@example.com", "role": "admin"},
                {"id": 2, "name": "Bob", "email": "bob@example.com", "role": "user"},
                {"id": 3, "name": "Charlie", "email": "charlie@example.com", "role": "user"},
                {"id": 4, "name": "Diana", "email": "diana@example.com", "role": "moderator"},
            ],
            "posts": [
                {"id": 1, "user_id": 1, "title": "First Post", "content": "Hello World"},
                {"id": 2, "user_id": 2, "title": "Second Post", "content": "Testing"},
                {"id": 3, "user_id": 1, "title": "Third Post", "content": "More content"},
            ],
            "products": [
                {"id": 1, "name": "Widget", "price": 19.99, "stock": 100},
                {"id": 2, "name": "Gadget", "price": 29.99, "stock": 50},
                {"id": 3, "name": "Doohickey", "price": 9.99, "stock": 200},
            ]
        }

    async def connect(self):
        """Connect to MCP server"""
        await asyncio.sleep(0.08)  # Simulate connection time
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
        await asyncio.sleep(0.12)  # Simulate query time

        if tool_name == "query":
            return await self._query(arguments)
        elif tool_name == "insert":
            return await self._insert(arguments)
        elif tool_name == "update":
            return await self._update(arguments)
        elif tool_name == "delete":
            return await self._delete(arguments)
        else:
            raise ValueError(f"Unknown tool: {tool_name}")

    async def _query(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Query tool - simulates SQL SELECT"""
        table = arguments.get("table")
        limit = arguments.get("limit", 10)
        filter_col = arguments.get("filter_column")
        filter_val = arguments.get("filter_value")

        if not table:
            return {"error": "Missing 'table' argument"}

        if table not in self.tables:
            return {
                "status": "error",
                "error": f"Table not found: {table}",
                "timestamp": datetime.now().isoformat()
            }

        results = self.tables[table].copy()

        # Apply filter if specified
        if filter_col and filter_val:
            results = [row for row in results if row.get(filter_col) == filter_val]

        # Apply limit
        results = results[:limit]

        return {
            "status": "success",
            "tool": "query",
            "table": table,
            "rows": results,
            "count": len(results),
            "timestamp": datetime.now().isoformat()
        }

    async def _insert(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Insert tool - simulates SQL INSERT"""
        table = arguments.get("table")
        data = arguments.get("data", {})

        if not table:
            return {"error": "Missing 'table' argument"}

        if table not in self.tables:
            return {"error": f"Table not found: {table}"}

        # Generate new ID
        new_id = max([row.get("id", 0) for row in self.tables[table]], default=0) + 1
        data["id"] = new_id

        self.tables[table].append(data)

        return {
            "status": "success",
            "tool": "insert",
            "table": table,
            "inserted_id": new_id,
            "timestamp": datetime.now().isoformat()
        }

    async def _update(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Update tool - simulates SQL UPDATE"""
        table = arguments.get("table")
        record_id = arguments.get("id")
        updates = arguments.get("updates", {})

        if not table or record_id is None:
            return {"error": "Missing required arguments"}

        if table not in self.tables:
            return {"error": f"Table not found: {table}"}

        # Find and update record
        updated = False
        for row in self.tables[table]:
            if row.get("id") == record_id:
                row.update(updates)
                updated = True
                break

        return {
            "status": "success" if updated else "error",
            "tool": "update",
            "table": table,
            "updated": updated,
            "timestamp": datetime.now().isoformat()
        }

    async def _delete(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Delete tool - simulates SQL DELETE"""
        table = arguments.get("table")
        record_id = arguments.get("id")

        if not table or record_id is None:
            return {"error": "Missing required arguments"}

        if table not in self.tables:
            return {"error": f"Table not found: {table}"}

        # Find and delete record
        original_count = len(self.tables[table])
        self.tables[table] = [row for row in self.tables[table] if row.get("id") != record_id]
        deleted_count = original_count - len(self.tables[table])

        return {
            "status": "success",
            "tool": "delete",
            "table": table,
            "deleted_count": deleted_count,
            "timestamp": datetime.now().isoformat()
        }

    def get_capabilities(self) -> Dict[str, Any]:
        """Get MCP capabilities"""
        return {
            "name": self.name,
            "description": "Database operations MCP",
            "tools": [
                {
                    "name": "query",
                    "description": "Query database table",
                    "parameters": ["table", "limit", "filter_column", "filter_value"]
                },
                {
                    "name": "insert",
                    "description": "Insert data into table",
                    "parameters": ["table", "data"]
                },
                {
                    "name": "update",
                    "description": "Update record in table",
                    "parameters": ["table", "id", "updates"]
                },
                {
                    "name": "delete",
                    "description": "Delete record from table",
                    "parameters": ["table", "id"]
                }
            ]
        }
