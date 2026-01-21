#!/usr/bin/env python3
"""
Tool Registry - Central registry for all MCP tools with schema-aware matching.

Provides:
1. Full tool schema storage (name, description, input_schema)
2. Script-based tool matching (exact, fuzzy, semantic)
3. Argument generation from schemas
4. MCP capability indexing
"""

import re
import json
import logging
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class MatchType(Enum):
    """Type of match found during tool lookup."""

    EXACT = "exact"  # Exact tool name match
    KEYWORD = "keyword"  # Keyword in tool name/description
    SEMANTIC = "semantic"  # Semantic similarity match
    FALLBACK = "fallback"  # No match, using fallback
    NONE = "none"  # No match found


@dataclass
class ToolSchema:
    """Complete schema for a tool."""

    name: str
    description: str
    mcp_name: str
    input_schema: Dict[str, Any] = field(default_factory=dict)
    required_args: List[str] = field(default_factory=list)
    optional_args: List[str] = field(default_factory=list)

    def __post_init__(self):
        """Extract required/optional args from input_schema."""
        if self.input_schema:
            props = self.input_schema.get("properties", {})
            required = set(self.input_schema.get("required", []))
            self.required_args = [k for k in props.keys() if k in required]
            self.optional_args = [k for k in props.keys() if k not in required]

    def get_arg_info(self, arg_name: str) -> Optional[Dict[str, Any]]:
        """Get schema info for a specific argument."""
        props = self.input_schema.get("properties", {})
        return props.get(arg_name)

    def to_prompt_string(self) -> str:
        """Format tool for LLM prompt."""
        args_desc = []
        props = self.input_schema.get("properties", {})
        for arg_name, arg_info in props.items():
            required = "(required)" if arg_name in self.required_args else "(optional)"
            arg_type = arg_info.get("type", "any")
            arg_desc = arg_info.get("description", "")
            enum_vals = arg_info.get("enum", [])
            enum_str = f" [enum: {', '.join(enum_vals)}]" if enum_vals else ""
            args_desc.append(
                f"    - {arg_name}: {arg_type} {required} - {arg_desc}{enum_str}"
            )

        args_str = "\n".join(args_desc) if args_desc else "    (no arguments)"
        return f"  {self.name}: {self.description}\n  Arguments:\n{args_str}"


@dataclass
class MatchResult:
    """Result of tool matching."""

    tool: Optional[ToolSchema]
    match_type: MatchType
    confidence: float
    reasoning: str
    alternatives: List[ToolSchema] = field(default_factory=list)


@dataclass
class MCPInfo:
    """Information about an MCP server."""

    name: str
    description: str
    tools: List[ToolSchema] = field(default_factory=list)
    keywords: List[str] = field(default_factory=list)


