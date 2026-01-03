#!/usr/bin/env python3
"""
Context Efficiency Tracker - Tracks and compares context usage across execution modes.

Compares:
- Standard mode (old: individual specialists per MCP)
- Single specialist mode (new: 5-10 MCPs, one specialist)
- Multi-specialist mode (new: >10 MCPs, multiple specialists)
"""

import json
import logging
from pathlib import Path
from typing import Dict, Optional, List, Any
from datetime import datetime
from dataclasses import dataclass, asdict
import re

logger = logging.getLogger(__name__)


@dataclass
class ContextMetrics:
    """Context usage metrics for a single execution."""
    execution_id: str
    timestamp: str
    mode: str  # "standard", "single_specialist", "multi_specialist"
    query_length: int
    mcp_count: int
    tools_called: int
    agents_used: int
    estimated_input_tokens: int
    estimated_output_tokens: int
    total_tokens: int
    response_length: int
    success: bool
    execution_time_seconds: Optional[float] = None
    
    def calculate_efficiency_metrics(self) -> Dict[str, float]:
        """Calculate efficiency metrics."""
        if self.total_tokens == 0:
            return {
                "tokens_per_mcp": 0,
                "tokens_per_tool": 0,
                "results_per_token": 0,
                "tools_per_token": 0,
                "efficiency_score": 0
            }
        
        return {
            "tokens_per_mcp": self.total_tokens / max(self.mcp_count, 1),
            "tokens_per_tool": self.total_tokens / max(self.tools_called, 1),
            "results_per_token": self.response_length / max(self.total_tokens, 1),
            "tools_per_token": self.tools_called / max(self.total_tokens, 1),
            "efficiency_score": (self.tools_called * self.response_length) / max(self.total_tokens, 1)
        }


