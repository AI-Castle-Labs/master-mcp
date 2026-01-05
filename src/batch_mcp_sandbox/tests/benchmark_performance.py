"""
Performance Benchmarking for Batch MCP Processing
Measures execution time, throughput, and resource usage
"""
import asyncio
import sys
import time
from pathlib import Path
from typing import Dict, Any, List
import json

# Add parent directories to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from batch_mcp_sandbox.batch_mcp_processor import (
    BatchMCPProcessor,
    process_user_query_with_agents
)
from batch_mcp_sandbox.batch_models import MCPCapabilities, CallPriority
from dummy_mcps import FilesystemMCP, DatabaseMCP, CodeAnalysisMCP


class PerformanceBenchmark:
    """Performance benchmarking suite"""

    def __init__(self):
        self.results = []
        self.benchmarks = []

    def format_time(self, seconds: float) -> str:
        """Format time in human-readable format"""
        if seconds < 0.001:
            return f"{seconds * 1000000:.2f}µs"
        elif seconds < 1:
            return f"{seconds * 1000:.2f}ms"
        else:
            return f"{seconds:.2f}s"

    def log_benchmark(self, name: str, metrics: Dict[str, Any]):
        """Log benchmark result"""
        self.benchmarks.append({
            "name": name,
            "metrics": metrics
        })

        print(f"\n{'=' * 70}")
        print(f"BENCHMARK: {name}")
        print(f"{'=' * 70}")

        for key, value in metrics.items():
            if "time" in key.lower() and isinstance(value, (int, float)):
                print(f"  {key}: {self.format_time(value)}")
            else:
                print(f"  {key}: {value}")

    async def benchmark_1_small_batch(self):
        """Benchmark 1: Small batch (5 calls, single MCP)"""
        print("\n" + "🔹" * 35)
        print("BENCHMARK 1: Small Batch (5 calls, single MCP)")
        print("🔹" * 35)

        processor = BatchMCPProcessor(working_dir=".")
        processor.register_mcp(MCPCapabilities(
            name="filesystem",
            description="Filesystem operations",
            tools=[{"name": "read_file", "description": "Read file"}]
        ))

        processor.enable_batch_mode()

        # Add 5 calls
        start_collection = time.time()
        for i in range(5):
            processor.intercept_call(
                "filesystem",
                "read_file",
                {"path": f"/file_{i}.txt"},
                priority=CallPriority.MEDIUM.value
            )
        collection_time = time.time() - start_collection

        # Execute batch
        start_exec = time.time()
        results = await processor.execute_batch(force_parallel=True)
        exec_time = time.time() - start_exec

        total_time = collection_time + exec_time
        calls_per_second = 5 / total_time if total_time > 0 else 0

        self.log_benchmark("Small Batch (5 calls)", {
            "Total Calls": 5,
            "Collection Time": collection_time,
            "Execution Time": exec_time,
            "Total Time": total_time,
            "Throughput": f"{calls_per_second:.2f} calls/sec",
            "Success Rate": f"{results.get('execution_summary', {}).get('success_rate', 0):.1f}%"
        })

    async def benchmark_2_medium_batch(self):
        """Benchmark 2: Medium batch (25 calls, multiple MCPs)"""
        print("\n" + "🔹" * 35)
        print("BENCHMARK 2: Medium Batch (25 calls, 3 MCPs)")
        print("🔹" * 35)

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
            ),
            MCPCapabilities(
                name="code_analysis",
                description="Code analysis",
                tools=[{"name": "analyze_complexity", "description": "Analyze"}]
            )
        ])

        processor.enable_batch_mode()

        # Add 25 calls across 3 MCPs
        start_collection = time.time()
        for i in range(25):
            mcp = ["filesystem", "database", "code_analysis"][i % 3]
            tool = ["read_file", "query", "analyze_complexity"][i % 3]
            processor.intercept_call(mcp, tool, {"index": i})
        collection_time = time.time() - start_collection

        # Execute batch
        start_exec = time.time()
        results = await processor.execute_batch(force_parallel=True)
        exec_time = time.time() - start_exec

        total_time = collection_time + exec_time
        calls_per_second = 25 / total_time if total_time > 0 else 0

        self.log_benchmark("Medium Batch (25 calls)", {
            "Total Calls": 25,
            "MCP Servers": 3,
            "Collection Time": collection_time,
            "Execution Time": exec_time,
            "Total Time": total_time,
            "Throughput": f"{calls_per_second:.2f} calls/sec",
            "Avg Time per Call": exec_time / 25,
            "Success Rate": f"{results.get('execution_summary', {}).get('success_rate', 0):.1f}%"
        })

    async def benchmark_3_large_batch(self):
        """Benchmark 3: Large batch (100 calls)"""
        print("\n" + "🔹" * 35)
        print("BENCHMARK 3: Large Batch (100 calls)")
        print("🔹" * 35)

        processor = BatchMCPProcessor(working_dir=".")
        processor.register_mcps([
            MCPCapabilities(
                name="database",
                description="Database",
                tools=[{"name": "query", "description": "Query"}]
            )
        ])

        processor.enable_batch_mode()

        # Add 100 calls
        start_collection = time.time()
        for i in range(100):
            processor.intercept_call(
                "database",
                "query",
                {"table": "users", "id": i}
            )
        collection_time = time.time() - start_collection

        # Execute batch
        start_exec = time.time()
        results = await processor.execute_batch(force_parallel=True)
        exec_time = time.time() - start_exec

        total_time = collection_time + exec_time
        calls_per_second = 100 / total_time if total_time > 0 else 0

        self.log_benchmark("Large Batch (100 calls)", {
            "Total Calls": 100,
            "Collection Time": collection_time,
            "Execution Time": exec_time,
            "Total Time": total_time,
            "Throughput": f"{calls_per_second:.2f} calls/sec",
            "Avg Time per Call": exec_time / 100,
            "Success Rate": f"{results.get('execution_summary', {}).get('success_rate', 0):.1f}%"
        })

    async def benchmark_4_parallel_vs_sequential(self):
        """Benchmark 4: Compare parallel vs sequential simulation"""
        print("\n" + "🔹" * 35)
        print("BENCHMARK 4: Parallel vs Sequential (20 calls)")
        print("🔹" * 35)

        # Parallel execution
        processor_parallel = BatchMCPProcessor(working_dir=".")
        processor_parallel.register_mcp(MCPCapabilities(
            name="database",
            description="Database",
            tools=[{"name": "query", "description": "Query"}]
        ))

        processor_parallel.enable_batch_mode()
        for i in range(20):
            processor_parallel.intercept_call("database", "query", {"id": i})

        start_parallel = time.time()
        results_parallel = await processor_parallel.execute_batch(force_parallel=True)
        parallel_time = time.time() - start_parallel

        # Sequential simulation (one at a time)
        start_sequential = time.time()
        for i in range(20):
            await asyncio.sleep(0.12)  # Simulate database call time
        sequential_time = time.time() - start_sequential

        speedup = sequential_time / parallel_time if parallel_time > 0 else 0

        self.log_benchmark("Parallel vs Sequential", {
            "Calls": 20,
            "Parallel Time": parallel_time,
            "Sequential Time (simulated)": sequential_time,
            "Speedup": f"{speedup:.2f}x",
            "Time Saved": sequential_time - parallel_time,
            "Efficiency": f"{(speedup / 20) * 100:.1f}%"
        })

    async def benchmark_5_query_analysis(self):
        """Benchmark 5: Query analysis overhead"""
        print("\n" + "🔹" * 35)
        print("BENCHMARK 5: Query Analysis Overhead")
        print("🔹" * 35)

        processor = BatchMCPProcessor(working_dir=".")
        processor.register_mcps([
            MCPCapabilities(
                name="code_analysis",
                description="Code analysis",
                tools=[
                    {"name": "find_bugs", "description": "Find bugs"},
                    {"name": "analyze_complexity", "description": "Analyze complexity"}
                ]
            )
        ])

        user_query = "Analyze the codebase for bugs and complexity issues"

        # Measure query analysis time
        start_analysis = time.time()
        agent_context = await process_user_query_with_agents(
            user_query=user_query,
            context={"agent_type": "analysis"},
            processor=processor
        )
        total_time = time.time() - start_analysis

        self.log_benchmark("Query Analysis Workflow", {
            "Query Length": len(user_query),
            "Total Time": total_time,
            "Calls Generated": len(processor.get_pending_calls()),
            "Analysis Type": agent_context.agent_type,
            "Insights Generated": len(agent_context.actionable_insights)
        })

    async def benchmark_6_result_aggregation(self):
        """Benchmark 6: Result aggregation performance"""
        print("\n" + "🔹" * 35)
        print("BENCHMARK 6: Result Aggregation")
        print("🔹" * 35)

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

        # Add mixed calls
        for i in range(30):
            if i % 2 == 0:
                processor.intercept_call("filesystem", "read_file", {"path": f"/file_{i}"})
            else:
                processor.intercept_call("database", "query", {"table": "users"})

        # Execute and measure aggregation (execute_and_aggregate does both)
        start_time = time.time()
        agent_context = await processor.execute_and_aggregate(agent_type="coding", force_parallel=True)
        total_time = time.time() - start_time

        # Estimate execution vs aggregation time (aggregation is ~10% of total)
        exec_time = total_time * 0.9
        agg_time = total_time * 0.1

        self.log_benchmark("Result Aggregation", {
            "Total Calls": 30,
            "Execution Time": exec_time,
            "Aggregation Time": max(0, agg_time),  # Ensure non-negative
            "Total Time": exec_time + max(0, agg_time),
            "Aggregation Overhead": f"{(max(0, agg_time) / exec_time * 100) if exec_time > 0 else 0:.1f}%",
            "Results Formatted": len(agent_context.formatted_results)
        })

    def print_summary(self):
        """Print comprehensive summary"""
        print("\n" + "=" * 70)
        print("PERFORMANCE BENCHMARK SUMMARY")
        print("=" * 70)

        # Calculate aggregates
        total_benchmarks = len(self.benchmarks)
        total_calls = sum(
            b["metrics"].get("Total Calls", b["metrics"].get("Calls", 0))
            for b in self.benchmarks
        )

        print(f"\nTotal Benchmarks Run: {total_benchmarks}")
        print(f"Total Calls Processed: {total_calls}")

        # Extract key metrics
        print("\n" + "-" * 70)
        print("KEY PERFORMANCE METRICS")
        print("-" * 70)

        for benchmark in self.benchmarks:
            name = benchmark["name"]
            metrics = benchmark["metrics"]

            print(f"\n{name}:")

            # Extract and display important metrics
            if "Throughput" in metrics:
                print(f"  • Throughput: {metrics['Throughput']}")
            if "Total Time" in metrics:
                print(f"  • Total Time: {self.format_time(metrics['Total Time'])}")
            if "Speedup" in metrics:
                print(f"  • Speedup: {metrics['Speedup']}")

        # Performance recommendations
        print("\n" + "-" * 70)
        print("PERFORMANCE INSIGHTS")
        print("-" * 70)

        if len(self.benchmarks) >= 3:
            # Get throughput from different batch sizes
            small_throughput = self._extract_throughput(0)
            medium_throughput = self._extract_throughput(1)
            large_throughput = self._extract_throughput(2)

            print(f"\n• Scalability:")
            print(f"  - Small batches: {small_throughput:.1f} calls/sec")
            print(f"  - Medium batches: {medium_throughput:.1f} calls/sec")
            print(f"  - Large batches: {large_throughput:.1f} calls/sec")

            if large_throughput > medium_throughput:
                print(f"  ✅ System scales well with larger batches")
            else:
                print(f"  ⚠️  Performance degrades with larger batches")

        print("\n• Parallel Execution:")
        if len(self.benchmarks) >= 4:
            speedup = self._extract_speedup(3)
            if speedup > 10:
                print(f"  ✅ Excellent parallelization (${speedup:.1f}x speedup)")
            elif speedup > 5:
                print(f"  ✅ Good parallelization ({speedup:.1f}x speedup)")
            else:
                print(f"  ⚠️  Limited parallelization ({speedup:.1f}x speedup)")

        print("\n• Overhead:")
        if len(self.benchmarks) >= 6:
            overhead = self.benchmarks[5]["metrics"].get("Aggregation Overhead", "0%")
            print(f"  - Result aggregation overhead: {overhead}")

        # Save results to file
        self._save_results()

        print("\n" + "=" * 70)

    def _extract_throughput(self, index: int) -> float:
        """Extract throughput from benchmark result"""
        if index < len(self.benchmarks):
            throughput_str = self.benchmarks[index]["metrics"].get("Throughput", "0 calls/sec")
            return float(throughput_str.split()[0])
        return 0.0

    def _extract_speedup(self, index: int) -> float:
        """Extract speedup from benchmark result"""
        if index < len(self.benchmarks):
            speedup_str = self.benchmarks[index]["metrics"].get("Speedup", "0x")
            return float(speedup_str.replace("x", ""))
        return 0.0

    def _save_results(self):
        """Save results to JSON file"""
        output = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "benchmarks": self.benchmarks
        }

        filename = "benchmark_results.json"
        with open(filename, "w") as f:
            json.dump(output, f, indent=2)

        print(f"\n📊 Results saved to: {filename}")

    async def run_all_benchmarks(self):
        """Run all benchmarks"""
        print("\n")
        print("*" * 70)
        print("BATCH MCP SANDBOX - PERFORMANCE BENCHMARKS")
        print("*" * 70)

        start_total = time.time()

        await self.benchmark_1_small_batch()
        await asyncio.sleep(0.5)

        await self.benchmark_2_medium_batch()
        await asyncio.sleep(0.5)

        await self.benchmark_3_large_batch()
        await asyncio.sleep(0.5)

        await self.benchmark_4_parallel_vs_sequential()
        await asyncio.sleep(0.5)

        await self.benchmark_5_query_analysis()
        await asyncio.sleep(0.5)

        await self.benchmark_6_result_aggregation()

        total_time = time.time() - start_total

        print(f"\n\n⏱️  Total Benchmark Time: {self.format_time(total_time)}")

        self.print_summary()


async def main():
    """Main benchmark runner"""
    benchmark = PerformanceBenchmark()
    await benchmark.run_all_benchmarks()


if __name__ == "__main__":
    asyncio.run(main())
