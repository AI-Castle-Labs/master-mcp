"""
SingleFileGenerator - Generates single Python scripts for batch MCP execution (PRIMARY)
"""
import json
from datetime import datetime
from typing import Dict, Any
from .batch_models import ExecutionPlan, PlannedCall, ExecutionGroup


class SingleFileGenerator:
    """
    Generates a single Python script containing all MCP tool calls
    This is the PRIMARY execution strategy
    """

    def __init__(self, mcp_config: Dict[str, Any] = None):
        self.mcp_config = mcp_config or {}

    def generate_single_script(
        self,
        execution_plan: ExecutionPlan,
        output_path: str = None
    ) -> str:
        """Generate one Python script with all tool calls"""

        timestamp = datetime.now().isoformat()
        total_calls = len(execution_plan.planned_calls)

        # Generate the complete script
        script_content = self._generate_script_template(
            timestamp=timestamp,
            total_calls=total_calls,
            execution_plan=execution_plan
        )

        # Optionally write to file
        if output_path:
            with open(output_path, 'w') as f:
                f.write(script_content)

        return script_content

    def _generate_script_template(
        self,
        timestamp: str,
        total_calls: int,
        execution_plan: ExecutionPlan
    ) -> str:
        """Generate the complete script template"""

        # Generate individual components
        client_setup_code = self._generate_client_setup(execution_plan)
        execution_calls_data = self._format_execution_calls(execution_plan)
        execution_groups_data = self._format_execution_groups(execution_plan)

        script_template = f'''#!/usr/bin/env python3
"""
Auto-generated batch MCP execution script
Generated: {timestamp}
Total Calls: {total_calls}
Execution Strategy: {execution_plan.strategy.value}
"""

import asyncio
import json
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

# MCP client placeholder - would import actual MCP client library
class MCPClient:
    """Placeholder MCP client for demonstration"""

    def __init__(self, name: str, config: Dict[str, Any]):
        self.name = name
        self.config = config
        self.connected = False

    async def connect(self):
        """Connect to MCP server"""
        print(f"Connecting to {{self.name}}...")
        await asyncio.sleep(0.1)  # Simulate connection
        self.connected = True
        print(f"✅ {{self.name}} connected")

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]):
        """Call a tool on the MCP server"""
        if not self.connected:
            raise RuntimeError(f"{{self.name}} is not connected")

        print(f"  Calling {{self.name}}.{{tool_name}}({{list(arguments.keys())}})")
        await asyncio.sleep(0.1)  # Simulate tool execution

        # Return simulated result
        return {{
            "status": "success",
            "tool": tool_name,
            "mcp": self.name,
            "result": f"Executed {{tool_name}} successfully",
            "timestamp": datetime.now().isoformat()
        }}

    async def disconnect(self):
        """Disconnect from MCP server"""
        self.connected = False


class BatchExecutor:
    """Main batch execution engine"""

    def __init__(self):
        self.mcp_clients: Dict[str, MCPClient] = {{}}
        self.results: Dict[str, Any] = {{}}
        self.start_time = datetime.now()

        # Execution data embedded in script
        self.execution_calls = {execution_calls_data}

        self.execution_groups = {execution_groups_data}

    async def setup_clients(self):
        """Setup all MCP clients"""
        {client_setup_code}

    async def execute_all_calls(self):
        """Execute all tool calls in optimized order"""
        total_groups = len(self.execution_groups)
        print(f"\\nStarting batch execution: {{len(self.execution_calls)}} calls in {{total_groups}} groups")
        print(f"{'-' * 60}")

        # Execute calls in dependency order
        for group_idx, call_group in enumerate(self.execution_groups, 1):
            group_id = call_group["group_id"]
            parallel = call_group["parallel"]
            call_ids = call_group["calls"]

            print(f"\\nGroup {{group_idx}}/{{total_groups}}: {{group_id}} ({{'parallel' if parallel else 'sequential'}}) - {{len(call_ids)}} calls")

            # Get call objects for this group
            group_calls = [c for c in self.execution_calls if c["call_id"] in call_ids]

            if parallel:
                # Execute parallel calls
                await self._execute_parallel_group(group_calls)
            else:
                # Execute sequential calls
                await self._execute_sequential_group(group_calls)

        duration = datetime.now() - self.start_time
        print(f"\\n{'-' * 60}")
        print(f"Completed execution in {{duration}}")

    async def _execute_parallel_group(self, calls: List[Dict[str, Any]]):
        """Execute multiple calls in parallel"""
        tasks = []
        for call in calls:
            task = self._execute_single_call(call)
            tasks.append(task)

        # Execute all tasks concurrently
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Store results
        for i, call in enumerate(calls):
            call_id = call["call_id"]
            is_exception = isinstance(results[i], Exception)

            self.results[call_id] = {{
                "success": not is_exception,
                "result": str(results[i]) if is_exception else results[i],
                "error": str(results[i]) if is_exception else None,
                "call": call,
                "timestamp": datetime.now().isoformat()
            }}

    async def _execute_sequential_group(self, calls: List[Dict[str, Any]]):
        """Execute calls sequentially"""
        for call in calls:
            try:
                result = await self._execute_single_call(call)
                call_id = call["call_id"]

                self.results[call_id] = {{
                    "success": True,
                    "result": result,
                    "error": None,
                    "call": call,
                    "timestamp": datetime.now().isoformat()
                }}
            except Exception as e:
                call_id = call["call_id"]
                self.results[call_id] = {{
                    "success": False,
                    "result": None,
                    "error": str(e),
                    "call": call,
                    "timestamp": datetime.now().isoformat()
                }}

    async def _execute_single_call(self, call: Dict[str, Any]):
        """Execute individual MCP tool call"""
        mcp_name = call["mcp_name"]
        tool_name = call["tool_name"]
        arguments = call["arguments"]

        if mcp_name not in self.mcp_clients:
            raise Exception(f"MCP client '{{mcp_name}}' not available")

        client = self.mcp_clients[mcp_name]
        return await client.call_tool(tool_name, arguments)

    def save_results(self, output_file: str = "batch_results.json"):
        """Save all results to file"""
        successful = sum(1 for r in self.results.values() if r["success"])
        failed = sum(1 for r in self.results.values() if not r["success"])

        output = {{
            "execution_summary": {{
                "total_calls": len(self.results),
                "successful_calls": successful,
                "failed_calls": failed,
                "success_rate": (successful / len(self.results) * 100) if self.results else 0,
                "execution_time": str(datetime.now() - self.start_time),
                "timestamp": datetime.now().isoformat(),
                "strategy": "single_file"
            }},
            "detailed_results": self.results
        }}

        with open(output_file, "w") as f:
            json.dump(output, f, indent=2)

        print(f"\\n{'-' * 60}")
        print(f"Results saved to {{output_file}}")
        print(f"  Total: {{len(self.results)}} calls")
        print(f"  ✅ Success: {{successful}}")
        print(f"  ❌ Failed: {{failed}}")

        return output

    async def cleanup(self):
        """Cleanup MCP connections"""
        for client in self.mcp_clients.values():
            await client.disconnect()


async def main():
    """Main execution function"""
    try:
        executor = BatchExecutor()

        # Setup MCP clients
        print("=" * 60)
        print("BATCH MCP EXECUTION")
        print("=" * 60)
        await executor.setup_clients()

        # Execute all calls
        await executor.execute_all_calls()

        # Save results
        results = executor.save_results()

        # Cleanup
        await executor.cleanup()

        return results

    except Exception as e:
        print(f"\\n❌ Batch execution failed: {{e}}")
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
'''

        return script_template

    def _generate_client_setup(self, execution_plan: ExecutionPlan) -> str:
        """Generate MCP client setup code"""
        setup_code = []
        unique_mcps = set(call.mcp_name for call in execution_plan.planned_calls)

        for mcp_name in sorted(unique_mcps):
            config_json = json.dumps(self.mcp_config.get(mcp_name, {}))
            setup_code.append(f'''
        # Setup {mcp_name} client
        try:
            config = {config_json}
            self.mcp_clients["{mcp_name}"] = MCPClient("{mcp_name}", config)
            await self.mcp_clients["{mcp_name}"].connect()
        except Exception as e:
            print(f"❌ Failed to setup {mcp_name}: {{e}}")
            raise''')

        return '\n'.join(setup_code) if setup_code else '        pass  # No MCP clients to setup'

    def _format_execution_calls(self, execution_plan: ExecutionPlan) -> str:
        """Format all execution calls as data structures"""
        calls_data = []

        for call in execution_plan.planned_calls:
            call_dict = {
                "call_id": call.call_id,
                "mcp_name": call.mcp_name,
                "tool_name": call.tool_name,
                "arguments": call.arguments,
                "priority": call.priority,
                "dependencies": call.dependencies,
                "execution_group": call.execution_group
            }
            calls_data.append(call_dict)

        # Convert JSON to Python-compatible format (true -> True, false -> False, null -> None)
        json_str = json.dumps(calls_data, indent=12)
        python_str = json_str.replace('true', 'True').replace('false', 'False').replace('null', 'None')
        return python_str

    def _format_execution_groups(self, execution_plan: ExecutionPlan) -> str:
        """Format execution groups for the script"""
        groups_data = []

        for group in execution_plan.execution_groups:
            # Get calls in this group
            call_ids = [
                call.call_id
                for call in execution_plan.planned_calls
                if call.execution_group == group.group_id
            ]

            group_dict = {
                "group_id": group.group_id,
                "parallel": group.parallel_capable,
                "calls": call_ids,
                "estimated_duration": group.estimated_duration
            }
            groups_data.append(group_dict)

        # Convert JSON to Python-compatible format (true -> True, false -> False, null -> None)
        json_str = json.dumps(groups_data, indent=12)
        python_str = json_str.replace('true', 'True').replace('false', 'False').replace('null', 'None')
        return python_str
