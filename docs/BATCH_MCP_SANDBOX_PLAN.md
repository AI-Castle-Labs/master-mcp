# Batch MCP Sandbox Environment Plan

## Overview

Create a sandbox environment that batches MCP tool calls, executes them in parallel, and aggregates results through an agent for efficient processing. This eliminates the need for sequential MCP calls and provides consolidated information to coding agents.

## Architecture

### Core Components

#### 1. `BatchMCPProcessor` Class
- **Purpose**: Collects, batches, and executes MCP tool calls efficiently
- **Key Functions**:
  - Tool call collection and deduplication
  - Single-file batch execution (primary method)
  - Parallel execution fallback (secondary method)
  - Result aggregation and formatting

#### 2. `MCPToolCollector` Class
- **Purpose**: Intelligently identifies and collects required MCP tool calls
- **Features**:
  - Tool dependency analysis
  - Call optimization (merge similar calls)
  - Priority-based scheduling

#### 3. `SingleFileGenerator` Class
- **Purpose**: Generates single Python scripts for batch execution (Primary)
- **Key Functions**:
  - Complete script generation with all MCP calls
  - Atomic execution within single process
  - Simplified deployment and debugging

#### 4. `ParallelExecutor` Class
- **Purpose**: Handles parallel execution as fallback (Secondary)
- **Key Functions**:
  - Multi-process coordination when single-file fails
  - Resource management and load balancing
  - Error recovery and retry logic

#### 5. `AgentResultProcessor` Class
- **Purpose**: Processes aggregated results and provides actionable insights
- **Capabilities**:
  - Result synthesis and correlation
  - Context-aware information extraction
  - Agent-specific formatting

## Implementation Plan

### Phase 1: Tool Call Collection System

#### 1.1 Tool Call Interceptor with Agent Analysis
```python
class ToolCallInterceptor:
    """
    Uses agent-based analysis to intercept and determine required MCP tool calls
    """
    
    def __init__(self, generalist_agent: Agent, specialist_agent: Agent):
        self.generalist_agent = generalist_agent
        self.specialist_agent = specialist_agent
        self.pending_calls: List[PendingToolCall] = []
        self.call_context: Dict[str, Any] = {}
        self.available_mcps: Dict[str, MCPCapabilities] = {}
    
    def set_available_mcps(self, mcp_capabilities: Dict[str, MCPCapabilities]):
        """Update available MCP tools for analysis"""
        self.available_mcps = mcp_capabilities
    
    async def intercept_and_analyze(self, user_query: str, context: Dict[str, Any] = None) -> str:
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
        required_calls = self._extract_tool_calls(analysis_result)
        
        # Step 3: Pass to specialist for detailed execution planning
        execution_plan = await self.specialist_agent.plan_execution(
            required_calls=required_calls,
            query_context=analysis_result,
            available_mcps=self.available_mcps
        )
        
        # Step 4: Collect and store planned calls
        for call in execution_plan.planned_calls:
            call_id = self._generate_call_id()
            self.pending_calls.append(PendingToolCall(
                call_id=call_id,
                mcp_name=call.mcp_name,
                tool_name=call.tool_name,
                arguments=call.arguments,
                priority=call.priority,
                dependencies=call.dependencies,
                timestamp=datetime.now()
            ))
        
        return f"ANALYZED:{len(self.pending_calls)}_CALLS_PLANNED"
    
    def _extract_tool_calls(self, analysis_result: QueryAnalysis) -> List[RequiredToolCall]:
        """Extract tool call requirements from generalist analysis"""
        return analysis_result.required_tool_calls
    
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
```

#### 1.2 Agent-Based Analysis System

