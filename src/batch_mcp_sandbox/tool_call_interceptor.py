"""
Tool call interception and collection system with agent-based analysis
"""
import json
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from .agent_system import GeneralistAnalysisAgent, SpecialistExecutionAgent
from .batch_models import (
    PendingToolCall, ExecutionPlan, MCPCapabilities,
    QueryAnalysis, CallPriority
)


class ToolCallInterceptor:
    """
    Uses agent-based analysis to intercept and determine required MCP tool calls
    """

    def __init__(
        self,
        generalist_agent: Optional[GeneralistAnalysisAgent] = None,
        specialist_agent: Optional[SpecialistExecutionAgent] = None
    ):
        self.generalist_agent = generalist_agent or GeneralistAnalysisAgent()
        self.specialist_agent = specialist_agent or SpecialistExecutionAgent()
        self.pending_calls: List[PendingToolCall] = []
        self.call_context: Dict[str, Any] = {}
        self.available_mcps: Dict[str, MCPCapabilities] = {}
        self.batch_mode_active = False

    def set_available_mcps(self, mcp_capabilities: Dict[str, MCPCapabilities]):
        """Update available MCP tools for analysis"""
        self.available_mcps = mcp_capabilities

    def enable_batch_mode(self):
        """Enable batch mode - calls will be collected instead of executed"""
        self.batch_mode_active = True

    def disable_batch_mode(self):
        """Disable batch mode - calls will execute immediately"""
        self.batch_mode_active = False

    async def intercept_and_analyze(
        self,
        user_query: str,
        context: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Generalist agent analyzes query and determines required tool calls
        """
        # Step 1: Generalist analysis of user query
        analysis_result = await self.generalist_agent.analyze_query(
            query=user_query,
            available_mcps=self.available_mcps,
            context=context or {}
        )

        # Step 2: Extract required tool calls from analysis
        required_calls = analysis_result.required_tool_calls

        # Step 3: Pass to specialist for detailed execution planning
        execution_plan = await self.specialist_agent.plan_execution(
            required_calls=required_calls,
            query_context=analysis_result,
            available_mcps=self.available_mcps
        )

        # Step 4: Collect and store planned calls
        for call in execution_plan.planned_calls:
            self.pending_calls.append(PendingToolCall(
                call_id=call.call_id,
                mcp_name=call.mcp_name,
                tool_name=call.tool_name,
                arguments=call.arguments,
                priority=call.priority,
                dependencies=call.dependencies,
                timestamp=datetime.now(),
                metadata={'execution_group': call.execution_group}
            ))

        return f"ANALYZED:{len(self.pending_calls)}_CALLS_PLANNED"

    def intercept_call(
        self,
        mcp_name: str,
        tool_name: str,
        arguments: Dict[str, Any],
        priority: int = CallPriority.MEDIUM.value
    ) -> str:
        """
        Intercept a single MCP tool call and add to pending calls
        Returns a call_id that can be used to track this call
        """
        if not self.batch_mode_active:
            raise RuntimeError("Batch mode is not active. Enable batch mode to intercept calls.")

        call_id = self._generate_call_id()

        self.pending_calls.append(PendingToolCall(
            call_id=call_id,
            mcp_name=mcp_name,
            tool_name=tool_name,
            arguments=arguments,
            priority=priority,
            dependencies=[],
            timestamp=datetime.now()
        ))

        return call_id

    async def get_execution_plan(self) -> ExecutionPlan:
        """Get the final execution plan from specialist agent"""
        if not self.pending_calls:
            raise ValueError("No pending calls to execute")

        # Have specialist optimize the execution plan
        optimized_plan = await self.specialist_agent.optimize_execution(
            pending_calls=self.pending_calls,
            available_mcps=self.available_mcps
        )

        return optimized_plan

    def flush_calls(self) -> List[PendingToolCall]:
        """Return all collected calls and reset"""
        calls = self.pending_calls.copy()
        self.pending_calls.clear()
        return calls

    def get_pending_call_count(self) -> int:
        """Get the number of pending calls"""
        return len(self.pending_calls)

    def clear_pending_calls(self):
        """Clear all pending calls"""
        self.pending_calls.clear()

    def _generate_call_id(self) -> str:
        """Generate unique call ID"""
        return f"call_{uuid.uuid4().hex[:8]}_{int(datetime.now().timestamp() * 1000)}"


class CallOptimizer:
    """
    Optimizes collected tool calls for efficient execution using agent insights
    """

    def optimize_calls(
        self,
        calls: List[PendingToolCall],
        execution_plan: ExecutionPlan
    ) -> ExecutionPlan:
        """Merge, deduplicate, and prioritize calls using agent analysis"""

        # Use specialist's execution groups for optimization
        optimized_groups = execution_plan.execution_groups

        # Apply deduplication
        unique_calls = self._deduplicate_calls(calls)

        # Merge compatible calls
        merged_calls = self._merge_compatible_calls(unique_calls)

        # Update execution plan with optimized calls
        execution_plan.planned_calls = [
            pc for pc in execution_plan.planned_calls
            if pc.call_id in [c.call_id for c in merged_calls]
        ]

        return execution_plan

    def _deduplicate_calls(
        self,
        calls: List[PendingToolCall]
    ) -> List[PendingToolCall]:
        """Remove duplicate calls"""
        seen = set()
        unique_calls = []

        for call in calls:
            # Create a hash based on mcp_name, tool_name, and arguments
            call_hash = (
                call.mcp_name,
                call.tool_name,
                json.dumps(call.arguments, sort_keys=True, default=str)
            )

            if call_hash not in seen:
                seen.add(call_hash)
                unique_calls.append(call)

        return unique_calls

    def _merge_compatible_calls(
        self,
        calls: List[PendingToolCall]
    ) -> List[PendingToolCall]:
        """Merge calls that can be combined for efficiency"""
        # For now, just return calls as-is
        # Could implement logic to merge similar calls with different parameters
        return calls

    def analyze_dependencies(
        self,
        calls: List[PendingToolCall]
    ) -> Dict[str, List[str]]:
        """Analyze call dependencies for optimal execution order"""
        dependency_graph = {}

        for call in calls:
            dependency_graph[call.call_id] = call.dependencies

        return dependency_graph
