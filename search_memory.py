#!/usr/bin/env python3
"""Search supermemory to see what's stored."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.master_mcp_server import MasterMCPServer


async def search_memory():
    """Search supermemory for stored memories."""
    server = MasterMCPServer(use_ai=True, enable_memory_logging=False)
    await server._connect_all_mcps()
    
    # Check if api-supermemory-ai is connected
    if 'api-supermemory-ai' not in server.clients:
        print('❌ api-supermemory-ai MCP not connected')
        print('   Available MCPs:', ', '.join(server.clients.keys()))
        return
    
    client = server.clients['api-supermemory-ai']
    
    # Try to search memory
    print('🔍 Searching supermemory...')
    print()
    
    # Search with a general query
    response = await client.call_tool('search', {'informationToGet': 'all memories'})
    
    if response.success:
        print('✅ Found in supermemory:')
        print('=' * 70)
        print(response.content)
        print('=' * 70)
    else:
        print(f'❌ Error: {response.error}')
        print()
        print('Trying alternative search...')
        # Try with different parameter
        response2 = await client.call_tool('search', {'informationToGet': 'memory'})
        if response2.success:
            print('✅ Found:')
            print(response2.content)
        else:
            print(f'❌ Error: {response2.error}')
            print()
            print('Available tools:', [t.name for t in client.tools])


if __name__ == '__main__':
    asyncio.run(search_memory())