##### Generalist Agent
```python
class GeneralistAnalysisAgent:
    """
    Generalist agent that analyzes user queries and determines high-level requirements
    """
    
    def __init__(self, model_client: Any):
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
    
    async def analyze_query(self, query: str, available_mcps: Dict[str, MCPCapabilities], context: Dict[str, Any]) -> QueryAnalysis:
        """Analyze query and determine required tool calls"""
        
        # Format available MCPs for prompt
        mcp_summary = self._format_mcps_for_prompt(available_mcps)
        
        # Generate analysis prompt
        prompt = self.analysis_prompt_template.format(
            query=query,
            available_mcps=mcp_summary,
            context=json.dumps(context, indent=2)
        )
        
        # Get analysis from model
        analysis_response = await self.model_client.generate(prompt)
        
        # Parse and structure the analysis
        return self._parse_analysis_response(analysis_response)
    
    def _format_mcps_for_prompt(self, mcps: Dict[str, MCPCapabilities]) -> str:
        """Format MCP capabilities for prompt inclusion"""
        formatted = []
        for mcp_name, capabilities in mcps.items():
            formatted.append(f"**{mcp_name}**:")
            for tool in capabilities.tools:
                formatted.append(f"  - {tool.name}: {tool.description}")
        return "\n".join(formatted)
    
    def _parse_analysis_response(self, response: str) -> QueryAnalysis:
        """Parse model response into structured analysis"""
        # Parse the structured response
        return QueryAnalysis(
            intent=self._extract_intent(response),
            required_tool_calls=self._extract_tool_calls(response),
            dependencies=self._extract_dependencies(response),
            priorities=self._extract_priorities(response),
            reasoning=response
        )
```

##### Specialist Agent
```python
class SpecialistExecutionAgent:
    """
    Specialist agent that plans and optimizes MCP tool execution
    """
    
    def __init__(self, model_client: Any):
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
    
    async def plan_execution(self, required_calls: List[RequiredToolCall], query_context: QueryAnalysis, available_mcps: Dict[str, MCPCapabilities]) -> ExecutionPlan:
        """Create detailed execution plan"""
        
        prompt = self.planning_prompt_template.format(
            analysis_result=json.dumps(query_context.__dict__, indent=2),
            available_mcps=json.dumps({k: v.__dict__ for k, v in available_mcps.items()}, indent=2)
        )
        
        planning_response = await self.model_client.generate(prompt)
        
        return self._parse_execution_plan(planning_response, required_calls)
    
    async def optimize_execution(self, pending_calls: List[PendingToolCall], available_mcps: Dict[str, MCPCapabilities]) -> ExecutionPlan:
        """Optimize existing execution plan"""
        
        # Analyze current calls for optimization opportunities
        optimization_prompt = f"""
        Optimize these pending MCP calls for execution:
        
        Pending Calls: {json.dumps([call.__dict__ for call in pending_calls], indent=2)}
        
        Available MCPs: {json.dumps({k: v.__dict__ for k, v in available_mcps.items()}, indent=2)}
        
        Optimize for:
        1. Parallel execution groups
        2. Dependency ordering
        3. Resource efficiency
        4. Error resilience
        """
        
        optimization_response = await self.model_client.generate(optimization_prompt)
        
        return self._parse_optimization_plan(optimization_response, pending_calls)
    
    def _parse_execution_plan(self, response: str, required_calls: List[RequiredToolCall]) -> ExecutionPlan:
        """Parse planning response into execution plan"""
        return ExecutionPlan(
            planned_calls=self._extract_planned_calls(response, required_calls),
            execution_groups=self._extract_execution_groups(response),
            dependencies=self._extract_execution_dependencies(response),
            error_handling=self._extract_error_strategies(response)
        )
```

##### Data Models
```python
@dataclass
class QueryAnalysis:
    intent: str
    required_tool_calls: List[RequiredToolCall]
    dependencies: List[Dependency]
    priorities: Dict[str, int]
    reasoning: str

@dataclass
class RequiredToolCall:
    mcp_name: str
    tool_name: str
    arguments: Dict[str, Any]
    reasoning: str
    priority: int

@dataclass
class ExecutionPlan:
    planned_calls: List[PlannedCall]
    execution_groups: List[ExecutionGroup]
    dependencies: List[ExecutionDependency]
    error_handling: ErrorHandlingStrategy

@dataclass
class PlannedCall:
    call_id: str
    mcp_name: str
    tool_name: str
    arguments: Dict[str, Any]
    priority: int
    dependencies: List[str]
    execution_group: str

@dataclass
class ExecutionGroup:
    group_id: str
    calls: List[str]  # call IDs
    parallel_capable: bool
    estimated_duration: float

@dataclass
class PendingToolCall:
    call_id: str
    mcp_name: str
    tool_name: str
    arguments: Dict[str, Any]
    priority: int
    dependencies: List[str]
    timestamp: datetime
```
#### 1.3 Enhanced Integration Flow

