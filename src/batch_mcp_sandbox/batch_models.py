"""
Data models for the Batch MCP Sandbox Environment
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional
from enum import Enum


class ExecutionStrategy(Enum):
    """Execution strategy for batch processing"""
    SINGLE_FILE = "single_file"  # Primary strategy
    PARALLEL = "parallel"  # Fallback strategy


class CallPriority(Enum):
    """Priority levels for tool calls"""
    CRITICAL = 1
    HIGH = 2
    MEDIUM = 3
    LOW = 4


@dataclass
class MCPCapabilities:
    """Capabilities of an MCP server"""
    name: str
    tools: List[Dict[str, Any]]
    description: str
    connection_info: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RequiredToolCall:
    """A required tool call identified by the generalist agent"""
    mcp_name: str
    tool_name: str
    arguments: Dict[str, Any]
    reasoning: str
    priority: int = CallPriority.MEDIUM.value


@dataclass
class Dependency:
    """Dependency between tool calls"""
    source_call_id: str
    target_call_id: str
    dependency_type: str  # "data", "order", "resource"


@dataclass
class QueryAnalysis:
    """Analysis result from the generalist agent"""
    intent: str
    required_tool_calls: List[RequiredToolCall]
    dependencies: List[Dependency]
    priorities: Dict[str, int]
    reasoning: str
    confidence: float = 1.0


@dataclass
class PendingToolCall:
    """A collected tool call pending execution"""
    call_id: str
    mcp_name: str
    tool_name: str
    arguments: Dict[str, Any]
    priority: int
    dependencies: List[str]
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PlannedCall:
    """A planned call from the specialist agent"""
    call_id: str
    mcp_name: str
    tool_name: str
    arguments: Dict[str, Any]
    priority: int
    dependencies: List[str]
    execution_group: str
    estimated_duration: float = 0.0


@dataclass
class ExecutionGroup:
    """Group of calls that can be executed together"""
    group_id: str
    calls: List[str]  # call IDs
    parallel_capable: bool
    estimated_duration: float
    dependencies: List[str] = field(default_factory=list)


@dataclass
class ErrorHandlingStrategy:
    """Strategy for handling errors during execution"""
    retry_count: int = 3
    retry_delay: float = 1.0
    fallback_enabled: bool = True
    fail_fast: bool = False


@dataclass
class ExecutionPlan:
    """Complete execution plan from specialist agent"""
    planned_calls: List[PlannedCall]
    execution_groups: List[ExecutionGroup]
    dependencies: List[Dependency]
    error_handling: ErrorHandlingStrategy
    strategy: ExecutionStrategy = ExecutionStrategy.SINGLE_FILE
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CallResult:
    """Result of a single tool call"""
    call_id: str
    success: bool
    result: Any
    error: Optional[str] = None
    execution_time: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class BatchResults:
    """Results from batch execution"""
    execution_summary: Dict[str, Any]
    detailed_results: Dict[str, CallResult]
    execution_strategy: ExecutionStrategy
    total_duration: float
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class AggregatedResults:
    """Processed and aggregated results"""
    summary: str
    key_findings: List[str]
    results_by_mcp: Dict[str, List[CallResult]]
    correlations: List[Dict[str, Any]]
    recommendations: List[str]
    raw_results: BatchResults = None


@dataclass
class AgentContext:
    """Context formatted for a specific agent type"""
    agent_type: str
    formatted_results: Dict[str, Any]
    summary: str
    actionable_insights: List[str]
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class OptimizedBatch:
    """Optimized batch of tool calls"""
    execution_groups: List[ExecutionGroup]
    ordered_calls: List[PlannedCall]
    estimated_duration: float
    optimization_notes: List[str] = field(default_factory=list)
