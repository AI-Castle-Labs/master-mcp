"""
Agent-based analysis system for batch MCP processing
Includes Generalist and Specialist agents
"""
import json
import re
from typing import Any, Dict, List
from .batch_models import (
    QueryAnalysis, RequiredToolCall, ExecutionPlan, PlannedCall,
    ExecutionGroup, Dependency, ErrorHandlingStrategy, PendingToolCall,
    MCPCapabilities, ExecutionStrategy, CallPriority
)


class GeneralistAnalysisAgent:
    """
    Generalist agent that analyzes user queries and determines high-level requirements
    """

    def __init__(self, model_client: Any = None):
        self.model_client = model_client
        self.analysis_prompt_template = """
Analyze this user query and determine what MCP tool calls might be needed:

User Query: {query}

Available MCPs and their tools:
{available_mcps}

Context: {context}

Provide analysis including:
1. Intent classification (coding, analysis, file operations, etc.)
2. Required information types
3. Suggested MCP tools and why
4. Dependencies between operations
5. Priority level for each suggested call

Return as structured analysis with reasoning.
"""

    async def analyze_query(
        self,
        query: str,
        available_mcps: Dict[str, MCPCapabilities],
        context: Dict[str, Any]
    ) -> QueryAnalysis:
        """Analyze query and determine required tool calls"""

        # Format available MCPs for prompt
        mcp_summary = self._format_mcps_for_prompt(available_mcps)

        # For now, use rule-based analysis if no model client
        if not self.model_client:
            return self._rule_based_analysis(query, available_mcps, context)

        # Generate analysis prompt
        prompt = self.analysis_prompt_template.format(
            query=query,
            available_mcps=mcp_summary,
            context=json.dumps(context, indent=2)
        )

        # Get analysis from model
        analysis_response = await self.model_client.generate(prompt)

        # Parse and structure the analysis
        return self._parse_analysis_response(analysis_response, available_mcps)

    def _format_mcps_for_prompt(self, mcps: Dict[str, MCPCapabilities]) -> str:
        """Format MCP capabilities for prompt inclusion"""
        formatted = []
        for mcp_name, capabilities in mcps.items():
            formatted.append(f"**{mcp_name}**:")
            for tool in capabilities.tools:
                tool_name = tool.get('name', 'unknown')
                tool_desc = tool.get('description', 'No description')
                formatted.append(f"  - {tool_name}: {tool_desc}")
        return "\n".join(formatted)

    def _rule_based_analysis(
        self,
        query: str,
        available_mcps: Dict[str, MCPCapabilities],
        context: Dict[str, Any]
    ) -> QueryAnalysis:
        """Simple rule-based analysis when no model is available"""

        query_lower = query.lower()
        required_calls = []
        dependencies = []
        priorities = {}

        # Detect intent from query keywords
        intent = self._detect_intent(query_lower)

        # Match query keywords to available MCP tools
        for mcp_name, capabilities in available_mcps.items():
            for tool in capabilities.tools:
                tool_name = tool.get('name', '')
                tool_desc = tool.get('description', '').lower()

                # Simple keyword matching
                if any(keyword in query_lower for keyword in tool_name.lower().split('_')):
                    required_calls.append(RequiredToolCall(
                        mcp_name=mcp_name,
                        tool_name=tool_name,
                        arguments={},
                        reasoning=f"Query contains keywords matching {tool_name}",
                        priority=CallPriority.MEDIUM.value
                    ))

        return QueryAnalysis(
            intent=intent,
            required_tool_calls=required_calls,
            dependencies=dependencies,
            priorities=priorities,
            reasoning=f"Rule-based analysis detected {len(required_calls)} potential tool calls",
            confidence=0.7
        )

    def _detect_intent(self, query: str) -> str:
        """Detect user intent from query"""
        if any(kw in query for kw in ['file', 'read', 'write', 'search']):
            return "file_operations"
        elif any(kw in query for kw in ['code', 'function', 'class', 'analyze']):
            return "code_analysis"
        elif any(kw in query for kw in ['test', 'run', 'execute']):
            return "execution"
        elif any(kw in query for kw in ['database', 'query', 'data']):
            return "data_operations"
        else:
            return "general"

    def _parse_analysis_response(
        self,
        response: str,
        available_mcps: Dict[str, MCPCapabilities]
    ) -> QueryAnalysis:
        """Parse model response into structured analysis"""
        # This would parse the LLM response
        # For now, return a basic structure
        return QueryAnalysis(
            intent="general",
            required_tool_calls=[],
            dependencies=[],
            priorities={},
            reasoning=response
        )