```python
# Updated integration flow with agent-based analysis
async def process_user_query_with_agents(user_query: str, context: Dict[str, Any] = None):
    """
    Complete flow: User Query → Generalist Analysis → Specialist Planning → Batch Execution
    """
    
    # Step 1: Initialize agents
    generalist = GeneralistAnalysisAgent(model_client=get_model_client("generalist"))
    specialist = SpecialistExecutionAgent(model_client=get_model_client("specialist"))
    
    # Step 2: Initialize interceptor with agents
    interceptor = ToolCallInterceptor(generalist, specialist)
    interceptor.set_available_mcps(get_available_mcp_capabilities())
    
    # Step 3: Analyze query and determine required calls
    analysis_result = await interceptor.intercept_and_analyze(user_query, context)
    
    # Step 4: Get optimized execution plan
    execution_plan = await interceptor.get_execution_plan()
    
    # Step 5: Execute batch
    batch_results = await execute_batch_plan(execution_plan)
    
    # Step 6: Process results for agent
    processed_results = await aggregate_and_process_results(batch_results)
    
    return processed_results

# Example usage with coding agent
async def coding_agent_with_batch_analysis(task_description: str):
    """Coding agent that uses batch MCP analysis"""
    
    # Analyze task requirements
    mcp_analysis = await process_user_query_with_agents(
        user_query=task_description,
        context={"agent_type": "coding", "task": "code_analysis"}
    )
    
    # Provide comprehensive context to coding agent
    agent_context = AgentInterface.format_for_coding_agent(mcp_analysis)
    
    # Coding agent works with full MCP context
    result = await coding_agent.execute_with_context(task_description, agent_context)
    
    return result
```

#### 1.4 Call Optimization Engine (Enhanced)
```python
class CallOptimizer:
    """
    Optimizes collected tool calls for efficient execution using agent insights
    """
    
    def optimize_calls(self, calls: List[PendingToolCall], execution_plan: ExecutionPlan) -> OptimizedBatch:
        """Merge, deduplicate, and prioritize calls using agent analysis"""
        # Use specialist's execution groups for optimization
        optimized_groups = self._create_execution_groups(execution_plan)
        
        # Apply agent-suggested optimizations
        merged_calls = self._merge_compatible_calls(calls, execution_plan)
        
        # Optimize based on dependencies
        ordered_calls = self._resolve_dependencies(merged_calls, execution_plan.dependencies)
        
        return OptimizedBatch(
            execution_groups=optimized_groups,
            ordered_calls=ordered_calls,
            estimated_duration=self._estimate_duration(optimized_groups)
        )
    
    def analyze_dependencies(self, calls: List[PendingToolCall]) -> DependencyGraph:
        """Analyze call dependencies for optimal execution order"""
        # Build dependency graph from agent analysis
        return self._build_dependency_graph(calls)
```

### Phase 2: Batch Execution System

#### 2.1 Batch File Generator
```python
class BatchFileGenerator:
    """
    Generates executable batch files for MCP tool calls
    """
    
    def generate_batch_script(self, optimized_calls: OptimizedBatch) -> str:
        """Generate a Python script that executes all calls in parallel"""
        script_template = '''
import asyncio
import json
from concurrent.futures import ThreadPoolExecutor

async def execute_batch_calls():
    """Execute all MCP calls in parallel"""
    
    # MCP clients setup
    mcp_clients = await setup_mcp_clients()
    
    # Parallel execution tasks
    tasks = []
    
    {execution_tasks}
    
    # Execute all tasks concurrently
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Process and format results
    formatted_results = process_results(results)
    
    # Save results to file
    with open("batch_results.json", "w") as f:
        json.dump(formatted_results, f, indent=2)
    
    return formatted_results

if __name__ == "__main__":
    asyncio.run(execute_batch_calls())
'''
        return script_template.format(execution_tasks=self._generate_execution_tasks(optimized_calls))
```

#### 2.2 Parallel Execution Engine
```python
class ParallelExecutionEngine:
    """
    Executes batched MCP calls with optimal parallelization
    """
    
    async def execute_batch(self, batch_file: str) -> BatchResults:
        """Execute the batch file and collect results"""
        # Run batch script in subprocess
        # Monitor execution progress
        # Collect and validate results
        # Handle errors and retries
        pass
    
    def _create_execution_groups(self, calls: List[PendingToolCall]) -> List[ExecutionGroup]:
        """Group calls by MCP and compatibility"""
        # Group by MCP server
        # Respect rate limits and concurrency constraints
        # Handle dependencies between calls
        pass
```

