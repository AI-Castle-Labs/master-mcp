"""
BatchMCPProcessor - Main orchestrator for batch MCP processing
"""
from typing import Any, Dict, List, Optional
from .agent_system import GeneralistAnalysisAgent, SpecialistExecutionAgent
from .tool_call_interceptor import ToolCallInterceptor, CallOptimizer
from .batch_executor import execute_batch_with_fallback
from .result_processor import ResultAggregator, AgentInterface
from .batch_models import (
    MCPCapabilities, ExecutionPlan, AgentContext, PendingToolCall
)


class BatchMCPProcessor:
    """
    Main batch processor that coordinates all components
    """

    def __init__(
        self,
        mcp_config: Dict[str, Any] = None,
        working_dir: str = None
    ):
        """
        Initialize BatchMCPProcessor

        Args:
            mcp_config: Configuration for MCP servers
            working_dir: Working directory for script execution
        """
        self.mcp_config = mcp_config or {}
        self.working_dir = working_dir

        # Initialize agents
        self.generalist_agent = GeneralistAnalysisAgent()
        self.specialist_agent = SpecialistExecutionAgent()

        # Initialize components
        self.interceptor = ToolCallInterceptor(
            generalist_agent=self.generalist_agent,
            specialist_agent=self.specialist_agent
        )
        self.optimizer = CallOptimizer()
        self.aggregator = ResultAggregator()
        self.agent_interface = AgentInterface(aggregator=self.aggregator)

        # State
        self.available_mcps: Dict[str, MCPCapabilities] = {}
        self.batch_mode_active = False

    def register_mcp(self, mcp_capability: MCPCapabilities):
        """Register an MCP server and its capabilities"""
        self.available_mcps[mcp_capability.name] = mcp_capability
        self.interceptor.set_available_mcps(self.available_mcps)

    def register_mcps(self, mcp_capabilities: List[MCPCapabilities]):
        """Register multiple MCP servers"""
        for capability in mcp_capabilities:
            self.register_mcp(capability)

    def enable_batch_mode(self):
        """Enable batch mode - calls will be collected instead of executed"""
        self.batch_mode_active = True
        self.interceptor.enable_batch_mode()

    def disable_batch_mode(self):
        """Disable batch mode - calls will execute immediately"""
        self.batch_mode_active = False
        self.interceptor.disable_batch_mode()

    async def analyze_query(
        self,
        user_query: str,
        context: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Analyze user query and plan required MCP calls

        Args:
            user_query: The user's query or task description
            context: Additional context for analysis

        Returns:
            Analysis result string
        """
        return await self.interceptor.intercept_and_analyze(
            user_query=user_query,
            context=context
        )

    def intercept_call(
        self,
        mcp_name: str,
        tool_name: str,
        arguments: Dict[str, Any],
        priority: int = 3
    ) -> str:
        """
        Intercept a single MCP tool call

        Args:
            mcp_name: Name of the MCP server
            tool_name: Name of the tool to call
            arguments: Tool arguments
            priority: Call priority (1=highest, 4=lowest)

        Returns:
            Call ID for tracking
        """
        return self.interceptor.intercept_call(
            mcp_name=mcp_name,
            tool_name=tool_name,
            arguments=arguments,
            priority=priority
        )

    async def execute_batch(
        self,
        force_parallel: bool = False
    ) -> Dict[str, Any]:
        """
        Execute all collected calls in batch

        Args:
            force_parallel: Force parallel execution (skip single-file)

        Returns:
            Raw batch execution results
        """
        # Get execution plan
        execution_plan = await self.interceptor.get_execution_plan()

        # Optimize the plan
        optimized_plan = self.optimizer.optimize_calls(
            calls=self.interceptor.pending_calls,
            execution_plan=execution_plan
        )

        # Execute batch with fallback
        results = await execute_batch_with_fallback(
            execution_plan=optimized_plan,
            working_dir=self.working_dir,
            force_parallel=force_parallel
        )

        # Clear pending calls after execution
        self.interceptor.clear_pending_calls()

        return results

    async def execute_and_aggregate(
        self,
        agent_type: str = "coding",
        force_parallel: bool = False
    ) -> AgentContext:
        """
        Execute batch and return aggregated results formatted for agent

        Args:
            agent_type: Type of agent requesting results
            force_parallel: Force parallel execution

        Returns:
            Agent-formatted context
        """
        # Execute batch
        raw_results = await self.execute_batch(force_parallel=force_parallel)

        # Provide formatted context for agent
        agent_context = self.agent_interface.provide_context(
            agent_type=agent_type,
            raw_results=raw_results
        )

        return agent_context

    def get_pending_calls(self) -> List[PendingToolCall]:
        """Get list of pending calls"""
        return self.interceptor.pending_calls

    def get_pending_call_count(self) -> int:
        """Get the number of pending calls"""
        return self.interceptor.get_pending_call_count()

    def clear_pending_calls(self):
        """Clear all pending calls"""
        self.interceptor.clear_pending_calls()


async def process_user_query_with_agents(
    user_query: str,
    context: Optional[Dict[str, Any]] = None,
    processor: Optional[BatchMCPProcessor] = None
) -> AgentContext:
    """
    Complete flow: User Query → Analysis → Planning → Batch Execution → Result Processing

    Args:
        user_query: The user's query or task
        context: Additional context
        processor: BatchMCPProcessor instance (creates new if None)

    Returns:
        Formatted agent context with results
    """
    # Initialize processor if not provided
    if processor is None:
        processor = BatchMCPProcessor()

    # Step 1: Enable batch mode
    processor.enable_batch_mode()

    # Step 2: Analyze query and determine required calls
    analysis_result = await processor.analyze_query(user_query, context)

    print(f"Analysis complete: {analysis_result}")

    # Step 3: Execute batch and get formatted results
    agent_context = await processor.execute_and_aggregate(
        agent_type=context.get("agent_type", "coding") if context else "coding"
    )

    # Step 4: Disable batch mode
    processor.disable_batch_mode()

    return agent_context


async def coding_agent_with_batch_analysis(
    task_description: str,
    processor: Optional[BatchMCPProcessor] = None
) -> AgentContext:
    """
    Coding agent that uses batch MCP analysis

    Args:
        task_description: The coding task to perform
        processor: BatchMCPProcessor instance

    Returns:
        Agent context with all relevant MCP information
    """
    # Analyze task requirements
    mcp_context = await process_user_query_with_agents(
        user_query=task_description,
        context={"agent_type": "coding", "task": "code_analysis"},
        processor=processor
    )

    return mcp_context
