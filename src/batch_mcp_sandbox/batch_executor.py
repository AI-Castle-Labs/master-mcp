"""
Batch execution system with single-file primary and parallel fallback
"""
import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List
from .batch_models import ExecutionPlan, BatchResults, CallResult, ExecutionStrategy
from .single_file_generator import SingleFileGenerator


class SingleFileExecutor:
    """
    Executes the generated single script file (PRIMARY execution method)
    """

    def __init__(self, working_dir: str = None):
        self.working_dir = working_dir or os.getcwd()

    async def execute_script(
        self,
        script_path: str,
        timeout: int = 300
    ) -> Dict[str, Any]:
        """
        Execute the single batch script

        Args:
            script_path: Path to the generated script
            timeout: Execution timeout in seconds (default 5 minutes)
        """
        try:
            print(f"Executing batch script: {script_path}")
            print(f"Timeout: {timeout}s")

            # Run the script in subprocess
            result = await asyncio.create_subprocess_exec(
                sys.executable, script_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.working_dir
            )

            # Wait for completion with timeout
            try:
                stdout, stderr = await asyncio.wait_for(
                    result.communicate(),
                    timeout=timeout
                )

                stdout_text = stdout.decode('utf-8') if stdout else ""
                stderr_text = stderr.decode('utf-8') if stderr else ""

                # Print output
                if stdout_text:
                    print("Script output:")
                    print(stdout_text)

                if result.returncode == 0:
                    # Load results from generated JSON file
                    results_file = Path(self.working_dir) / "batch_results.json"

                    if results_file.exists():
                        with open(results_file, 'r') as f:
                            return json.load(f)
                    else:
                        return {
                            "error": "Results file not found",
                            "stdout": stdout_text,
                            "stderr": stderr_text
                        }
                else:
                    return {
                        "error": "Script execution failed",
                        "returncode": result.returncode,
                        "stdout": stdout_text,
                        "stderr": stderr_text
                    }

            except asyncio.TimeoutError:
                # Kill the process if it times out
                result.kill()
                await result.wait()
                return {
                    "error": f"Script execution timed out after {timeout}s"
                }

        except Exception as e:
            return {
                "error": f"Execution error: {str(e)}"
            }

    def is_execution_successful(self, results: Dict[str, Any]) -> bool:
        """Check if execution was successful"""
        if "error" in results:
            return False

        summary = results.get("execution_summary", {})
        successful_calls = summary.get("successful_calls", 0)

        return successful_calls > 0


