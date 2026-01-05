"""
Example usage of the Batch MCP Sandbox Environment
"""
import asyncio
from batch_mcp_processor import (
    BatchMCPProcessor,
    process_user_query_with_agents,
    coding_agent_with_batch_analysis
)
from batch_models import MCPCapabilities, CallPriority


async def example_1_basic_usage():
    """Example 1: Basic usage with manual call collection"""
    print("\n" + "=" * 70)
    print("EXAMPLE 1: Basic Usage with Manual Call Collection")
    print("=" * 70)

    # Initialize processor
    processor = BatchMCPProcessor(working_dir=".")

    # Register some example MCP servers
    processor.register_mcps([
        MCPCapabilities(
            name="filesystem",
            description="File system operations",
            tools=[
                {"name": "read_file", "description": "Read a file"},
                {"name": "write_file", "description": "Write to a file"},
                {"name": "list_directory", "description": "List directory contents"}
            ]
        ),
        MCPCapabilities(
            name="database",
            description="Database operations",
            tools=[
                {"name": "query", "description": "Execute SQL query"},
                {"name": "insert", "description": "Insert data"},
            ]
        )
    ])

    # Enable batch mode
    processor.enable_batch_mode()

    # Manually add some calls
    processor.intercept_call(
        mcp_name="filesystem",
        tool_name="read_file",
        arguments={"path": "/etc/config.json"},
        priority=CallPriority.HIGH.value
    )

    processor.intercept_call(
        mcp_name="filesystem",
        tool_name="list_directory",
        arguments={"path": "/var/log"},
        priority=CallPriority.MEDIUM.value
    )

    processor.intercept_call(
        mcp_name="database",
        tool_name="query",
        arguments={"sql": "SELECT * FROM users LIMIT 10"},
        priority=CallPriority.HIGH.value
    )

    print(f"\nCollected {processor.get_pending_call_count()} calls")

    # Execute batch and get formatted results
    agent_context = await processor.execute_and_aggregate(agent_type="coding")

    print("\n" + "-" * 70)
    print("RESULTS:")
    print("-" * 70)
    print(f"Summary: {agent_context.summary}")
    print(f"\nActionable Insights:")
    for insight in agent_context.actionable_insights:
        print(f"  - {insight}")

    return agent_context


async def example_2_query_analysis():
    """Example 2: Using query analysis with agents"""
    print("\n" + "=" * 70)
    print("EXAMPLE 2: Query Analysis with Agents")
    print("=" * 70)

    # Initialize processor
    processor = BatchMCPProcessor(working_dir=".")

    # Register MCP servers
    processor.register_mcps([
        MCPCapabilities(
            name="code_analysis",
            description="Code analysis tools",
            tools=[
                {"name": "analyze_complexity", "description": "Analyze code complexity"},
                {"name": "find_bugs", "description": "Find potential bugs"},
                {"name": "suggest_refactoring", "description": "Suggest refactoring"}
            ]
        ),
        MCPCapabilities(
            name="git",
            description="Git operations",
            tools=[
                {"name": "get_history", "description": "Get commit history"},
                {"name": "get_diff", "description": "Get file differences"}
            ]
        )
    ])

    # Use the complete flow with query analysis
    user_query = "Analyze the codebase for bugs and suggest improvements"

    agent_context = await process_user_query_with_agents(
        user_query=user_query,
        context={"agent_type": "analysis"},
        processor=processor
    )

    print("\n" + "-" * 70)
    print("RESULTS:")
    print("-" * 70)
    print(f"Summary: {agent_context.summary}")
    print(f"\nFormatted Results:")
    for key, value in agent_context.formatted_results.items():
        print(f"  {key}: {value}")

    return agent_context


async def example_3_coding_agent():
    """Example 3: Coding agent with batch analysis"""
    print("\n" + "=" * 70)
    print("EXAMPLE 3: Coding Agent with Batch Analysis")
    print("=" * 70)

    # Initialize processor
    processor = BatchMCPProcessor(working_dir=".")

    # Register MCP servers
    processor.register_mcps([
        MCPCapabilities(
            name="lsp",
            description="Language Server Protocol",
            tools=[
                {"name": "get_completions", "description": "Get code completions"},
                {"name": "get_hover", "description": "Get hover information"},
                {"name": "find_references", "description": "Find references"}
            ]
        ),
        MCPCapabilities(
            name="filesystem",
            description="File system operations",
            tools=[
                {"name": "read_file", "description": "Read a file"},
                {"name": "search_files", "description": "Search for files"}
            ]
        )
    ])

    # Use coding agent helper
    task_description = "Implement a new authentication module with OAuth support"

    agent_context = await coding_agent_with_batch_analysis(
        task_description=task_description,
        processor=processor
    )

    print("\n" + "-" * 70)
    print("RESULTS:")
    print("-" * 70)
    print(f"Agent Type: {agent_context.agent_type}")
    print(f"Summary: {agent_context.summary}")
    print(f"\nActionable Insights:")
    for insight in agent_context.actionable_insights:
        print(f"  - {insight}")

    return agent_context


async def example_4_parallel_fallback():
    """Example 4: Demonstrating parallel fallback"""
    print("\n" + "=" * 70)
    print("EXAMPLE 4: Parallel Execution Fallback")
    print("=" * 70)

    processor = BatchMCPProcessor(working_dir=".")

    # Register MCPs
    processor.register_mcps([
        MCPCapabilities(
            name="api_server",
            description="API server",
            tools=[
                {"name": "get_users", "description": "Get users"},
                {"name": "get_posts", "description": "Get posts"}
            ]
        )
    ])

    # Enable batch mode and add calls
    processor.enable_batch_mode()

    for i in range(10):
        processor.intercept_call(
            mcp_name="api_server",
            tool_name="get_users",
            arguments={"page": i},
            priority=CallPriority.MEDIUM.value
        )

    print(f"\nCollected {processor.get_pending_call_count()} calls")

    # Force parallel execution
    print("\nForcing parallel execution mode...")
    agent_context = await processor.execute_and_aggregate(
        agent_type="coding",
        force_parallel=True
    )

    print("\n" + "-" * 70)
    print("RESULTS:")
    print("-" * 70)
    print(f"Summary: {agent_context.summary}")

    return agent_context


async def main():
    """Run all examples"""
    print("\n")
    print("*" * 70)
    print("BATCH MCP SANDBOX ENVIRONMENT - EXAMPLES")
    print("*" * 70)

    try:
        # Run examples
        await example_1_basic_usage()
        await asyncio.sleep(1)

        await example_2_query_analysis()
        await asyncio.sleep(1)

        await example_3_coding_agent()
        await asyncio.sleep(1)

        await example_4_parallel_fallback()

        print("\n" + "*" * 70)
        print("ALL EXAMPLES COMPLETED SUCCESSFULLY")
        print("*" * 70 + "\n")

    except Exception as e:
        print(f"\n❌ Error running examples: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
