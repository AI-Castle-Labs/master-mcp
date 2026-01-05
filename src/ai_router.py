#!/usr/bin/env python3
"""
AI-Powered Router - Uses LLM to intelligently route queries to appropriate MCPs.

NEW APPROACH (Script-First):
1. Use ToolRegistry for schema-aware tool matching (no LLM)
2. Try regex patterns, exact matches, keyword matching first
3. Fall back to AI only when script matching has low confidence
4. Generate arguments from tool schemas (not LLM hallucination)

Falls back to rule-based routing if no API keys are provided.
"""

import json
import os
from typing import List, Dict, Optional, Any, Tuple
import logging
import sys
from pathlib import Path

# Import shared types
sys.path.insert(0, str(Path(__file__).parent.parent))
from src.query_analyzer import QueryIntent, QueryAnalysis, QueryAnalyzer
from src.tool_registry import ToolRegistry, MatchResult, MatchType, get_registry

logger = logging.getLogger(__name__)

try:
    import openai

    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False

try:
    import anthropic

    HAS_ANTHROPIC = True
except ImportError:
    HAS_ANTHROPIC = False


class AIRouter:
    """
    AI-powered router that uses LLM to make routing decisions.

    NEW: Script-First Approach
    1. ToolRegistry stores all tools with full schemas
    2. find_tool_by_script() tries pattern/keyword matching first
    3. AI only used when script matching has low confidence (<0.6)
    4. Arguments generated from schemas, not LLM hallucination

    Falls back to rule-based QueryAnalyzer if:
    - No API keys are configured
    - Required packages are not installed
    - AI call fails
    """

    # Confidence threshold below which AI fallback is used
    SCRIPT_CONFIDENCE_THRESHOLD = 0.6

    def __init__(self, model: str = "gpt-4o-mini", provider: str = "openai"):
        """
        Initialize AI router.

        Args:
            model: Model to use for routing decisions (e.g., "gpt-4o-mini", "claude-3-5-haiku")
            provider: Provider to use ("openai" or "anthropic")
        """
        self.model = model
        self.provider = provider
        self.client = None
        self.is_available = False

        # Initialize tool registry (script-first matching)
        self.registry = get_registry()

        # Initialize fallback rule-based analyzer
        self._fallback_analyzer = QueryAnalyzer()

        # Try to initialize AI client
        if provider == "openai":
            if not HAS_OPENAI:
                logger.warning(
                    "OpenAI package not installed. Using rule-based routing."
                )
                return
            api_key = os.environ.get("OPENAI_API_KEY")
            if not api_key:
                logger.warning(
                    "OPENAI_API_KEY not set. Using rule-based routing as fallback."
                )
                return
            self.client = openai.OpenAI(api_key=api_key)
            self.is_available = True
            logger.info(f"AI Router initialized with OpenAI/{model}")

        elif provider == "anthropic":
            if not HAS_ANTHROPIC:
                logger.warning(
                    "Anthropic package not installed. Using rule-based routing."
                )
                return
            api_key = os.environ.get("ANTHROPIC_API_KEY")
            if not api_key:
                logger.warning(
                    "ANTHROPIC_API_KEY not set. Using rule-based routing as fallback."
                )
                return
            self.client = anthropic.Anthropic(api_key=api_key)
            self.is_available = True
            logger.info(f"AI Router initialized with Anthropic/{model}")

        else:
            logger.warning(
                f"Unsupported provider: {provider}. Using rule-based routing."
            )

        # MCP capabilities description for the AI - enhanced with more MCPs
        self.mcp_capabilities = {
            "mcp-router": {
                "description": "Intelligent model routing and recommendation. Helps select the best LLM model for tasks like debugging, code generation, analysis, etc.",
                "intents": [QueryIntent.MODEL_SELECTION],
                "tools": [
                    "route_query",
                    "get_model_recommendation",
                    "list_models",
                    "analyze_query",
                    "get_routing_stats",
                ],
            },
            "mcp-coding-agent": {
                "description": "Code analysis, dependency tracking, codebase understanding, RAG search, and code visualization.",
                "intents": [QueryIntent.CODE_ANALYSIS, QueryIntent.CODE_GENERATION],
                "tools": [
                    "analyze_codebase",
                    "generate_dependency_graph",
                    "rag_search",
                ],
            },
            "ai-shortterm-memory": {
                "description": "Memory management, conversation history, and context storage.",
                "intents": [QueryIntent.MEMORY_MANAGEMENT],
                "tools": ["remember", "recall", "forget", "save_memory", "load_memory"],
            },
            "api-supermemory-ai": {
                "description": "Long-term memory storage and retrieval. Search, store, and retrieve information from persistent memory.",
                "intents": [QueryIntent.MEMORY_MANAGEMENT],
                "tools": ["search", "addMemory", "thingToRemember"],
            },
            "nia": {
                "description": "NIA MCP server - provides various tools and capabilities (check available tools for specifics).",
                "intents": [QueryIntent.GENERAL],
                "tools": [],
            },
            "MCP_DOCKER": {
                "description": "Docker-based MCP gateway providing GitHub operations (commits, files, repos), browser automation, and Docker tools.",
                "intents": [QueryIntent.CODE_ANALYSIS, QueryIntent.GENERAL],
                "tools": [
                    "list_commits",
                    "get_file_contents",
                    "push_files",
                    "create_or_update_file",
                    "search_repositories",
                ],
            },
            "discordbot": {
                "description": "Discord bot operations and web scraping capabilities.",
                "intents": [QueryIntent.GENERAL],
                "tools": [],
            },
            "master-mcp": {
                "description": "Master MCP orchestrator - routes queries to other MCPs. Use other MCPs directly instead.",
                "intents": [],
                "tools": [],
            },
        }

    def analyze(
        self,
        query: str,
        available_mcps: List[str],
        available_tools: Dict[str, List[str]],
    ) -> QueryAnalysis:
        """
        SCRIPT-FIRST ROUTING:
        1. Try registry's script-based matching (patterns, keywords)
        2. If confidence >= threshold, use script result
        3. If confidence < threshold, fall back to AI
        4. If AI unavailable, use rule-based fallback

        Args:
            query: User query
            available_mcps: List of available MCP server names
            available_tools: Dict mapping MCP names to their tool lists

        Returns:
            QueryAnalysis with routing recommendations
        """
        # Step 1: Try script-based matching via registry
        script_result = self._analyze_by_script(query, available_mcps)

        if (
            script_result
            and script_result.confidence >= self.SCRIPT_CONFIDENCE_THRESHOLD
        ):
            logger.info(
                f"Script match: {script_result.tool.mcp_name}:{script_result.tool.name} (conf={script_result.confidence:.2f})"
            )
            return self._script_result_to_analysis(script_result, query)

        # Step 2: Script confidence too low, try AI if available
        if self.is_available:
            try:
                logger.debug(
                    f"Script confidence low ({script_result.confidence if script_result else 0:.2f}), using AI"
                )
                context = self._build_context(available_mcps, available_tools)
                prompt = self._create_routing_prompt(query, context)
                response = self._call_ai(prompt)
                analysis = self._parse_ai_response(response, query)
                return analysis
            except Exception as e:
                logger.error(f"AI routing failed: {e}")

        # Step 3: AI not available or failed, use script result if any
        if script_result and script_result.tool:
            logger.debug("Using script result as fallback")
            return self._script_result_to_analysis(script_result, query)

        # Step 4: Final fallback to rule-based analyzer
        logger.debug("Using rule-based fallback")
        analysis = self._fallback_analyzer.analyze(
            query, available_mcps, available_tools
        )
        analysis.reasoning = "Rule-based fallback (no script or AI match)"
        return analysis

    def _analyze_by_script(
        self, query: str, available_mcps: List[str]
    ) -> Optional[MatchResult]:
        """
        Script-based analysis using ToolRegistry.

        Tries:
        1. Find relevant MCPs by query keywords
        2. Find best tool within those MCPs

        Returns:
            MatchResult with tool and confidence, or None
        """
        # Find relevant MCPs
        mcp_scores = self.registry.find_mcp_by_query(query)

        if not mcp_scores:
            return None

        # Try to find tool in top-scoring MCPs
        best_match: Optional[MatchResult] = None

        for mcp_name, mcp_conf in mcp_scores[:3]:  # Try top 3 MCPs
            if mcp_name not in available_mcps:
                continue

            match_result = self.registry.find_tool_by_script(query, target_mcp=mcp_name)

            if match_result.tool:
                # Combine MCP confidence with tool confidence
                combined_conf = (mcp_conf + match_result.confidence) / 2

                if best_match is None or combined_conf > best_match.confidence:
                    match_result.confidence = combined_conf
                    best_match = match_result

        return best_match

    def _script_result_to_analysis(
        self, result: MatchResult, query: str
    ) -> QueryAnalysis:
        """Convert MatchResult to QueryAnalysis."""
        if not result.tool:
            return QueryAnalysis(
                intent=QueryIntent.GENERAL,
                keywords=[],
                suggested_mcps=[],
                suggested_tools=[],
                confidence=0.0,
                reasoning="No tool match found",
            )

        # Infer intent from MCP capabilities
        mcp_name = result.tool.mcp_name
        intent = QueryIntent.GENERAL
        if mcp_name in self.mcp_capabilities:
            intents = self.mcp_capabilities[mcp_name].get("intents", [])
            if intents:
                intent = intents[0]

        # Generate arguments from schema
        args = self.registry.generate_arguments(result.tool, query)

        return QueryAnalysis(
            intent=intent,
            keywords=[w for w in query.lower().split() if len(w) > 3],
            suggested_mcps=[result.tool.mcp_name],
            suggested_tools=[f"{result.tool.mcp_name}:{result.tool.name}"],
            confidence=result.confidence,
            reasoning=f"Script match ({result.match_type.value}): {result.reasoning}. Args: {json.dumps(args)}",
        )

    def get_tool_arguments(
        self, mcp_name: str, tool_name: str, query: str
    ) -> Dict[str, Any]:
        """
        Get arguments for a tool call based on schema and query.

        Uses ToolRegistry's schema-aware argument generation.
        """
        tool = self.registry.get_tool(mcp_name, tool_name)
        if tool:
            return self.registry.generate_arguments(tool, query)
        return {"query": query}  # Fallback

    def _build_context(
        self, available_mcps: List[str], available_tools: Dict[str, List[str]]
    ) -> str:
        """Build context string describing available MCPs and tools."""
        context_parts = ["Available MCP Servers and Their Capabilities:\n"]

        for mcp_name in available_mcps:
            # Start with base capability if known
            if mcp_name in self.mcp_capabilities:
                cap = self.mcp_capabilities[mcp_name]
                context_parts.append(f"- {mcp_name}:")
                context_parts.append(f"  Description: {cap['description']}")
                if cap["intents"]:
                    context_parts.append(
                        f"  Suitable for: {[i.value for i in cap['intents']]}"
                    )
            else:
                # Unknown MCP - describe based on tools
                context_parts.append(f"- {mcp_name}:")
                context_parts.append(
                    f"  Description: MCP server with various capabilities (see tools below)"
                )

            # Add actual available tools (this is the most important info)
            if mcp_name in available_tools:
                tools = available_tools[mcp_name]
                if tools:
                    context_parts.append(
                        f"  Available tools ({len(tools)}): {', '.join(tools[:10])}"
                    )
                    if len(tools) > 10:
                        context_parts.append(
                            f"    ... and {len(tools) - 10} more tools"
                        )
                else:
                    context_parts.append(f"  Available tools: (none discovered yet)")
            else:
                context_parts.append(f"  Available tools: (not yet discovered)")

            context_parts.append("")

        context_parts.append("\nRouting Guidelines:")
        context_parts.append(
            "- For model selection/recommendation questions → use mcp-router"
        )
        context_parts.append(
            "- For code analysis, dependencies, codebase questions → use mcp-coding-agent"
        )
        context_parts.append("- For memory/search operations → use api-supermemory-ai")
        context_parts.append("- For GitHub operations → use MCP_DOCKER")
        context_parts.append(
            "- For general questions about MCPs/tools → query the specific MCP or use list_mcps"
        )
        context_parts.append("- If unsure, suggest multiple relevant MCPs")

        return "\n".join(context_parts)

    def _create_routing_prompt(self, query: str, context: str) -> str:
        """Create prompt for AI routing decision."""
        return f"""You are an intelligent MCP (Model Context Protocol) router. Your job is to analyze user queries and determine which MCP server(s) and tool(s) should handle the request.

{context}

User Query: "{query}"

Analyze this query and determine:
1. What is the user's intent? (model_selection, code_analysis, code_generation, memory_management, or general)
2. Which MCP server(s) should handle this query?
3. Which specific tool(s) from those MCPs are most appropriate?
4. What is your confidence level (0.0 to 1.0)?
5. Provide brief reasoning for your decision.

Respond in JSON format:
{{
    "intent": "model_selection",
    "suggested_mcps": ["mcp-router"],
    "suggested_tools": ["mcp-router:get_model_recommendation"],
    "confidence": 0.85,
    "reasoning": "The query asks about model selection, which matches mcp-router's capabilities. The get_model_recommendation tool is perfect for this."
}}

Important:
- Only suggest MCPs that are actually available
- Only suggest tools that exist on those MCPs
- If multiple MCPs could help, suggest all relevant ones
- Be specific about which tools to use
- Confidence should reflect how certain you are about the routing decision"""

    def _call_ai(self, prompt: str) -> str:
        """Call the AI model and get response."""
        try:
            if self.provider == "openai":
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": "You are an expert at routing queries to appropriate tools and services.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.3,  # Lower temperature for more consistent routing
                    max_tokens=500,
                )
                return response.choices[0].message.content

            elif self.provider == "anthropic":
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=500,
                    temperature=0.3,
                    system="You are an expert at routing queries to appropriate tools and services.",
                    messages=[{"role": "user", "content": prompt}],
                )
                return response.content[0].text

        except Exception as e:
            logger.error(f"Error calling AI: {e}")
            # Fallback to basic analysis
            return self._fallback_response()

    def _parse_ai_response(self, response: str, query: str) -> QueryAnalysis:
        """Parse AI response into QueryAnalysis object."""
        try:
            # Extract JSON from response (handle markdown code blocks)
            response_clean = response.strip()
            if "```json" in response_clean:
                json_start = response_clean.find("```json") + 7
                json_end = response_clean.find("```", json_start)
                response_clean = response_clean[json_start:json_end].strip()
            elif "```" in response_clean:
                json_start = response_clean.find("```") + 3
                json_end = response_clean.find("```", json_start)
                response_clean = response_clean[json_start:json_end].strip()

            # Parse JSON
            ai_result = json.loads(response_clean)

            # Map intent string to enum
            intent_str = ai_result.get("intent", "general")
            intent_map = {
                "model_selection": QueryIntent.MODEL_SELECTION,
                "code_analysis": QueryIntent.CODE_ANALYSIS,
                "code_generation": QueryIntent.CODE_GENERATION,
                "memory_management": QueryIntent.MEMORY_MANAGEMENT,
                "general": QueryIntent.GENERAL,
            }
            intent = intent_map.get(intent_str, QueryIntent.GENERAL)

            # Extract suggested MCPs and tools
            suggested_mcps = ai_result.get("suggested_mcps", [])
            suggested_tools = ai_result.get("suggested_tools", [])
            confidence = float(ai_result.get("confidence", 0.5))
            reasoning = ai_result.get("reasoning", "AI analysis")

            # Extract keywords from query
            keywords = [word for word in query.lower().split() if len(word) > 3]

            return QueryAnalysis(
                intent=intent,
                keywords=keywords,
                suggested_mcps=suggested_mcps,
                suggested_tools=suggested_tools,
                confidence=confidence,
                reasoning=reasoning,
            )

        except Exception as e:
            logger.error(f"Error parsing AI response: {e}")
            logger.debug(f"Response was: {response}")
            return self._fallback_analysis(query)

    def _fallback_response(self) -> str:
        """Fallback response if AI call fails."""
        return json.dumps(
            {
                "intent": "general",
                "suggested_mcps": [],
                "suggested_tools": [],
                "confidence": 0.0,
                "reasoning": "AI routing failed, using fallback",
            }
        )

    def _fallback_analysis(self, query: str) -> QueryAnalysis:
        """Fallback analysis if parsing fails."""
        return QueryAnalysis(
            intent=QueryIntent.GENERAL,
            keywords=[word for word in query.lower().split() if len(word) > 3],
            suggested_mcps=[],
            suggested_tools=[],
            confidence=0.0,
            reasoning="Failed to parse AI response, using fallback",
        )

    def reflect_on_failure(
        self,
        query: str,
        attempted_mcp: str,
        attempted_tool: str,
        error_message: str,
        available_tools: List[Dict],
        mcp_description: Optional[str] = None,
    ) -> QueryAnalysis:
        """
        Reflect on a failed tool call and suggest better alternatives.

        This method uses AI to analyze why a tool call failed and suggests
        better tools based on:
        - The original query intent
        - The error message (missing args, wrong tool, etc.)
        - Available tools and their descriptions

        Args:
            query: Original user query
            attempted_mcp: MCP that was attempted
            attempted_tool: Tool that was attempted
            error_message: Error message from the failed call
            available_tools: List of available tools on the MCP (with descriptions)
            mcp_description: Optional description of the MCP

        Returns:
            QueryAnalysis with better tool suggestions
        """
        if not self.is_available:
            logger.debug("AI not available for reflection, using rule-based fallback")
            # Try to find a better tool using simple heuristics
            better_tool = self._find_better_tool_heuristic(
                query, attempted_tool, available_tools, error_message
            )
            if better_tool:
                return QueryAnalysis(
                    intent=QueryIntent.GENERAL,
                    suggested_mcps=[attempted_mcp],
                    suggested_tools=[f"{attempted_mcp}:{better_tool}"],
                    confidence=0.6,
                    reasoning=f"Reflection fallback: {attempted_tool} failed ({error_message[:50]}). Suggested {better_tool} instead.",
                )
            return QueryAnalysis(
                intent=QueryIntent.GENERAL,
                suggested_mcps=[attempted_mcp],
                suggested_tools=[],
                confidence=0.3,
                reasoning=f"Tool {attempted_tool} failed: {error_message[:100]}",
            )

        try:
            # Build tool descriptions for context
            tools_context = []
            for tool in available_tools:
                tool_desc = tool.get("description", "")
                tool_name = tool.get("name", "")
                tools_context.append(f"  - {tool_name}: {tool_desc}")

            tools_list = "\n".join(tools_context)

            # Create reflection prompt
            reflection_prompt = f"""You are analyzing a failed tool call and need to suggest a better approach.

Original Query: "{query}"
Attempted MCP: {attempted_mcp}
Attempted Tool: {attempted_tool}
Error Message: {error_message}

MCP Description: {mcp_description or "MCP server with various capabilities"}

Available Tools on {attempted_mcp}:
{tools_list}

Analyze why the tool call failed:
1. Was the wrong tool selected? (e.g., "index" was used but "manage_resource" with action="list" is needed)
2. Were required arguments missing? (e.g., "index" needs a "url" parameter)
3. Is there a better tool for this query?

Based on your analysis, suggest:
1. The correct tool(s) to use
2. Why this tool is better
3. What arguments might be needed

Respond in JSON format:
{{
    "analysis": "Brief analysis of why it failed",
    "suggested_tools": ["tool_name1", "tool_name2"],
    "reasoning": "Why these tools are better",
    "confidence": 0.85
}}

Important:
- Only suggest tools that actually exist in the available tools list
- Consider the query intent (listing, searching, indexing, etc.)
- If the error mentions missing arguments, suggest tools that don't need those arguments or tools that better match the query"""

            # Call AI for reflection
            reflection_response = self._call_ai(reflection_prompt)

            # Parse reflection response
            reflection_clean = reflection_response.strip()
            if "```json" in reflection_clean:
                json_start = reflection_clean.find("```json") + 7
                json_end = reflection_clean.find("```", json_start)
                reflection_clean = reflection_clean[json_start:json_end].strip()
            elif "```" in reflection_clean:
                json_start = reflection_clean.find("```") + 3
                json_end = reflection_clean.find("```", json_start)
                reflection_clean = reflection_clean[json_start:json_end].strip()

            reflection_result = json.loads(reflection_clean)

            # Build suggested tools with MCP prefix
            suggested_tools = [
                f"{attempted_mcp}:{tool}"
                for tool in reflection_result.get("suggested_tools", [])
                if any(
                    t.get("name") == tool for t in available_tools
                )  # Verify tool exists
            ]

            return QueryAnalysis(
                intent=QueryIntent.GENERAL,
                suggested_mcps=[attempted_mcp],
                suggested_tools=suggested_tools,
                confidence=reflection_result.get("confidence", 0.7),
                reasoning=f"Reflection: {reflection_result.get('analysis', '')}. {reflection_result.get('reasoning', '')}",
            )

        except Exception as e:
            logger.error(f"Reflection failed: {e}. Using heuristic fallback.")
            # Fallback to heuristic
            better_tool = self._find_better_tool_heuristic(
                query, attempted_tool, available_tools, error_message
            )
            if better_tool:
                return QueryAnalysis(
                    intent=QueryIntent.GENERAL,
                    suggested_mcps=[attempted_mcp],
                    suggested_tools=[f"{attempted_mcp}:{better_tool}"],
                    confidence=0.6,
                    reasoning=f"Heuristic reflection: {attempted_tool} failed. Suggested {better_tool}.",
                )
            return QueryAnalysis(
                intent=QueryIntent.GENERAL,
                suggested_mcps=[attempted_mcp],
                suggested_tools=[],
                confidence=0.3,
                reasoning=f"Reflection unavailable. Tool {attempted_tool} failed: {error_message[:100]}",
            )

    def _find_better_tool_heuristic(
        self,
        query: str,
        attempted_tool: str,
        available_tools: List[Dict],
        error_message: str,
    ) -> Optional[str]:
        """
        Heuristic fallback to find a better tool when AI reflection is unavailable.

        Looks for:
        - Tools with "list", "get", "show" in name for listing queries
        - Tools with "manage" or "resource" for resource management
        - Tools that don't require the missing arguments
        """
        query_lower = query.lower()
        error_lower = error_message.lower()

        # If error mentions missing arguments, look for tools that might not need them
        if "missing" in error_lower or "required" in error_lower:
            # For listing/indexing queries, look for management tools
            if any(
                word in query_lower
                for word in ["list", "what", "show", "indexed", "available"]
            ):
                for tool in available_tools:
                    tool_name = tool.get("name", "").lower()
                    if (
                        "manage" in tool_name
                        or "list" in tool_name
                        or "get" in tool_name
                    ):
                        return tool.get("name")

            # For search queries, look for search tools
            if "search" in query_lower:
                for tool in available_tools:
                    tool_name = tool.get("name", "").lower()
                    if "search" in tool_name:
                        return tool.get("name")

        # If attempted tool was "index" but query is about listing, suggest manage_resource
        if attempted_tool == "index" and any(
            word in query_lower for word in ["list", "what", "show", "indexed"]
        ):
            for tool in available_tools:
                tool_name = tool.get("name", "").lower()
                if "manage" in tool_name:
                    return tool.get("name")

        return None