### Phase 3: Agent Integration System

#### 3.1 Result Aggregator
```python
class ResultAggregator:
    """
    Aggregates and processes batch execution results
    """
    
    def aggregate_results(self, raw_results: Dict[str, Any]) -> AggregatedResults:
        """Process and correlate results from batch execution"""
        # Correlate results with original calls
        # Extract key information and insights
        # Identify patterns and relationships
        # Format for agent consumption
        pass
    
    def generate_summary(self, aggregated_results: AggregatedResults) -> str:
        """Generate executive summary for the agent"""
        pass
```

#### 3.2 Agent Interface
```python
class AgentInterface:
    """
    Provides processed results to coding agents in optimal format
    """
    
    def provide_context(self, agent_type: str, results: AggregatedResults) -> AgentContext:
        """Format results specifically for the agent type"""
        if agent_type == "coding":
            return self._format_for_coding_agent(results)
        elif agent_type == "analysis":
            return self._format_for_analysis_agent(results)
        else:
            return self._format_generic(results)
    
    def _format_for_coding_agent(self, results: AggregatedResults) -> AgentContext:
        """Format results for coding agents with focus on code-related information"""
        # Extract code snippets, file contents, analysis results
        # Organize by relevance to coding tasks
        # Include actionable insights and recommendations
        pass
```

## Integration Flow

### 1. Call Collection Phase
```
Agent Request → Tool Call Interceptor → Collect Calls → Optimize Batch
```

### 2. Execution Phase (Primary)
```
Optimized Batch → Generate Single Script → Execute Script → Collect Results
```

### 3. Execution Phase (Fallback)
```
Single Script Fails → Parallel Execution → Multi-Process Coordination → Collect Results
```

### 4. Agent Processing Phase
```
Raw Results → Aggregate & Process → Format for Agent → Provide Context
```

## File Structure

```
src/
├── batch_mcp_processor.py      # Main batch processor
├── tool_call_collector.py      # Call collection and interception
├── call_optimizer.py           # Call optimization and deduplication
├── single_file_generator.py    # Generate single executable script with all calls (Primary)
├── batch_executor.py          # Execute the single script file
├── parallel_executor.py       # Multi-process execution (Fallback)
├── result_aggregator.py        # Result processing and aggregation
└── agent_interface.py          # Agent-specific formatting
```

## Single File Execution Architecture (Primary)

### Core Concept
**Primary Strategy**: Generate **one comprehensive Python script** that contains all MCP tool calls and executes them within a single process.

### Benefits of Single File Approach
- **Simplified Deployment**: One file to execute, no complex coordination
- **Atomic Execution**: All calls succeed or fail together
- **Easier Debugging**: Single execution context and log file
- **Resource Efficiency**: Shared MCP clients and connections
- **Dependency Management**: Clear execution order within one script

### Fallback Strategy
When single-file execution fails (resource limits, timeouts, system constraints), automatically fall back to parallel execution across multiple processes.

## Parallel Execution Architecture (Fallback)

### Core Concept
**Secondary Strategy**: Use multi-process coordination to execute MCP calls in parallel when single-file approach is not feasible.

### Fallback Triggers
- Single script execution timeout
- Memory/resource constraints
- System compatibility issues
- Large batch sizes (>100 calls)
- Complex dependency chains

### Parallel Execution Features
- **Multi-Process Coordination**: Distribute calls across processes
- **Resource Management**: Balance load and respect MCP limits
- **Error Recovery**: Retry failed calls in different processes
- **Scalability**: Handle very large batches efficiently