class ToolRegistry:
    """
    Central registry for all MCP tools.

    Stores complete tool schemas and provides multiple matching strategies:
    1. Exact name match
    2. Keyword matching in name/description
    3. Semantic matching via embeddings (optional)
    4. Fallback to default tools
    """

    def __init__(self):
        self.mcps: Dict[str, MCPInfo] = {}
        self.tools: Dict[str, ToolSchema] = {}  # "mcp:tool" -> ToolSchema
        self.tool_index: Dict[str, List[str]] = {}  # keyword -> ["mcp:tool", ...]

        # Default tools per MCP (used as fallback)
        self.default_tools: Dict[str, str] = {
            "mcp-router": "get_model_recommendation",
            "api-supermemory-ai": "search",
            "mcp-coding-agent": "analyze_codebase",
            "nia": "manage_resource",
            "MCP_DOCKER": "list_commits",
        }

        # Intent to MCP mapping
        self.intent_mcp_map: Dict[str, List[str]] = {
            "model": ["mcp-router"],
            "recommend": ["mcp-router"],
            "memory": ["api-supermemory-ai"],
            "remember": ["api-supermemory-ai"],
            "search": ["api-supermemory-ai"],
            "code": ["mcp-coding-agent", "nia"],
            "analyze": ["mcp-coding-agent", "nia"],
            "github": ["MCP_DOCKER"],
            "commit": ["MCP_DOCKER"],
            "docker": ["MCP_DOCKER"],
        }

        # Common query patterns to tool mappings
        self.query_patterns: List[Tuple[str, str, str]] = [
            # (regex pattern, mcp_name, tool_name)
            (
                r"what model.*(for|should|best)",
                "mcp-router",
                "get_model_recommendation",
            ),
            (r"recommend.*model", "mcp-router", "get_model_recommendation"),
            (r"which model", "mcp-router", "get_model_recommendation"),
            (r"list.*model", "mcp-router", "list_models"),
            (r"search.*memory", "api-supermemory-ai", "search"),
            (r"remember", "api-supermemory-ai", "addMemory"),
            (r"what.*indexed", "nia", "manage_resource"),
            (r"list.*indexed", "nia", "manage_resource"),
            (r"analyze.*code", "mcp-coding-agent", "analyze_codebase"),
            (r"list.*commit", "MCP_DOCKER", "list_commits"),
        ]

    def register_mcp(
        self, mcp_name: str, description: str = "", keywords: Optional[List[str]] = None
    ):
        """Register an MCP server."""
        self.mcps[mcp_name] = MCPInfo(
            name=mcp_name,
            description=description,
            keywords=keywords if keywords else [],
        )
        logger.debug(f"Registered MCP: {mcp_name}")

    def register_tool(
        self,
        mcp_name: str,
        tool_name: str,
        description: str,
        input_schema: Optional[Dict[str, Any]] = None,
    ):
        """Register a tool with its full schema."""
        tool_key = f"{mcp_name}:{tool_name}"

        tool_schema = ToolSchema(
            name=tool_name,
            description=description,
            mcp_name=mcp_name,
            input_schema=input_schema or {},
        )

        self.tools[tool_key] = tool_schema

        # Add to MCP's tool list
        if mcp_name in self.mcps:
            self.mcps[mcp_name].tools.append(tool_schema)

        # Index by keywords (from tool name and description)
        self._index_tool(tool_key, tool_name, description)

        logger.debug(
            f"Registered tool: {tool_key} with {len(tool_schema.required_args)} required args"
        )

    def _index_tool(self, tool_key: str, tool_name: str, description: str):
        """Build keyword index for a tool."""
        # Extract keywords from tool name (split on _ and camelCase)
        name_words = re.split(r"[_\s]", tool_name.lower())
        name_words.extend(re.findall(r"[a-z]+", tool_name.lower()))

        # Extract keywords from description
        desc_words = re.findall(r"\b[a-z]{3,}\b", description.lower())

        all_keywords = set(name_words + desc_words)

        for keyword in all_keywords:
            if keyword not in self.tool_index:
                self.tool_index[keyword] = []
            if tool_key not in self.tool_index[keyword]:
                self.tool_index[keyword].append(tool_key)

    def find_tool_by_script(
        self, query: str, target_mcp: Optional[str] = None
    ) -> MatchResult:
        """
        Script-based tool matching (no LLM).

        Tries in order:
        1. Regex pattern matching
        2. Exact tool name in query
        3. Keyword matching
        4. Default tool fallback

        Args:
            query: User query
            target_mcp: Optional specific MCP to search in

        Returns:
            MatchResult with best matching tool
        """
        query_lower = query.lower()

        # 1. Try regex pattern matching first (most reliable)
        for pattern, mcp_name, tool_name in self.query_patterns:
            if target_mcp and mcp_name != target_mcp:
                continue
            if re.search(pattern, query_lower):
                tool_key = f"{mcp_name}:{tool_name}"
                if tool_key in self.tools:
                    return MatchResult(
                        tool=self.tools[tool_key],
                        match_type=MatchType.EXACT,
                        confidence=0.95,
                        reasoning=f"Pattern match: '{pattern}' matched query",
                    )

        # 2. Check for exact tool name in query
        for tool_key, tool_schema in self.tools.items():
            if target_mcp and tool_schema.mcp_name != target_mcp:
                continue
            tool_name_lower = tool_schema.name.lower().replace("_", " ")
            if (
                tool_name_lower in query_lower
                or tool_schema.name.lower() in query_lower
            ):
                return MatchResult(
                    tool=tool_schema,
                    match_type=MatchType.EXACT,
                    confidence=0.9,
                    reasoning=f"Exact tool name '{tool_schema.name}' found in query",
                )

        # 3. Keyword matching
        query_words = set(re.findall(r"\b[a-z]{3,}\b", query_lower))
        best_matches: Dict[str, int] = {}  # tool_key -> match_count

        for word in query_words:
            if word in self.tool_index:
                for tool_key in self.tool_index[word]:
                    if target_mcp:
                        mcp_name = tool_key.split(":")[0]
                        if mcp_name != target_mcp:
                            continue
                    best_matches[tool_key] = best_matches.get(tool_key, 0) + 1

        if best_matches:
            # Sort by match count
            sorted_matches = sorted(
                best_matches.items(), key=lambda x: x[1], reverse=True
            )
            best_key, best_score = sorted_matches[0]

            # Get alternatives
            alternatives = [
                self.tools[key] for key, _ in sorted_matches[1:4] if key in self.tools
            ]

            return MatchResult(
                tool=self.tools[best_key],
                match_type=MatchType.KEYWORD,
                confidence=min(0.8, 0.3 + (best_score * 0.15)),
                reasoning=f"Keyword match: {best_score} keywords matched",
                alternatives=alternatives,
            )

        # 4. Fallback to default tool for MCP
        if target_mcp and target_mcp in self.default_tools:
            default_tool = self.default_tools[target_mcp]
            tool_key = f"{target_mcp}:{default_tool}"
            if tool_key in self.tools:
                return MatchResult(
                    tool=self.tools[tool_key],
                    match_type=MatchType.FALLBACK,
                    confidence=0.4,
                    reasoning=f"No match found, using default tool for {target_mcp}",
                )

        # No match at all
        return MatchResult(
            tool=None,
            match_type=MatchType.NONE,
            confidence=0.0,
            reasoning="No matching tool found",
        )

    def find_mcp_by_query(self, query: str) -> List[Tuple[str, float]]:
        """
        Find relevant MCPs for a query using keyword matching.

        Returns:
            List of (mcp_name, confidence) tuples sorted by confidence
        """
        query_lower = query.lower()
        mcp_scores: Dict[str, float] = {}

        # Check intent keywords
        for keyword, mcps in self.intent_mcp_map.items():
            if keyword in query_lower:
                for mcp in mcps:
                    if mcp in self.mcps:
                        mcp_scores[mcp] = mcp_scores.get(mcp, 0) + 0.3

        # Check MCP names directly mentioned
        for mcp_name in self.mcps.keys():
            if mcp_name.lower() in query_lower:
                mcp_scores[mcp_name] = 1.0

        # Check MCP keywords
        for mcp_name, mcp_info in self.mcps.items():
            for kw in mcp_info.keywords:
                if kw.lower() in query_lower:
                    mcp_scores[mcp_name] = mcp_scores.get(mcp_name, 0) + 0.2

        # Sort by score
        sorted_mcps = sorted(mcp_scores.items(), key=lambda x: x[1], reverse=True)
        return (
            sorted_mcps
            if sorted_mcps
            else [(mcp, 0.1) for mcp in list(self.mcps.keys())[:2]]
        )

    def generate_arguments(
        self, tool: ToolSchema, query: str, context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Generate tool arguments from schema and query.

        Uses the tool's input_schema to:
        1. Identify required arguments
        2. Extract values from query or use defaults
        3. Validate enum constraints

        Args:
            tool: The tool schema
            query: User query
            context: Additional context

        Returns:
            Dictionary of arguments
        """
        args = {}
        props = tool.input_schema.get("properties", {})

        for arg_name, arg_info in props.items():
            arg_type = arg_info.get("type", "string")
            arg_desc = arg_info.get("description", "")
            enum_vals = arg_info.get("enum", [])
            default = arg_info.get("default")

            # Handle common argument patterns
            if arg_name in ["query", "informationToGet", "text", "input", "message"]:
                args[arg_name] = query
                continue

            if arg_name == "strategy":
                # Try to infer strategy from query
                query_lower = query.lower()
                if enum_vals:
                    if "cost" in query_lower and "cost" in enum_vals:
                        args[arg_name] = "cost"
                    elif "fast" in query_lower or "speed" in query_lower:
                        args[arg_name] = (
                            "speed" if "speed" in enum_vals else enum_vals[0]
                        )
                    elif "quality" in query_lower or "best" in query_lower:
                        args[arg_name] = (
                            "quality" if "quality" in enum_vals else enum_vals[0]
                        )
                    else:
                        args[arg_name] = (
                            "balanced" if "balanced" in enum_vals else enum_vals[0]
                        )
                else:
                    args[arg_name] = "balanced"
                continue

            if arg_name == "action":
                # Infer action from query
                query_lower = query.lower()
                if enum_vals:
                    if "list" in query_lower:
                        args[arg_name] = "list" if "list" in enum_vals else enum_vals[0]
                    elif "add" in query_lower or "create" in query_lower:
                        args[arg_name] = "add" if "add" in enum_vals else enum_vals[0]
                    elif "delete" in query_lower or "remove" in query_lower:
                        args[arg_name] = (
                            "delete" if "delete" in enum_vals else enum_vals[0]
                        )
                    else:
                        args[arg_name] = enum_vals[0]  # Default to first enum value
                else:
                    args[arg_name] = "list"
                continue

            # Use default if available
            if default is not None:
                args[arg_name] = default
                continue

            # Use first enum value if available
            if enum_vals and arg_name in tool.required_args:
                args[arg_name] = enum_vals[0]
                continue

            # Use context if available
            if context and arg_name in context:
                args[arg_name] = context[arg_name]
                continue

            # For required args without a value, try to extract from query
            if arg_name in tool.required_args:
                if arg_type == "string":
                    args[arg_name] = query  # Default to query itself
                elif arg_type == "boolean":
                    args[arg_name] = False
                elif arg_type == "number" or arg_type == "integer":
                    args[arg_name] = 0

        return args

    def get_tool(self, mcp_name: str, tool_name: str) -> Optional[ToolSchema]:
        """Get a specific tool schema."""
        return self.tools.get(f"{mcp_name}:{tool_name}")

    def get_mcp_tools(self, mcp_name: str) -> List[ToolSchema]:
        """Get all tools for an MCP."""
        if mcp_name in self.mcps:
            return self.mcps[mcp_name].tools
        return []

    def get_all_tools_prompt(self, mcp_name: Optional[str] = None) -> str:
        """Get formatted string of all tools for LLM prompt."""
        lines = []

        if mcp_name:
            mcps = [mcp_name] if mcp_name in self.mcps else []
        else:
            mcps = list(self.mcps.keys())

        for mcp in mcps:
            mcp_info = self.mcps[mcp]
            lines.append(f"\n{mcp} ({mcp_info.description}):")
            for tool in mcp_info.tools[:10]:  # Limit to 10 tools per MCP
                lines.append(tool.to_prompt_string())
            if len(mcp_info.tools) > 10:
                lines.append(f"  ... and {len(mcp_info.tools) - 10} more tools")

        return "\n".join(lines)

    def get_stats(self) -> Dict[str, Any]:
        """Get registry statistics."""
        return {
            "mcp_count": len(self.mcps),
            "tool_count": len(self.tools),
            "indexed_keywords": len(self.tool_index),
            "mcps": list(self.mcps.keys()),
            "tools_per_mcp": {mcp: len(info.tools) for mcp, info in self.mcps.items()},
        }


# Global registry instance
_registry: Optional[ToolRegistry] = None


def get_registry() -> ToolRegistry:
    """Get the global tool registry instance."""
    global _registry
    if _registry is None:
        _registry = ToolRegistry()
    return _registry


def reset_registry():
    """Reset the global registry (for testing)."""
    global _registry
    _registry = None
