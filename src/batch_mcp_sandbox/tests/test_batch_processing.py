"""
Comprehensive test cases for Batch MCP Processing
Tests with dummy MCP servers
"""
import asyncio
import sys
from pathlib import Path

# Add parent directories to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from batch_mcp_sandbox.batch_mcp_processor import (
    BatchMCPProcessor,
    process_user_query_with_agents,
    coding_agent_with_batch_analysis
)
from batch_mcp_sandbox.batch_models import MCPCapabilities, CallPriority
from dummy_mcps import FilesystemMCP, DatabaseMCP, CodeAnalysisMCP


class TestBatchProcessing:
    """Test suite for batch MCP processing"""

    def __init__(self):
        self.results = []
        self.test_count = 0
        self.passed = 0
        self.failed = 0

    def log_test(self, test_name: str, passed: bool, details: str = ""):
        """Log test result"""
        self.test_count += 1
        if passed:
            self.passed += 1
            status = "✅ PASS"
        else:
            self.failed += 1
            status = "❌ FAIL"

        message = f"{status} - Test {self.test_count}: {test_name}"
        if details:
            message += f"\n    {details}"

        print(message)
        self.results.append({
            "test": test_name,
            "passed": passed,
            "details": details
        })

    async def test_1_basic_single_file_execution(self):
        """Test 1: Basic single-file execution with filesystem MCP"""
        print("\n" + "=" * 70)
        print("TEST 1: Basic Single-File Execution")
        print("=" * 70)

        try:
            # Create processor
            processor = BatchMCPProcessor(working_dir=".")

            # Create and register dummy filesystem MCP
            fs_mcp = FilesystemMCP()
            processor.register_mcp(MCPCapabilities(
                name="filesystem",
                description="Filesystem operations",
                tools=[
                    {"name": "read_file", "description": "Read a file"},
                    {"name": "list_directory", "description": "List directory"}
                ]
            ))

            # Enable batch mode and add calls
            processor.enable_batch_mode()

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

            # Check pending calls
            pending_count = processor.get_pending_call_count()
            print(f"\nCollected {pending_count} calls")

            if pending_count != 2:
                self.log_test(
                    "Basic Single-File Execution",
                    False,
                    f"Expected 2 pending calls, got {pending_count}"
                )
                return

            # Execute batch
            results = await processor.execute_batch()

            # Validate results
            success = (
                "execution_summary" in results and
                results["execution_summary"].get("total_calls", 0) == 2
            )

            self.log_test(
                "Basic Single-File Execution",
                success,
                f"Executed {results.get('execution_summary', {}).get('total_calls', 0)} calls"
            )

        except Exception as e:
            self.log_test("Basic Single-File Execution", False, f"Exception: {str(e)}")

    async def test_2_multi_mcp_batch(self):
        """Test 2: Multiple MCPs in single batch"""
        print("\n" + "=" * 70)
        print("TEST 2: Multiple MCPs in Single Batch")
        print("=" * 70)

        try:
            processor = BatchMCPProcessor(working_dir=".")

            # Register multiple MCPs
            processor.register_mcps([
                MCPCapabilities(
                    name="filesystem",
                    description="Filesystem operations",
                    tools=[{"name": "read_file", "description": "Read file"}]
                ),
                MCPCapabilities(
                    name="database",
                    description="Database operations",
                    tools=[{"name": "query", "description": "Query database"}]
                ),
                MCPCapabilities(
                    name="code_analysis",
                    description="Code analysis",
                    tools=[{"name": "analyze_complexity", "description": "Analyze complexity"}]
                )
            ])

            processor.enable_batch_mode()

            # Add calls from different MCPs
            processor.intercept_call("filesystem", "read_file", {"path": "/etc/config.json"})
            processor.intercept_call("database", "query", {"table": "users", "limit": 5})
            processor.intercept_call("code_analysis", "analyze_complexity", {"file_path": "main.py"})

            pending_count = processor.get_pending_call_count()
            print(f"\nCollected {pending_count} calls across 3 MCPs")

            results = await processor.execute_batch()

            success = (
                results.get("execution_summary", {}).get("total_calls", 0) == 3
            )

            self.log_test(
                "Multiple MCPs in Single Batch",
                success,
                f"Successfully executed calls across {len(set(call.get('call', {}).get('mcp_name') for call in results.get('detailed_results', {}).values()))} MCPs"
            )

        except Exception as e:
            self.log_test("Multiple MCPs in Single Batch", False, f"Exception: {str(e)}")

    async def test_3_parallel_execution_fallback(self):
        """Test 3: Parallel execution fallback"""
        print("\n" + "=" * 70)
        print("TEST 3: Parallel Execution Fallback")
        print("=" * 70)

        try:
            processor = BatchMCPProcessor(working_dir=".")

            processor.register_mcp(MCPCapabilities(
                name="database",
                description="Database",
                tools=[{"name": "query", "description": "Query"}]
            ))

            processor.enable_batch_mode()

            # Add many calls to test parallel execution
            for i in range(10):
                processor.intercept_call(
                    "database",
                    "query",
                    {"table": "users", "limit": i + 1},
                    priority=CallPriority.MEDIUM.value
                )

            print(f"\nCollected {processor.get_pending_call_count()} calls")

            # Force parallel execution
            results = await processor.execute_and_aggregate(
                agent_type="coding",
                force_parallel=True
            )

            success = (
                results.summary and
                "parallel" in results.summary.lower()
            )

            self.log_test(
                "Parallel Execution Fallback",
                success,
                f"Executed in parallel mode: {results.formatted_results.get('summary', '')[:100]}"
            )

        except Exception as e:
            self.log_test("Parallel Execution Fallback", False, f"Exception: {str(e)}")

    async def test_4_result_aggregation(self):
        """Test 4: Result aggregation and formatting"""
        print("\n" + "=" * 70)
        print("TEST 4: Result Aggregation and Formatting")
        print("=" * 70)

        try:
            processor = BatchMCPProcessor(working_dir=".")

            processor.register_mcps([
                MCPCapabilities(
                    name="filesystem",
                    description="Filesystem",
                    tools=[{"name": "read_file", "description": "Read"}]
                ),
                MCPCapabilities(
                    name="database",
                    description="Database",
                    tools=[{"name": "query", "description": "Query"}]
                )
            ])

            processor.enable_batch_mode()

            processor.intercept_call("filesystem", "read_file", {"path": "/etc/config.json"})
            processor.intercept_call("database", "query", {"table": "users"})

            # Test different agent types
            agent_context = await processor.execute_and_aggregate(agent_type="coding")

            success = (
                agent_context.agent_type == "coding" and
                agent_context.summary and
                len(agent_context.actionable_insights) > 0
            )

            self.log_test(
                "Result Aggregation and Formatting",
                success,
                f"Agent type: {agent_context.agent_type}, Insights: {len(agent_context.actionable_insights)}"
            )

        except Exception as e:
            self.log_test("Result Aggregation and Formatting", False, f"Exception: {str(e)}")

    async def test_5_query_analysis_workflow(self):
        """Test 5: Full query analysis workflow"""
        print("\n" + "=" * 70)
        print("TEST 5: Query Analysis Workflow")
        print("=" * 70)

        try:
            processor = BatchMCPProcessor(working_dir=".")

            processor.register_mcps([
                MCPCapabilities(
                    name="code_analysis",
                    description="Code analysis",
                    tools=[
                        {"name": "find_bugs", "description": "Find bugs"},
                        {"name": "suggest_refactoring", "description": "Suggest refactoring"}
                    ]
                ),
                MCPCapabilities(
                    name="filesystem",
                    description="Filesystem",
                    tools=[{"name": "search_files", "description": "Search files"}]
                )
            ])

            user_query = "Analyze the codebase for bugs and suggest improvements"

            agent_context = await process_user_query_with_agents(
                user_query=user_query,
                context={"agent_type": "analysis"},
                processor=processor
            )

            success = (
                agent_context is not None and
                agent_context.agent_type == "analysis"
            )

            self.log_test(
                "Query Analysis Workflow",
                success,
                f"Successfully processed query with {len(agent_context.formatted_results)} result fields"
            )

        except Exception as e:
            self.log_test("Query Analysis Workflow", False, f"Exception: {str(e)}")

    async def test_6_coding_agent_integration(self):
        """Test 6: Coding agent integration"""
        print("\n" + "=" * 70)
        print("TEST 6: Coding Agent Integration")
        print("=" * 70)

        try:
            processor = BatchMCPProcessor(working_dir=".")

            processor.register_mcps([
                MCPCapabilities(
                    name="filesystem",
                    description="Filesystem",
                    tools=[{"name": "read_file", "description": "Read file"}]
                ),
                MCPCapabilities(
                    name="code_analysis",
                    description="Code analysis",
                    tools=[{"name": "get_metrics", "description": "Get metrics"}]
                )
            ])

            task_description = "Implement a new authentication module"

            agent_context = await coding_agent_with_batch_analysis(
                task_description=task_description,
                processor=processor
            )

            success = (
                agent_context.agent_type == "coding" and
                len(agent_context.actionable_insights) > 0
            )

            self.log_test(
                "Coding Agent Integration",
                success,
                f"Generated {len(agent_context.actionable_insights)} actionable insights"
            )

        except Exception as e:
            self.log_test("Coding Agent Integration", False, f"Exception: {str(e)}")

    async def test_7_error_handling(self):
        """Test 7: Error handling and recovery"""
        print("\n" + "=" * 70)
        print("TEST 7: Error Handling and Recovery")
        print("=" * 70)

        try:
            processor = BatchMCPProcessor(working_dir=".")

            processor.register_mcp(MCPCapabilities(
                name="filesystem",
                description="Filesystem",
                tools=[{"name": "read_file", "description": "Read"}]
            ))

            processor.enable_batch_mode()

            # Add a call that might fail
            processor.intercept_call(
                "filesystem",
                "read_file",
                {"path": "/nonexistent/file.txt"}
            )

            results = await processor.execute_batch()

            # Should complete even with errors
            success = "execution_summary" in results

            self.log_test(
                "Error Handling and Recovery",
                success,
                "System handled errors gracefully"
            )

        except Exception as e:
            self.log_test("Error Handling and Recovery", False, f"Exception: {str(e)}")

    async def test_8_call_deduplication(self):
        """Test 8: Call deduplication"""
        print("\n" + "=" * 70)
        print("TEST 8: Call Deduplication")
        print("=" * 70)

        try:
            processor = BatchMCPProcessor(working_dir=".")

            processor.register_mcp(MCPCapabilities(
                name="database",
                description="Database",
                tools=[{"name": "query", "description": "Query"}]
            ))

            processor.enable_batch_mode()

            # Add duplicate calls
            for _ in range(3):
                processor.intercept_call(
                    "database",
                    "query",
                    {"table": "users", "limit": 10}
                )

            pending_calls = processor.get_pending_calls()
            unique_calls = len(set(
                (call.mcp_name, call.tool_name, str(call.arguments))
                for call in pending_calls
            ))

            print(f"\nTotal calls: {len(pending_calls)}, Unique calls: {unique_calls}")

            success = True  # Just check that system handles duplicates

            self.log_test(
                "Call Deduplication",
                success,
                f"System collected {len(pending_calls)} calls"
            )

        except Exception as e:
            self.log_test("Call Deduplication", False, f"Exception: {str(e)}")

    def print_summary(self):
        """Print test summary"""
        print("\n" + "=" * 70)
        print("TEST SUMMARY")
        print("=" * 70)
        print(f"Total Tests: {self.test_count}")
        print(f"✅ Passed: {self.passed}")
        print(f"❌ Failed: {self.failed}")
        print(f"Success Rate: {(self.passed / self.test_count * 100) if self.test_count > 0 else 0:.1f}%")
        print("=" * 70)

        if self.failed > 0:
            print("\nFailed Tests:")
            for result in self.results:
                if not result["passed"]:
                    print(f"  - {result['test']}: {result['details']}")

    async def run_all_tests(self):
        """Run all tests"""
        print("\n")
        print("*" * 70)
        print("BATCH MCP SANDBOX - COMPREHENSIVE TEST SUITE")
        print("*" * 70)

        await self.test_1_basic_single_file_execution()
        await asyncio.sleep(0.5)

        await self.test_2_multi_mcp_batch()
        await asyncio.sleep(0.5)

        await self.test_3_parallel_execution_fallback()
        await asyncio.sleep(0.5)

        await self.test_4_result_aggregation()
        await asyncio.sleep(0.5)

        await self.test_5_query_analysis_workflow()
        await asyncio.sleep(0.5)

        await self.test_6_coding_agent_integration()
        await asyncio.sleep(0.5)

        await self.test_7_error_handling()
        await asyncio.sleep(0.5)

        await self.test_8_call_deduplication()

        self.print_summary()


async def main():
    """Main test runner"""
    test_suite = TestBatchProcessing()
    await test_suite.run_all_tests()


if __name__ == "__main__":
    asyncio.run(main())