### Single File Generator
```python
class SingleFileGenerator:
    """
    Generates a single Python script containing all MCP tool calls
    """
    
    def generate_single_script(self, execution_plan: ExecutionPlan) -> str:
        """Generate one Python script with all tool calls"""
        
        script_template = '''#!/usr/bin/env python3
"""
Auto-generated batch MCP execution script
Generated: {timestamp}
Total Calls: {total_calls}
"""

import asyncio
import json
import sys
import traceback
from datetime import datetime
from pathlib import Path

# Add project path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import MCP client infrastructure
from src.mcp_client import MCPClient
from src.batch_mcp_processor import setup_mcp_clients

class BatchExecutor:
    def __init__(self):
        self.mcp_clients = {{}}
        self.results = {{}}
        self.start_time = datetime.now()
    
    async def setup_clients(self):
        """Setup all MCP clients"""
        {client_setup_code}
    
    async def execute_all_calls(self):
        """Execute all tool calls in optimized order"""
        print(f"Starting batch execution of {len(execution_calls)} calls...")
        
        # Execute calls in dependency order
        for call_group in execution_groups:
            if call_group["parallel"]:
                # Execute parallel calls
                await self._execute_parallel_group(call_group["calls"])
            else:
                # Execute sequential calls
                await self._execute_sequential_group(call_group["calls"])
        
        print(f"Completed execution in {{datetime.now() - self.start_time}}")
    
    async def _execute_parallel_group(self, calls):
        """Execute multiple calls in parallel"""
        tasks = []
        for call in calls:
            task = self._execute_single_call(call)
            tasks.append(task)
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Store results
        for i, call in enumerate(calls):
            call_id = call["call_id"]
            self.results[call_id] = {{
                "success": not isinstance(results[i], Exception),
                "result": results[i] if not isinstance(results[i], Exception) else str(results[i]),
                "call": call
            }}
    
    async def _execute_sequential_group(self, calls):
        """Execute calls sequentially"""
        for call in calls:
            result = await self._execute_single_call(call)
            call_id = call["call_id"]
            self.results[call_id] = {{
                "success": True,
                "result": result,
                "call": call
            }}
    
    async def _execute_single_call(self, call):
        """Execute individual MCP tool call"""
        mcp_name = call["mcp_name"]
        tool_name = call["tool_name"]
        arguments = call["arguments"]
        
        if mcp_name not in self.mcp_clients:
            raise Exception(f"MCP client '{{mcp_name}}' not available")
        
        client = self.mcp_clients[mcp_name]
        return await client.call_tool(tool_name, arguments)
    
    def save_results(self):
        """Save all results to file"""
        results_file = "batch_results.json"
        
        output = {{
            "execution_summary": {{
                "total_calls": len(self.results),
                "successful_calls": sum(1 for r in self.results.values() if r["success"]),
                "failed_calls": sum(1 for r in self.results.values() if not r["success"]),
                "execution_time": str(datetime.now() - self.start_time),
                "timestamp": datetime.now().isoformat()
            }},
            "detailed_results": self.results
        }}
        
        with open(results_file, "w") as f:
            json.dump(output, f, indent=2)
        
        print(f"Results saved to {{results_file}}")
        return output

async def main():
    """Main execution function"""
    try:
        executor = BatchExecutor()
        
        # Setup MCP clients
        await executor.setup_clients()
        
        # Execute all calls
        await executor.execute_all_calls()
        
        # Save results
        results = executor.save_results()
        
        return results
        
    except Exception as e:
        print(f"Batch execution failed: {{e}}")
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
'''
        
        return script_template.format(
            timestamp=datetime.now().isoformat(),
            total_calls=len(execution_plan.planned_calls),
            client_setup_code=self._generate_client_setup(execution_plan),
            execution_calls=self._format_execution_calls(execution_plan),
            execution_groups=self._format_execution_groups(execution_plan)
        )
    
    def _generate_client_setup(self, execution_plan: ExecutionPlan) -> str:
        """Generate MCP client setup code"""
        setup_code = []
        unique_mcps = set(call.mcp_name for call in execution_plan.planned_calls)
        
        for mcp_name in unique_mcps:
            setup_code.append(f'''
        # Setup {mcp_name} client
        try:
            self.mcp_clients["{mcp_name}"] = await setup_mcp_client("{mcp_name}")
            print("✅ {mcp_name} client connected")
        except Exception as e:
            print(f"❌ Failed to setup {mcp_name}: {{e}}")
            raise''')
        
        return '\n'.join(setup_code)
    
    def _format_execution_calls(self, execution_plan: ExecutionPlan) -> str:
        """Format all execution calls as data structures"""
        calls_data = []
        for call in execution_plan.planned_calls:
            calls_data.append(f'''{{
                "call_id": "{call.call_id}",
                "mcp_name": "{call.mcp_name}",
                "tool_name": "{call.tool_name}",
                "arguments": {json.dumps(call.arguments)},
                "priority": {call.priority},
                "dependencies": {json.dumps(call.dependencies)}
            }}''')
        
        return '[\n' + ',\n'.join(calls_data) + '\n]'
    
    def _format_execution_groups(self, execution_plan: ExecutionPlan) -> str:
        """Format execution groups for the script"""
        groups_data = []
        for group in execution_plan.execution_groups:
            calls_in_group = [call for call in execution_plan.planned_calls if call.execution_group == group.group_id]
            
            group_data = f'''{{
                "group_id": "{group.group_id}",
                "parallel": {str(group.parallel_capable).lower()},
                "calls": {json.dumps([call.call_id for call in calls_in_group])}
            }}'''
            groups_data.append(group_data)
        
        return '[\n' + ',\n'.join(groups_data) + '\n]'

### Batch Executor
```python
class SingleFileExecutor:
    """
    Executes the generated single script file
    """
    
    async def execute_script(self, script_path: str) -> Dict[str, Any]:
        """Execute the single batch script"""
        try:
            # Run the script in subprocess
            result = subprocess.run(
                [sys.executable, script_path],
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )
            
            if result.returncode == 0:
                # Load results from generated JSON file
                results_file = Path(script_path).parent / "batch_results.json"
                if results_file.exists():
                    with open(results_file, 'r') as f:
                        return json.load(f)
                else:
                    return {"error": "Results file not found", "stdout": result.stdout}
            else:
                return {
                    "error": "Script execution failed",
                    "returncode": result.returncode,
                    "stdout": result.stdout,
                    "stderr": result.stderr
                }
                
        except subprocess.TimeoutExpired:
            return {"error": "Script execution timed out"}
        except Exception as e:
            return {"error": f"Execution error: {str(e)}"}