class ContextEfficiencyTracker:
    """
    Tracks context efficiency across different execution modes.
    
    Compares:
    - Standard mode (old method)
    - Sandbox tool-based modes (new method)
    """
    
    def __init__(self, stats_file: Optional[Path] = None):
        """
        Initialize context efficiency tracker.
        
        Args:
            stats_file: Path to JSON file for persistence.
                       Defaults to ~/.master-mcp/context_efficiency.json
        """
        if stats_file is None:
            stats_dir = Path.home() / ".master-mcp"
            stats_dir.mkdir(exist_ok=True)
            stats_file = stats_dir / "context_efficiency.json"
        
        self.stats_file = stats_file
        self.stats = self._load_stats()
    
    def _load_stats(self) -> Dict:
        """Load statistics from file."""
        if not self.stats_file.exists():
            return {
                "executions": [],
                "mode_stats": {
                    "direct": [],
                    "standard": [],
                    "single_specialist": [],
                    "multi_specialist": []
                },
                "comparisons": {}
            }
        
        try:
            with open(self.stats_file, 'r') as f:
                stats = json.load(f)
            
            # Ensure structure
            if "executions" not in stats:
                stats["executions"] = []
            if "mode_stats" not in stats:
                stats["mode_stats"] = {
                    "direct": [],
                    "standard": [],
                    "single_specialist": [],
                    "multi_specialist": []
                }
            else:
                # Ensure "direct" mode exists (for backward compatibility)
                if "direct" not in stats["mode_stats"]:
                    stats["mode_stats"]["direct"] = []
            if "comparisons" not in stats:
                stats["comparisons"] = {}
            
            return stats
        except Exception as e:
            logger.error(f"Error loading context efficiency stats: {e}")
            return {
                "executions": [],
                "mode_stats": {
                    "direct": [],
                    "standard": [],
                    "single_specialist": [],
                    "multi_specialist": []
                },
                "comparisons": {}
            }
    
    def _save_stats(self):
        """Save statistics to file."""
        try:
            self.stats_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.stats_file, 'w') as f:
                json.dump(self.stats, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving context efficiency stats: {e}")
    
    def _estimate_tokens(self, text: str) -> int:
        """
        Estimate token count from text.
        
        Rough estimation: 1 token ≈ 4 characters for English text.
        More accurate for code: 1 token ≈ 3-4 characters.
        """
        if not text:
            return 0
        
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Rough estimation: 1 token per 4 characters
        return len(text) // 4
    
    def _estimate_agent_context(
        self,
        mode: str,
        mcp_count: int,
        tools_called: int,
        query: str,
        mcp_context: Optional[str] = None
    ) -> Dict[str, int]:
        """
        Estimate context usage for agent interactions.
        
        Args:
            mode: Execution mode
            mcp_count: Number of MCPs
            tools_called: Number of tools called
            query: User query
            mcp_context: Optional MCP context description
        
        Returns:
            Dictionary with input_tokens, output_tokens estimates
        """
        query_tokens = self._estimate_tokens(query)
        
        # Base agent prompts
        generalist_prompt = self._estimate_tokens(
            "You are a generalist agent that coordinates multiple specialist agents. "
            "You receive findings from specialists, identify patterns, resolve contradictions, "
            "and create unified, comprehensive answers for users."
        )
        
        specialist_prompt = self._estimate_tokens(
            "You are a specialist agent responsible for executing tools on MCP servers. "
            "You analyze queries, select appropriate tools, execute them, and provide insights."
        )
        
        # Mode-specific context
        if mode == "direct":
            # Baseline: No master-mcp, direct MCP calls (Cursor default)
            # Each MCP called independently, no orchestration
            # Full tool descriptions for each MCP, no context sharing
            agents_used = 0  # No agents, direct calls
            # Each MCP has full tool descriptions
            tool_descriptions = tools_called * 200  # ~200 tokens per tool description
            # No agent prompts, just direct tool calls
            input_tokens = (
                query_tokens +
                tool_descriptions
            )
        
        elif mode == "standard":
            # Old method: One specialist per MCP
            # Each specialist has full tool descriptions
            agents_used = mcp_count + 1  # Specialists + generalist
            tool_descriptions = tools_called * 200  # ~200 tokens per tool description
            input_tokens = (
                query_tokens +
                generalist_prompt +
                (specialist_prompt * mcp_count) +
                tool_descriptions
            )
        
        elif mode == "single_specialist":
            # New method: One specialist handles all MCPs
            # MCP context is shared, tools are sandboxed
            agents_used = 2  # Generalist + specialist
            mcp_context_tokens = self._estimate_tokens(mcp_context or "") if mcp_context else 0
            # Sandbox tools have shorter descriptions
            tool_descriptions = tools_called * 100  # ~100 tokens per sandbox tool
            input_tokens = (
                query_tokens +
                generalist_prompt +
                specialist_prompt +
                mcp_context_tokens +
                tool_descriptions
            )
        
        elif mode == "multi_specialist":
            # New method: Multiple specialists, each handling subset
            # Generalist analyzes first, then specialists execute
            num_specialists = (mcp_count + 9) // 10  # Up to 10 MCPs per specialist
            agents_used = num_specialists + 1  # Specialists + generalist
            mcp_context_tokens = self._estimate_tokens(mcp_context or "") if mcp_context else 0
            # Each specialist has subset of tools
            tools_per_specialist = tools_called / max(num_specialists, 1)
            tool_descriptions = tools_per_specialist * 100 * num_specialists
            input_tokens = (
                query_tokens +
                generalist_prompt * 2 +  # Analysis + synthesis
                (specialist_prompt * num_specialists) +
                mcp_context_tokens +
                tool_descriptions
            )
        
        else:
            # Fallback
            agents_used = 2
            input_tokens = query_tokens + generalist_prompt + specialist_prompt
        
        # Estimate output tokens (rough: 50% of input for responses)
        output_tokens = int(input_tokens * 0.5)
        
        return {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "agents_used": agents_used
        }
    
    def track_execution(
        self,
        mode: str,
        query: str,
        mcp_count: int,
        tools_called: int,
        response_length: int,
        success: bool,
        execution_time: Optional[float] = None,
        mcp_context: Optional[str] = None
    ) -> str:
        """
        Track an execution and calculate context metrics.
        
        Args:
            mode: Execution mode ("standard", "single_specialist", "multi_specialist")
            query: User query
            mcp_count: Number of MCPs involved
            tools_called: Number of tools called
            response_length: Length of response in characters
            success: Whether execution was successful
            execution_time: Optional execution time in seconds
            mcp_context: Optional MCP context description
        
        Returns:
            Execution ID
        """
        execution_id = f"{datetime.now().isoformat()}_{mode}_{mcp_count}"
        
        # Estimate context usage
        context_est = self._estimate_agent_context(
            mode=mode,
            mcp_count=mcp_count,
            tools_called=tools_called,
            query=query,
            mcp_context=mcp_context
        )
        
        # Create metrics
        metrics = ContextMetrics(
            execution_id=execution_id,
            timestamp=datetime.now().isoformat(),
            mode=mode,
            query_length=len(query),
            mcp_count=mcp_count,
            tools_called=tools_called,
            agents_used=context_est["agents_used"],
            estimated_input_tokens=context_est["input_tokens"],
            estimated_output_tokens=context_est["output_tokens"],
            total_tokens=context_est["input_tokens"] + context_est["output_tokens"],
            response_length=response_length,
            success=success,
            execution_time_seconds=execution_time
        )
        
        # Store execution
        execution_dict = asdict(metrics)
        self.stats["executions"].append(execution_dict)
        
        # Ensure mode exists in mode_stats
        if mode not in self.stats["mode_stats"]:
            self.stats["mode_stats"][mode] = []
        
        self.stats["mode_stats"][mode].append(execution_dict)
        
        # Keep only last 1000 executions per mode
        for mode_key in self.stats["mode_stats"]:
            if len(self.stats["mode_stats"][mode_key]) > 1000:
                self.stats["mode_stats"][mode_key] = self.stats["mode_stats"][mode_key][-1000:]
        
        # Update comparisons
        self._update_comparisons()
        
        # Save
        self._save_stats()
        
        return execution_id
    
    def _update_comparisons(self):
        """Update comparison statistics between modes."""
        comparisons = {}
        
        for mode in ["direct", "standard", "single_specialist", "multi_specialist"]:
            mode_data = self.stats["mode_stats"].get(mode, [])
            if not mode_data:
                continue
            
            # Calculate averages
            total_tokens = sum(e["total_tokens"] for e in mode_data)
            total_mcps = sum(e["mcp_count"] for e in mode_data)
            total_tools = sum(e["tools_called"] for e in mode_data)
            total_responses = sum(e["response_length"] for e in mode_data)
            total_agents = sum(e["agents_used"] for e in mode_data)
            count = len(mode_data)
            
            if count == 0:
                continue
            
            comparisons[mode] = {
                "execution_count": count,
                "avg_tokens": total_tokens / count,
                "avg_tokens_per_mcp": total_tokens / max(total_mcps, 1),
                "avg_tokens_per_tool": total_tokens / max(total_tools, 1),
                "avg_agents_used": total_agents / count,
                "avg_response_length": total_responses / count,
                "efficiency_score": (total_tools * total_responses) / max(total_tokens, 1),
                "success_rate": sum(1 for e in mode_data if e["success"]) / count
            }
        
        self.stats["comparisons"] = comparisons
    
    def get_comparison(self) -> Dict[str, Any]:
        """Get comparison statistics between modes."""
        self._update_comparisons()
        return self.stats["comparisons"]
    
    def get_mode_stats(self, mode: str) -> Dict[str, Any]:
        """Get statistics for a specific mode."""
        mode_data = self.stats["mode_stats"].get(mode, [])
        if not mode_data:
            return {}
        
        return {
            "execution_count": len(mode_data),
            "avg_tokens": sum(e["total_tokens"] for e in mode_data) / len(mode_data),
            "avg_mcps": sum(e["mcp_count"] for e in mode_data) / len(mode_data),
            "avg_tools": sum(e["tools_called"] for e in mode_data) / len(mode_data),
            "avg_agents": sum(e["agents_used"] for e in mode_data) / len(mode_data),
            "success_rate": sum(1 for e in mode_data if e["success"]) / len(mode_data)
        }
    
    def get_efficiency_gain(self) -> Dict[str, float]:
        """
        Calculate efficiency gain of master-mcp methods vs direct calls and new vs old.
        
        Returns:
            Dictionary with efficiency improvements
        """
        comparisons = self.get_comparison()
        gains = {}
        
        # Compare master-mcp methods vs direct (baseline)
        if "direct" in comparisons:
            direct = comparisons["direct"]
            
            for master_mode in ["standard", "single_specialist", "multi_specialist"]:
                if master_mode not in comparisons:
                    continue
                
                master = comparisons[master_mode]
                
                # Calculate improvements over direct
                token_reduction = ((direct["avg_tokens"] - master["avg_tokens"]) / direct["avg_tokens"]) * 100 if direct["avg_tokens"] > 0 else 0
                efficiency_improvement = ((master["efficiency_score"] - direct["efficiency_score"]) / direct["efficiency_score"]) * 100 if direct["efficiency_score"] > 0 else 0
                
                gains[f"{master_mode}_vs_direct"] = {
                    "token_reduction_percent": token_reduction,
                    "efficiency_improvement_percent": efficiency_improvement,
                    "direct_avg_tokens": direct["avg_tokens"],
                    "master_avg_tokens": master["avg_tokens"],
                    "direct_efficiency": direct["efficiency_score"],
                    "master_efficiency": master["efficiency_score"]
                }
        
        # Compare new methods vs old (standard)
        if "standard" in comparisons:
            standard = comparisons["standard"]
            
            for new_mode in ["single_specialist", "multi_specialist"]:
                if new_mode not in comparisons:
                    continue
                
                new = comparisons[new_mode]
                
                # Calculate improvements
                token_reduction = ((standard["avg_tokens"] - new["avg_tokens"]) / standard["avg_tokens"]) * 100 if standard["avg_tokens"] > 0 else 0
                agent_reduction = ((standard["avg_agents_used"] - new["avg_agents_used"]) / standard["avg_agents_used"]) * 100 if standard["avg_agents_used"] > 0 else 0
                efficiency_improvement = ((new["efficiency_score"] - standard["efficiency_score"]) / standard["efficiency_score"]) * 100 if standard["efficiency_score"] > 0 else 0
                
                gains[f"{new_mode}_vs_standard"] = {
                    "token_reduction_percent": token_reduction,
                    "agent_reduction_percent": agent_reduction,
                    "efficiency_improvement_percent": efficiency_improvement,
                    "old_avg_tokens": standard["avg_tokens"],
                    "new_avg_tokens": new["avg_tokens"],
                    "old_avg_agents": standard["avg_agents_used"],
                    "new_avg_agents": new["avg_agents_used"]
                }
        
        return gains