class ParallelExecutor:
    """
    Handles parallel execution as fallback (SECONDARY execution method)
    """

    def __init__(self, max_workers: int = 5):
        self.max_workers = max_workers

    async def execute_parallel(
        self,
        execution_plan: ExecutionPlan
    ) -> Dict[str, Any]:
        """
        Execute batch using parallel multi-process approach
        This is the fallback method when single-file execution fails
        """
        print("=" * 60)
        print("FALLBACK: Parallel Execution Mode")
        print("=" * 60)

        start_time = datetime.now()
        results = {}

        # Execute groups sequentially, but calls within groups in parallel
        for group in execution_plan.execution_groups:
            group_calls = [
                call for call in execution_plan.planned_calls
                if call.execution_group == group.group_id
            ]

            print(f"\nExecuting group: {group.group_id} ({len(group_calls)} calls)")

            if group.parallel_capable:
                # Execute in parallel
                group_results = await self._execute_parallel_group(group_calls)
            else:
                # Execute sequentially
                group_results = await self._execute_sequential_group(group_calls)

            results.update(group_results)

        duration = (datetime.now() - start_time).total_seconds()

        # Format results
        successful = sum(1 for r in results.values() if r["success"])
        failed = len(results) - successful

        return {
            "execution_summary": {
                "total_calls": len(results),
                "successful_calls": successful,
                "failed_calls": failed,
                "success_rate": (successful / len(results) * 100) if results else 0,
                "execution_time": str(datetime.now() - start_time),
                "timestamp": datetime.now().isoformat(),
                "strategy": "parallel_fallback"
            },
            "detailed_results": results
        }

    async def _execute_parallel_group(self, calls: List[Any]) -> Dict[str, Any]:
        """Execute calls in parallel using semaphore for rate limiting"""
        semaphore = asyncio.Semaphore(self.max_workers)
        results = {}

        async def execute_with_semaphore(call):
            async with semaphore:
                return await self._execute_single_call(call)

        # Create tasks
        tasks = [execute_with_semaphore(call) for call in calls]

        # Execute all tasks
        call_results = await asyncio.gather(*tasks, return_exceptions=True)

        # Store results
        for call, result in zip(calls, call_results):
            is_exception = isinstance(result, Exception)
            results[call.call_id] = {
                "success": not is_exception,
                "result": str(result) if is_exception else result,
                "error": str(result) if is_exception else None,
                "call": {
                    "call_id": call.call_id,
                    "mcp_name": call.mcp_name,
                    "tool_name": call.tool_name
                },
                "timestamp": datetime.now().isoformat()
            }

        return results

    async def _execute_sequential_group(self, calls: List[Any]) -> Dict[str, Any]:
        """Execute calls sequentially"""
        results = {}

        for call in calls:
            try:
                result = await self._execute_single_call(call)
                results[call.call_id] = {
                    "success": True,
                    "result": result,
                    "error": None,
                    "call": {
                        "call_id": call.call_id,
                        "mcp_name": call.mcp_name,
                        "tool_name": call.tool_name
                    },
                    "timestamp": datetime.now().isoformat()
                }
            except Exception as e:
                results[call.call_id] = {
                    "success": False,
                    "result": None,
                    "error": str(e),
                    "call": {
                        "call_id": call.call_id,
                        "mcp_name": call.mcp_name,
                        "tool_name": call.tool_name
                    },
                    "timestamp": datetime.now().isoformat()
                }

        return results

    async def _execute_single_call(self, call: Any) -> Any:
        """
        Execute a single MCP call
        This is a placeholder - would integrate with actual MCP client
        """
        # Simulate MCP call
        await asyncio.sleep(0.1)

        return {
            "status": "success",
            "tool": call.tool_name,
            "mcp": call.mcp_name,
            "result": f"Executed {call.tool_name} successfully (parallel)",
            "timestamp": datetime.now().isoformat()
        }


async def execute_batch_with_fallback(
    execution_plan: ExecutionPlan,
    working_dir: str = None,
    force_parallel: bool = False
) -> Dict[str, Any]:
    """
    Execute batch with single-file primary and parallel fallback

    Args:
        execution_plan: The execution plan to execute
        working_dir: Working directory for execution
        force_parallel: Force parallel execution (skip single-file)
    """
    working_dir = working_dir or os.getcwd()

    # Step 2: Fallback to parallel execution if forced or if single-file fails
    if force_parallel:
        print("Forced parallel execution mode")
        parallel_executor = ParallelExecutor()
        return await parallel_executor.execute_parallel(execution_plan)

    # Step 1: Try single-file execution (Primary)
    try:
        print("=" * 60)
        print("PRIMARY: Single-File Execution Mode")
        print("=" * 60)

        generator = SingleFileGenerator()

        # Generate script filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        script_filename = f"batch_execution_{timestamp}.py"
        script_path = os.path.join(working_dir, script_filename)

        # Generate script content
        script_content = generator.generate_single_script(
            execution_plan=execution_plan
        )

        # Write script to file
        with open(script_path, 'w') as f:
            f.write(script_content)

        # Make script executable
        os.chmod(script_path, 0o755)

        print(f"Generated script: {script_path}")

        # Execute script
        executor = SingleFileExecutor(working_dir=working_dir)
        results = await executor.execute_script(script_path)

        # Check if single-file execution succeeded
        if executor.is_execution_successful(results):
            print("\n✅ Single-file execution succeeded")
            return results
        else:
            print(f"\n⚠️  Single-file execution failed: {results.get('error', 'Unknown error')}")

    except Exception as e:
        print(f"\n⚠️  Single-file execution error: {e}")

    # Step 2: Fallback to parallel execution
    print("\n" + "=" * 60)
    print("Falling back to parallel execution...")
    print("=" * 60)

    parallel_executor = ParallelExecutor()
    results = await parallel_executor.execute_parallel(execution_plan)

    return results