### Updated Integration Flow with Fallback
```python
async def execute_batch_with_fallback(execution_plan: ExecutionPlan) -> Dict[str, Any]:
    """
    Execute batch with single-file primary and parallel fallback
    """
    
    # Step 1: Try single-file execution (Primary)
    try:
        generator = SingleFileGenerator()
        script_content = generator.generate_single_script(execution_plan)
        
        script_path = f"batch_execution_{datetime.now().strftime('%Y%m%d_%H%M%S')}.py"
        with open(script_path, 'w') as f:
            f.write(script_content)
        
        os.chmod(script_path, 0o755)
        
        executor = SingleFileExecutor()
        results = await executor.execute_script(script_path)
        
        # Check if single-file execution succeeded
        if not results.get("error") and results.get("execution_summary", {}).get("successful_calls", 0) > 0:
            return results
            
    except Exception as e:
        print(f"Single-file execution failed: {e}")
    
    # Step 2: Fallback to parallel execution
    print("Falling back to parallel execution...")
    parallel_executor = ParallelExecutor()
    results = await parallel_executor.execute_parallel(execution_plan)
    
    return results
```

## Key Features

### 1. Single File Execution
- **All-in-One Script**: Complete batch execution in one Python file
- **Atomic Operations**: All calls succeed or fail together
- **Simplified Coordination**: No complex multi-process management
- **Shared Resources**: MCP clients and connections reused across calls

### 2. Intelligent Call Collection
- **Automatic Detection**: Intercept calls without code modification
- **Context Awareness**: Understand call context and dependencies
- **Deduplication**: Avoid redundant calls to same tools
- **Optimization**: Merge compatible calls for efficiency

### 3. Agent-Based Analysis
- **Generalist Agent**: Analyzes queries and determines high-level requirements
- **Specialist Agent**: Plans and optimizes execution strategies
- **Intelligent Routing**: Routes queries to appropriate MCPs based on analysis
- **Context Preservation**: Maintains full context for agent understanding

### 4. Efficient Parallel Execution (Within Single File)
- **Concurrent Processing**: Execute multiple MCP calls simultaneously using asyncio
- **Resource Management**: Shared MCP clients with connection pooling
- **Error Handling**: Robust error recovery and retry logic within script
- **Progress Monitoring**: Real-time execution status and logging

### 5. Smart Result Processing
- **Result Correlation**: Match results with original requests
- **Information Extraction**: Pull relevant insights from raw data
- **Agent Optimization**: Format results specifically for agent needs
- **Context Preservation**: Maintain full context for agent understanding

