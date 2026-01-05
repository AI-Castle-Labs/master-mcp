#!/usr/bin/env python3
"""
Debug script to test if Nia MCP is actually being called and what data it returns.
"""
import asyncio
import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.mcp_client import MCPClient
import json

async def test_nia_direct():
    """Test calling Nia MCP directly to see what data it returns."""

    # Load Nia config from cursor config
    cursor_mcp_path = Path.home() / ".cursor" / "mcp.json"

    if not cursor_mcp_path.exists():
        print(f"❌ Cursor MCP config not found at {cursor_mcp_path}")
        return

    with open(cursor_mcp_path, 'r') as f:
        config = json.load(f)

    nia_config = config.get("mcpServers", {}).get("nia")

    if not nia_config:
        print("❌ Nia not found in Cursor config")
        return

    print("✅ Found Nia config:")
    print(f"   Command: {nia_config.get('command')}")
    print(f"   Args: {nia_config.get('args', [])}")
    print()

    # Create Nia client
    client = MCPClient(
        name="nia",
        command=nia_config["command"],
        args=nia_config.get("args", []),
        env=nia_config.get("env", {})
    )

    # Connect
    print("🔌 Connecting to Nia...")
    connected = await client.connect()

    if not connected:
        print("❌ Failed to connect to Nia")
        return

    print(f"✅ Connected! Found {len(client.tools)} tools:")
    for tool in client.tools:
        print(f"   - {tool.name}: {tool.description}")
    print()

    # Test manage_resource tool
    print("📞 Calling nia.manage_resource with action='list'...")
    try:
        response = await client.call_tool("manage_resource", {"action": "list"})
        print(f"   Success: {response.success}")
        print(f"   Content length: {len(response.content) if response.content else 0}")
        print(f"   Error: {response.error}")
        print()
        print("📄 ACTUAL RESPONSE DATA:")
        print("=" * 80)
        print(response.content[:2000] if response.content else "(empty)")
        print("=" * 80)
    except Exception as e:
        print(f"❌ Error calling tool: {e}")

    # Disconnect
    await client.disconnect()
    print("\n✅ Disconnected")

if __name__ == "__main__":
    asyncio.run(test_nia_direct())