class SpecialistExecutionAgent:
    """
    Specialist agent that plans and optimizes MCP tool execution
    """

    def __init__(self, model_client: Any = None):
        self.model_client = model_client
        self.planning_prompt_template = """
Based on this query analysis, create an optimized execution plan for MCP tool calls:

Query Analysis: {analysis_result}

Available MCPs: {available_mcps}

Create execution plan including:
1. Optimized call sequence
2. Parallel execution opportunities
3. Dependency resolution
4. Error handling strategies
5. Performance optimizations

Focus on efficiency and reliability.
"""

    async def plan_execution(
        self,
        required_calls: List[RequiredToolCall],
        query_context: QueryAnalysis,
        available_mcps: Dict[str, MCPCapabilities]
    ) -> ExecutionPlan:
        """Create detailed execution plan"""

        if not self.model_client:
            return self._rule_based_planning(required_calls, query_context)

        prompt = self.planning_prompt_template.format(
            analysis_result=json.dumps({
                'intent': query_context.intent,
                'required_calls': len(required_calls),
                'reasoning': query_context.reasoning
            }, indent=2),
            available_mcps=json.dumps({
                k: {'name': v.name, 'tool_count': len(v.tools)}
                for k, v in available_mcps.items()
            }, indent=2)
        )

        planning_response = await self.model_client.generate(prompt)

        return self._parse_execution_plan(planning_response, required_calls)

    async def optimize_execution(
        self,
        pending_calls: List[PendingToolCall],
        available_mcps: Dict[str, MCPCapabilities]
    ) -> ExecutionPlan:
        """Optimize existing execution plan"""

        if not self.model_client:
            return self._rule_based_optimization(pending_calls)

        optimization_prompt = f"""
Optimize these pending MCP calls for execution:

Pending Calls: {json.dumps([{
    'call_id': call.call_id,
    'mcp': call.mcp_name,
    'tool': call.tool_name,
    'priority': call.priority
} for call in pending_calls], indent=2)}

Optimize for:
1. Parallel execution groups
2. Dependency ordering
3. Resource efficiency
4. Error resilience
"""

        optimization_response = await self.model_client.generate(optimization_prompt)

        return self._parse_optimization_plan(optimization_response, pending_calls)

    def _rule_based_planning(
        self,
        required_calls: List[RequiredToolCall],
        query_context: QueryAnalysis
    ) -> ExecutionPlan:
        """Simple rule-based planning"""

        planned_calls = []
        execution_groups = []

        # Convert required calls to planned calls
        for i, req_call in enumerate(required_calls):
            call_id = f"call_{i:03d}"
            planned_calls.append(PlannedCall(
                call_id=call_id,
                mcp_name=req_call.mcp_name,
                tool_name=req_call.tool_name,
                arguments=req_call.arguments,
                priority=req_call.priority,
                dependencies=[],
                execution_group="group_0"
            ))

        # Create single execution group (all parallel)
        if planned_calls:
            execution_groups.append(ExecutionGroup(
                group_id="group_0",
                calls=[call.call_id for call in planned_calls],
                parallel_capable=True,
                estimated_duration=len(planned_calls) * 0.5
            ))

        return ExecutionPlan(
            planned_calls=planned_calls,
            execution_groups=execution_groups,
            dependencies=query_context.dependencies,
            error_handling=ErrorHandlingStrategy(),
            strategy=ExecutionStrategy.SINGLE_FILE
        )

    def _rule_based_optimization(
        self,
        pending_calls: List[PendingToolCall]
    ) -> ExecutionPlan:
        """Optimize pending calls with simple rules"""

        # Group calls by MCP
        mcp_groups = {}
        for call in pending_calls:
            if call.mcp_name not in mcp_groups:
                mcp_groups[call.mcp_name] = []
            mcp_groups[call.mcp_name].append(call)

        planned_calls = []
        execution_groups = []

        # Create execution groups per MCP
        for group_idx, (mcp_name, calls) in enumerate(mcp_groups.items()):
            group_id = f"group_{group_idx}"

            for call in calls:
                planned_calls.append(PlannedCall(
                    call_id=call.call_id,
                    mcp_name=call.mcp_name,
                    tool_name=call.tool_name,
                    arguments=call.arguments,
                    priority=call.priority,
                    dependencies=call.dependencies,
                    execution_group=group_id
                ))

            execution_groups.append(ExecutionGroup(
                group_id=group_id,
                calls=[call.call_id for call in calls],
                parallel_capable=True,
                estimated_duration=len(calls) * 0.5
            ))

        return ExecutionPlan(
            planned_calls=planned_calls,
            execution_groups=execution_groups,
            dependencies=[],
            error_handling=ErrorHandlingStrategy(),
            strategy=ExecutionStrategy.SINGLE_FILE
        )

    def _parse_execution_plan(
        self,
        response: str,
        required_calls: List[RequiredToolCall]
    ) -> ExecutionPlan:
        """Parse planning response into execution plan"""
        # Would parse LLM response
        return self._rule_based_planning(required_calls, QueryAnalysis(
            intent="general",
            required_tool_calls=required_calls,
            dependencies=[],
            priorities={},
            reasoning=response
        ))

    def _parse_optimization_plan(
        self,
        response: str,
        pending_calls: List[PendingToolCall]
    ) -> ExecutionPlan:
        """Parse optimization response"""
        return self._rule_based_optimization(pending_calls)
