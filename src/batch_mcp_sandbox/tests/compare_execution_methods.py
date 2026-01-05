#!/usr/bin/env python3
"""
Direct comparison: Single-File vs Parallel Execution
Tests the same workload with both methods to measure performance difference
"""
import asyncio
import sys
import time
from pathlib import Path

# Add parent directories to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from batch_mcp_sandbox.batch_mcp_processor import BatchMCPProcessor
from batch_mcp_sandbox.batch_models import MCPCapabilities


async def run_comparison():
    """Compare single-file vs parallel execution on identical workload"""

    print("\n" + "=" * 80)
    print("EXECUTION METHOD COMPARISON TEST")
    print("=" * 80)
    print("\nTesting identical workload with both execution methods...")

    # Define test workload sizes
    test_sizes = [5, 25, 50, 100]
    results = {}

    for size in test_sizes:
        print(f"\n{'-' * 80}")
        print(f"TEST BATCH SIZE: {size} calls")
        print(f"{'-' * 80}")

        # Test 1: Single-File Execution (natural mode)
        print(f"\n🔹 Test 1: Single-File Execution ({size} calls)")
        processor_sf = BatchMCPProcessor(working_dir=".")

        # Register MCP
        processor_sf.register_mcp(MCPCapabilities(
            name="filesystem",
            description="Filesystem operations",
            tools=[{"name": "read_file", "description": "Read a file"}]
        ))

        # Enable batch mode and add calls
        processor_sf.enable_batch_mode()
        for i in range(size):
            processor_sf.intercept_call(
                mcp_name="filesystem",
                tool_name="read_file",
                arguments={"path": f"/test/file_{i}.txt"},
                priority=2
            )

        # Execute with single-file (natural mode)
        start_sf = time.time()
        results_sf = await processor_sf.execute_batch(force_parallel=False)
        time_sf = time.time() - start_sf

        summary_sf = results_sf.get("execution_summary", {})
        strategy_sf = summary_sf.get("strategy", "unknown")
        success_sf = summary_sf.get("successful_calls", 0)

        print(f"   Strategy Used: {strategy_sf}")
        print(f"   Time: {time_sf*1000:.2f}ms")
        print(f"   Success: {success_sf}/{size}")
        print(f"   Throughput: {size/time_sf:.2f} calls/sec")

        # Test 2: Parallel Execution (forced)
        print(f"\n🔹 Test 2: Parallel Execution ({size} calls)")
        processor_par = BatchMCPProcessor(working_dir=".")

        # Register MCP
        processor_par.register_mcp(MCPCapabilities(
            name="filesystem",
            description="Filesystem operations",
            tools=[{"name": "read_file", "description": "Read a file"}]
        ))

        # Enable batch mode and add identical calls
        processor_par.enable_batch_mode()
        for i in range(size):
            processor_par.intercept_call(
                mcp_name="filesystem",
                tool_name="read_file",
                arguments={"path": f"/test/file_{i}.txt"},
                priority=2
            )

        # Execute with parallel (forced)
        start_par = time.time()
        results_par = await processor_par.execute_batch(force_parallel=True)
        time_par = time.time() - start_par

        summary_par = results_par.get("execution_summary", {})
        strategy_par = summary_par.get("strategy", "unknown")
        success_par = summary_par.get("successful_calls", 0)

        print(f"   Strategy Used: {strategy_par}")
        print(f"   Time: {time_par*1000:.2f}ms")
        print(f"   Success: {success_par}/{size}")
        print(f"   Throughput: {size/time_par:.2f} calls/sec")

        # Calculate improvement
        improvement = ((time_par - time_sf) / time_par) * 100
        speedup = time_par / time_sf
        throughput_sf = size / time_sf
        throughput_par = size / time_par
        throughput_gain = ((throughput_sf - throughput_par) / throughput_par) * 100

        print(f"\n📊 COMPARISON:")
        print(f"   Time Saved: {(time_par - time_sf)*1000:.2f}ms ({improvement:.1f}% faster)")
        print(f"   Speedup: {speedup:.2f}x")
        print(f"   Throughput Gain: {throughput_gain:.1f}%")

        # Store results
        results[size] = {
            "single_file": {
                "time": time_sf,
                "strategy": strategy_sf,
                "throughput": throughput_sf
            },
            "parallel": {
                "time": time_par,
                "strategy": strategy_par,
                "throughput": throughput_par
            },
            "improvement": improvement,
            "speedup": speedup
        }

    # Print summary
    print("\n" + "=" * 80)
    print("SUMMARY: Single-File vs Parallel Performance")
    print("=" * 80)

    print(f"\n{'Batch Size':<12} {'Single-File':<15} {'Parallel':<15} {'Improvement':<15} {'Speedup':<10}")
    print("-" * 80)

    for size, data in results.items():
        sf_time = data["single_file"]["time"] * 1000
        par_time = data["parallel"]["time"] * 1000
        improvement = data["improvement"]
        speedup = data["speedup"]

        print(f"{size:<12} {sf_time:>10.2f}ms {par_time:>12.2f}ms {improvement:>12.1f}% {speedup:>9.2f}x")

    # Calculate average improvement
    avg_improvement = sum(r["improvement"] for r in results.values()) / len(results)
    avg_speedup = sum(r["speedup"] for r in results.values()) / len(results)

    print("-" * 80)
    print(f"{'AVERAGE':<12} {'':<15} {'':<15} {avg_improvement:>12.1f}% {avg_speedup:>9.2f}x")

    print("\n" + "=" * 80)
    print("KEY FINDINGS:")
    print("=" * 80)

    if avg_improvement > 0:
        print(f"✅ Single-file execution is {avg_improvement:.1f}% faster on average")
        print(f"✅ Single-file provides {avg_speedup:.2f}x speedup")
        print(f"✅ Expected improvement: ~15% (predicted in analysis)")

        if avg_improvement >= 10:
            print("✅ Performance gain CONFIRMED - matches or exceeds expectations!")
        else:
            print("⚠️  Performance gain is lower than expected (15%)")
    else:
        print(f"❌ Single-file is slower by {abs(avg_improvement):.1f}%")
        print("❌ Unexpected result - investigation needed")

    print("\n" + "=" * 80 + "\n")

    return results


async def main():
    """Run the comparison test"""
    try:
        results = await run_comparison()
        return results
    except Exception as e:
        print(f"\n❌ Comparison test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
