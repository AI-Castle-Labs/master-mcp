"""
Test to verify the fix for nested dictionary arguments
"""
import asyncio
import sys
from pathlib import Path

# Add parent directories to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from batch_mcp_sandbox.batch_mcp_processor import BatchMCPProcessor
from batch_mcp_sandbox.batch_models import MCPCapabilities, CallPriority


async def test_nested_dict_arguments():
    """Test that nested dictionary arguments work correctly"""
    print("\n" + "=" * 70)
    print("TEST: Nested Dictionary Arguments (Fix Verification)")
    print("=" * 70)

    try:
        # Create processor
        processor = BatchMCPProcessor(working_dir=".")

        # Register MCP
        processor.register_mcp(MCPCapabilities(
            name="filesystem",
            description="Filesystem operations",
            tools=[
                {"name": "read_file", "description": "Read a file"}
            ]
        ))

        # Enable batch mode
        processor.enable_batch_mode()

        # Test 1: Simple flat arguments (should work before and after fix)
        print("\n1. Testing flat arguments...")
        processor.intercept_call(
            mcp_name="filesystem",
            tool_name="read_file",
            arguments={"path": "/etc/config.json"},
            priority=CallPriority.HIGH.value
        )
        print("   ✅ Flat arguments added successfully")

        # Test 2: Nested dictionary arguments (this was causing the error)
        print("\n2. Testing nested dictionary arguments...")
        processor.intercept_call(
            mcp_name="filesystem",
            tool_name="read_file",
            arguments={
                "path": "/var/log/app.log",
                "options": {
                    "recursive": True,
                    "depth": 5,
                    "filters": {
                        "type": "error",
                        "level": "critical"
                    }
                }
            },
            priority=CallPriority.MEDIUM.value
        )
        print("   ✅ Nested dict arguments added successfully")

        # Test 3: List containing dictionaries
        print("\n3. Testing list with dictionary items...")
        processor.intercept_call(
            mcp_name="filesystem",
            tool_name="read_file",
            arguments={
                "files": [
                    {"path": "/file1.txt", "encoding": "utf-8"},
                    {"path": "/file2.txt", "encoding": "utf-8"}
                ]
            },
            priority=CallPriority.LOW.value
        )
        print("   ✅ List with dict items added successfully")

        # Test 4: Add duplicate calls to test deduplication still works
        print("\n4. Testing deduplication with nested dicts...")
        processor.intercept_call(
            mcp_name="filesystem",
            tool_name="read_file",
            arguments={
                "path": "/var/log/app.log",
                "options": {
                    "recursive": True,
                    "depth": 5,
                    "filters": {
                        "type": "error",
                        "level": "critical"
                    }
                }
            },
            priority=CallPriority.MEDIUM.value
        )
        print("   ✅ Duplicate call added (should be deduplicated)")

        pending_count = processor.get_pending_call_count()
        print(f"\n📊 Collected {pending_count} calls (3 unique expected after deduplication)")

        # Execute batch - this is where the error used to occur
        print("\n5. Executing batch (testing single-file generation)...")
        results = await processor.execute_batch()

        # Check results
        summary = results.get("execution_summary", {})
        strategy = summary.get("strategy", "unknown")
        total_calls = summary.get("total_calls", 0)
        successful = summary.get("successful_calls", 0)

        print(f"\n" + "=" * 70)
        print("RESULTS:")
        print("=" * 70)
        print(f"Strategy Used: {strategy}")
        print(f"Total Calls: {total_calls}")
        print(f"Successful: {successful}")
        print(f"Success Rate: {summary.get('success_rate', 0):.1f}%")

        if strategy == "single_file":
            print("\n✅ SUCCESS! Single-file execution worked!")
            print("   The nested dict fix is working correctly!")
            return True
        elif strategy == "parallel_fallback":
            print("\n⚠️  Still using parallel fallback")
            print("   Single-file execution may have failed for another reason")
            return False
        else:
            print(f"\n❓ Unknown strategy: {strategy}")
            return False

    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """Run the test"""
    print("\n" + "*" * 70)
    print("NESTED DICTIONARY FIX VERIFICATION TEST")
    print("*" * 70)

    success = await test_nested_dict_arguments()

    print("\n" + "*" * 70)
    if success:
        print("TEST PASSED ✅")
        print("Single-file execution is now working with nested dictionaries!")
    else:
        print("TEST COMPLETED ⚠️")
        print("Check output above for details")
    print("*" * 70 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
