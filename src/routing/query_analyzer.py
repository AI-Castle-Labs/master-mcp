#!/usr/bin/env python3
"""
Query Analyzer - Analyzes user queries to determine which MCP(s) to route to.
"""

from typing import List, Dict, Set
from dataclasses import dataclass
from enum import Enum


class QueryIntent(Enum):
    """Types of query intents."""
    MODEL_SELECTION = "model_selection"
    CODE_ANALYSIS = "code_analysis"
    CODE_GENERATION = "code_generation"
    MEMORY_MANAGEMENT = "memory_management"
    GENERAL = "general"


@dataclass
class QueryAnalysis:
    """Analysis result of a user query."""
    intent: QueryIntent
    keywords: List[str]
    suggested_mcps: List[str]  # MCP server names
    suggested_tools: List[str]  # Tool names
    confidence: float  # 0-1
    reasoning: str = ""  # Reasoning for the decision (empty for rule-based)


class QueryAnalyzer:
    """Analyzes queries to determine routing decisions."""
    
    def __init__(self):
        # Intent keywords mapping
        self.intent_keywords = {
            QueryIntent.MODEL_SELECTION: [
                "model", "which model", "what model", "recommend model",
                "best model", "route", "routing", "gpt", "claude", "gemini",
                "llm", "ai model", "select model"
            ],
            QueryIntent.CODE_ANALYSIS: [
                "analyze", "analysis", "dependencies", "codebase",
                "architecture", "structure", "graph", "visualize",
                "understand code", "explain code"
            ],
            QueryIntent.CODE_GENERATION: [
                "generate", "create", "write code", "implement",
                "build", "make", "code", "function", "class"
            ],
            QueryIntent.MEMORY_MANAGEMENT: [
                "memory", "remember", "recall", "forget", "store",
                "save", "load", "chat history", "conversation"
            ]
        }
        
        # MCP to intent mapping
        self.mcp_intents = {
            "mcp-router": [QueryIntent.MODEL_SELECTION],
            "mcp-coding-agent": [QueryIntent.CODE_ANALYSIS, QueryIntent.CODE_GENERATION],
            "ai-shortterm-memory": [QueryIntent.MEMORY_MANAGEMENT]
        }
        
        # Tool name patterns
        self.tool_patterns = {
            "mcp-router": ["route", "model", "recommendation", "analyze_query"],
            "mcp-coding-agent": ["analyze", "dependency", "graph", "rag"],
            "ai-shortterm-memory": ["memory", "remember", "recall"]
        }
    
    def analyze(self, query: str, available_mcps: List[str], available_tools: Dict[str, List[str]]) -> QueryAnalysis:
        """
        Analyze a query and determine routing.
        
        Args:
            query: User query
            available_mcps: List of available MCP server names
            available_tools: Dict mapping MCP names to their tool lists
            
        Returns:
            QueryAnalysis with routing recommendations
        """
        query_lower = query.lower()
        
        # Detect intent
        intent_scores = {intent: 0 for intent in QueryIntent}
        
        for intent, keywords in self.intent_keywords.items():
            for keyword in keywords:
                if keyword in query_lower:
                    intent_scores[intent] += 1
        
        # Determine primary intent
        primary_intent = max(intent_scores.items(), key=lambda x: x[1])[0]
        if intent_scores[primary_intent] == 0:
            primary_intent = QueryIntent.GENERAL
        
        # Find matching MCPs
        suggested_mcps = []
        for mcp_name, intents in self.mcp_intents.items():
            if mcp_name in available_mcps and primary_intent in intents:
                suggested_mcps.append(mcp_name)
        
        # If no specific match, suggest all available MCPs
        if not suggested_mcps:
            suggested_mcps = available_mcps[:2]  # Limit to 2 for general queries
        
        # Find matching tools
        suggested_tools = []
        for mcp_name in suggested_mcps:
            if mcp_name in available_tools:
                tools = available_tools[mcp_name]
                # Filter tools based on query keywords
                for tool in tools:
                    tool_lower = tool.lower()
                    if any(keyword in tool_lower for keyword in query_lower.split()):
                        suggested_tools.append(f"{mcp_name}:{tool}")
                    elif mcp_name in self.tool_patterns:
                        # Check if tool matches patterns
                        patterns = self.tool_patterns[mcp_name]
                        if any(pattern in tool_lower for pattern in patterns):
                            suggested_tools.append(f"{mcp_name}:{tool}")
        
        # Calculate confidence
        max_score = max(intent_scores.values()) if intent_scores.values() else 0
        confidence = min(1.0, max_score / 3.0)  # Normalize to 0-1
        
        # Generate reasoning
        reasoning_parts = [f"Detected intent: {primary_intent.value}"]
        if suggested_mcps:
            reasoning_parts.append(f"Routing to: {', '.join(suggested_mcps)}")
        if suggested_tools:
            reasoning_parts.append(f"Suggested tools: {', '.join(suggested_tools[:3])}")
        reasoning = ". ".join(reasoning_parts)
        
        return QueryAnalysis(
            intent=primary_intent,
            keywords=[word for word in query_lower.split() if len(word) > 3],
            suggested_mcps=suggested_mcps,
            suggested_tools=suggested_tools[:5],  # Limit to 5 tools
            confidence=confidence,
            reasoning=reasoning
        )

