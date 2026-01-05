#!/usr/bin/env python3
"""
Debug script to simulate the exact CLI flow and see where hallucination occurs.
"""
import asyncio
import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

# Ensure we have an OpenAI API key
if not os.environ.get("OPENAI_API_KEY"):
    print("❌ OPENAI_API_KEY not set. This is likely why the CLI isn't working properly.")
    print("Set it with: export OPENAI_API_KEY='your-key-here'")
    sys.exit(1)

from src.master_mcp_server import MasterMCPServer
import logging

# Enable detailed logging
logging.basicConfig(level=logging.INFO, format='%(name)s: %(message)s')

async def test_cli_flow():
    """Test the exact flow the CLI uses."""

    query = "what codebase is indexed in nia?"

    print("=" * 80)
    print(f"Testing query: '{query}'")
    print("=" * 80)
    print()

    # Initialize server (same as CLI does)
    config_path = Path.home() / ".master-mcp" / "config.json"

    if not config_path.exists():
        print("❌ No master-mcp config found. Run the CLI first to generate it.")
        return

    print("🔧 Initializing Master MCP Server...")
    server = MasterMCPServer(config_path=str(config_path), use_ai=True, ai_model="gpt-4o-mini")

    print("🔌 Connecting to MCPs...")
    await server._connect_all_mcps()

    print(f"✅ Connected to {len(server.clients)} MCPs")
    print()

    # Process query using simple handler (same as CLI)
    if server.simple_mcp_handler:
        print("📞 Processing query with SimpleMultiMCPHandler...")
        print()

        result_dict = await server.simple_mcp_handler.process_query(query)

        print()
        print("=" * 80)
        print("RESULTS:")
        print("=" * 80)
        print(f"Success: {result_dict.get('success')}")
        print(f"MCPs called: {result_dict.get('mcps_called')}")
        print()

        if result_dict.get("results"):
            print("Tool calls:")
            for r in result_dict["results"]:
                print(f"  - {r['mcp']}.{r['tool']}: {'✓' if r['success'] else '✗'}")
                if r.get('content'):
                    print(f"    Content preview: {r['content'][:200]}...")
                print()

        print("SUMMARY:")
        print("-" * 80)
        print(result_dict.get("summary"))
        print("=" * 80)
    else:
        print("❌ Simple MCP handler not available")

    # Cleanup
    for client in server.clients.values():
        await client.disconnect()

    print("\n✅ Done")

if __name__ == "__main__":
    asyncio.run(test_cli_flow())
