"""
Batch MCP Sandbox Environment

A system for batching, executing, and aggregating MCP tool calls with
intelligent agent-based analysis.

Main Components:
- BatchMCPProcessor: Main orchestrator
- GeneralistAnalysisAgent: Query analysis
- SpecialistExecutionAgent: Execution planning
- SingleFileGenerator: Script generation (primary strategy)
- ParallelExecutor: Fallback execution
- ResultAggregator: Result processing
- AgentInterface: Agent-specific formatting

Example Usage:
    >>> from batch_mcp_sandbox import BatchMCPProcessor
    >>> processor = BatchMCPProcessor()
    >>> # Register MCPs, collect calls, execute...
"""

# Version info
__version__ = "0.1.0"
__author__ = "Master MCP Orchestrator"

# Import main components for easy access
from .batch_mcp_processor import (
    BatchMCPProcessor,
    process_user_query_with_agents,
    coding_agent_with_batch_analysis
)

from .batch_models import (
    MCPCapabilities,
    CallPriority,
    ExecutionStrategy,
    QueryAnalysis,
    ExecutionPlan,
    AgentContext,
    BatchResults,
    AggregatedResults
)

from .agent_system import (
    GeneralistAnalysisAgent,
    SpecialistExecutionAgent
)

from .tool_call_interceptor import (
    ToolCallInterceptor,
    CallOptimizer
)

from .single_file_generator import SingleFileGenerator

from .batch_executor import (
    SingleFileExecutor,
    ParallelExecutor,
    execute_batch_with_fallback
)

from .result_processor import (
    ResultAggregator,
    AgentInterface
)

# Public API
__all__ = [
    # Main processor
    "BatchMCPProcessor",
    "process_user_query_with_agents",
    "coding_agent_with_batch_analysis",

    # Models
    "MCPCapabilities",
    "CallPriority",
    "ExecutionStrategy",
    "QueryAnalysis",
    "ExecutionPlan",
    "AgentContext",
    "BatchResults",
    "AggregatedResults",

    # Agents
    "GeneralistAnalysisAgent",
    "SpecialistExecutionAgent",

    # Interceptor
    "ToolCallInterceptor",
    "CallOptimizer",

    # Generator
    "SingleFileGenerator",

    # Executors
    "SingleFileExecutor",
    "ParallelExecutor",
    "execute_batch_with_fallback",

    # Result processing
    "ResultAggregator",
    "AgentInterface",
]