### 6. Fallback Execution Strategy
- **Automatic Fallback**: Seamless transition from single-file to parallel execution
- **Failure Detection**: Intelligent detection of single-file execution failures
- **Graceful Degradation**: Maintain functionality even when primary method fails
- **Performance Monitoring**: Track execution success rates and trigger fallbacks

## Implementation Details

### Call Interception Strategy
```python
# Example: Monkey patch MCP client for call interception
original_call_tool = MCPClient.call_tool

async def intercepted_call_tool(self, tool_name: str, arguments: Dict[str, Any]):
    if batch_mode_active:
        return interceptor.intercept_call(self.name, tool_name, arguments)
    else:
        return await original_call_tool(self, tool_name, arguments)

MCPClient.call_tool = intercepted_call_tool
```

### Batch Script Template
```python
# Generated batch script structure
async def execute_mcp_call(mcp_name: str, tool_name: str, arguments: Dict[str, Any]):
    """Execute individual MCP call"""
    client = mcp_clients[mcp_name]
    return await client.call_tool(tool_name, arguments)

async def main():
    # Setup MCP clients
    mcp_clients = await setup_clients()
    
    # Create tasks for all calls
    tasks = [
        execute_mcp_call(call.mcp_name, call.tool_name, call.arguments)
        for call in batch_calls
    ]
    
    # Execute all calls concurrently
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Save results
    save_results(results)
```

### Agent Integration Example
```python
# Usage with coding agent
async def coding_agent_with_batch(task_description: str):
    # Enable batch mode
    batch_processor.enable_batch_mode()
    
    # Agent performs analysis (calls intercepted)
    agent_analysis = await coding_agent.analyze(task_description)
    
    # Execute batch and get results
    batch_results = await batch_processor.execute_batch()
    
    # Provide processed results to agent
    context = agent_interface.provide_context("coding", batch_results)
    
    # Agent completes task with full context
    final_result = await coding_agent.complete_task(agent_analysis, context)
    
    return final_result
```

## Benefits

### 1. Performance Improvements
- **Parallel Execution**: Reduce total execution time significantly
- **Reduced Overhead**: Minimize MCP connection overhead
- **Optimized Calls**: Eliminate redundant and inefficient calls

### 2. Enhanced Agent Capabilities
- **Comprehensive Context**: Agents get full picture from all relevant MCPs
- **Better Decision Making**: More complete information for agent decisions
- **Improved Efficiency**: Agents can work with pre-processed, relevant data

### 3. System Benefits
- **Resource Optimization**: Better utilization of MCP server resources
- **Scalability**: Handle larger, more complex agent tasks efficiently
- **Monitoring**: Better visibility into MCP usage and performance

## Implementation Priority

### Phase 1 (High Priority)
1. Tool call interceptor and collection system
2. Basic batch file generation
3. Simple parallel execution
4. Result aggregation framework

### Phase 2 (Medium Priority)
1. Call optimization and deduplication
2. Advanced parallel execution with resource management
3. Agent-specific result formatting
4. Error handling and retry logic

### Phase 3 (Low Priority)
1. Advanced dependency analysis
2. Performance monitoring and metrics
3. Dynamic optimization based on usage patterns
4. Integration with different agent types

## Testing Strategy

### Unit Tests
- Individual component testing
- Call interception accuracy
- Batch script generation
- Result processing correctness

### Integration Tests
- End-to-end batch processing
- Agent integration scenarios
- Error handling and recovery
- Performance under load

### Performance Tests
- Parallel execution efficiency
- Resource utilization optimization
- Scalability with large batches
- Comparison with sequential execution

## Success Metrics

### Performance Metrics
- **Execution Time Reduction**: Target 50-70% reduction vs sequential calls
- **Resource Utilization**: Optimal MCP server usage
- **Throughput**: Increase in agent task completion rate

### Quality Metrics
- **Result Accuracy**: Maintain 100% result accuracy
- **Agent Satisfaction**: Improved agent task completion quality
- **System Reliability**: Maintain or improve system stability

## Conclusion

This batch MCP sandbox environment will significantly improve the efficiency and effectiveness of coding agents by providing comprehensive, pre-processed information from multiple MCP sources. The system maintains compatibility with existing MCP infrastructure while adding powerful optimization and aggregation capabilities.

The phased implementation approach ensures rapid delivery of core functionality while building toward advanced features. The modular design allows for easy testing, maintenance, and future enhancements.
