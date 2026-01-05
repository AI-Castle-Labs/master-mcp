import asyncio
import logging
import json
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

try:
    import nest_asyncio

    nest_asyncio.apply()
except ImportError:
    pass

from src.mcp_client import MCPClient

logger = logging.getLogger(__name__)


@dataclass
class MCPResult:
    mcp_name: str
    tool_name: str
    success: bool
    content: str
    error: Optional[str] = None


@dataclass
class ValidationResult:
    """Result of validating MCP execution results."""

    has_valid_data: bool
    successful_count: int
    failed_count: int
    empty_count: int
    error_report: Optional[str] = None
    successful_results: Optional[List[MCPResult]] = None


class SimpleMultiMCPHandler:
    """
    A simple handler for multi-MCP queries that uses a single generalist agent.
    It directly calls MCP tools and summarizes the results.
    """

    def __init__(
        self,
        mcp_clients: Dict[str, Any],
        model: str = "gpt-4o",
        provider: str = "openai",
        query_analyzer: Any = None,
    ):
        self.mcp_clients = mcp_clients
        self.model = model
        self.provider = provider
        self.analyzer = query_analyzer
        self.client = None
        self._initialize_client()

    def _initialize_client(self):
        """Initialize the OpenAI or Anthropic client."""
        if self.provider == "openai":
            from openai import OpenAI
            import os

            api_key = os.environ.get("OPENAI_API_KEY")
            if api_key:
                self.client = OpenAI(api_key=api_key)
        elif self.provider == "anthropic":
            from anthropic import Anthropic
            import os

            api_key = os.environ.get("ANTHROPIC_API_KEY")
            if api_key:
                self.client = Anthropic(api_key=api_key)

    async def process_query(
        self, query: str, target_mcps: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Process a multi-MCP query by coordinating between different MCPs.
        """
        # Step 1: Determine which MCPs to call (with confidence)
        if target_mcps:
            mcps_to_call = target_mcps
            mcp_confidence = 1.0  # User specified, 100% confident
        else:
            mcps_to_call, mcp_confidence = self._suggest_mcps(query)

        if not mcps_to_call:
            return {
                "success": False,
                "error": "No relevant MCPs found.",
                "summary": "I'm sorry, I couldn't find any relevant tools.",
                "confidence": {"mcp_selection": 0.0, "overall": 0.0},
            }

        # Step 2: Call tools on each selected MCP (tracking confidence)
        results = []
        tool_confidences = []

        for mcp_name in mcps_to_call:
            if mcp_name not in self.mcp_clients:
                continue

            client = self.mcp_clients[mcp_name]

            # Select tool with confidence
            tool_name, tool_confidence = await self._suggest_tool(
                query, mcp_name, [t.name for t in client.tools], client
            )
            tool_confidences.append(tool_confidence)

            if not tool_name:
                logger.warning(
                    f"No tool selected for {mcp_name} (confidence: {tool_confidence:.2f})"
                )
                results.append(
                    MCPResult(
                        mcp_name=mcp_name,
                        tool_name="",
                        success=False,
                        content="",
                        error=f"No appropriate tool found (confidence: {tool_confidence:.2f})",
                    )
                )
                continue

            args = await self._generate_args(query, mcp_name, tool_name, client)
            logger.info(
                f"Calling {mcp_name}.{tool_name} (confidence: {tool_confidence:.2f}) with args: {args}"
            )

            try:
                response = await client.call_tool(tool_name, args)
                logger.info(
                    f"Response from {mcp_name}.{tool_name}: success={response.success}, content_length={len(response.content) if response.content else 0}"
                )
                results.append(
                    MCPResult(
                        mcp_name=mcp_name,
                        tool_name=tool_name,
                        success=response.success,
                        content=response.content if response.success else "",
                        error=response.error if not response.success else None,
                    )
                )
            except Exception as e:
                logger.error(f"Error calling {mcp_name}.{tool_name}: {e}")
                results.append(MCPResult(mcp_name, tool_name, False, "", str(e)))

        # VALIDATION: Check if we have actual data before calling LLM
        validation = self._validate_results(results)

        if validation.has_valid_data:
            # Only call LLM when we have real data to summarize
            summary = await self._summarize_results(
                query, validation.successful_results
            )
        else:
            # Return transparent error report (NO LLM call)
            summary = self._generate_error_report(query, validation)

        # Calculate confidence metrics
        min_tool_confidence = min(tool_confidences) if tool_confidences else 0.0
        avg_tool_confidence = (
            sum(tool_confidences) / len(tool_confidences) if tool_confidences else 0.0
        )
        overall_confidence = (mcp_confidence + min_tool_confidence) / 2

        return {
            "success": validation.has_valid_data,  # Based on validation, not any()
            "mode": "simple_multi_mcp",
            "mcps_called": mcps_to_call,
            "confidence": {
                "mcp_selection": mcp_confidence,
                "tool_selection_min": min_tool_confidence,
                "tool_selection_avg": avg_tool_confidence,
                "overall": overall_confidence,
            },
            "validation": {
                "has_valid_data": validation.has_valid_data,
                "successful_count": validation.successful_count,
                "failed_count": validation.failed_count,
                "empty_count": validation.empty_count,
            },
            "results": [
                {
                    "mcp": r.mcp_name,
                    "tool": r.tool_name,
                    "success": r.success,
                    "content": r.content,
                }
                for r in results
            ],
            "summary": summary,
        }

    def _suggest_mcps(self, query: str) -> tuple[List[str], float]:
        """
        Suggest MCPs with confidence score.

        Returns:
            (suggested_mcps, confidence_score) where confidence is:
                0.9 = AI selected MCPs
                0.5 = Keyword match
                0.2 = Fallback to all MCPs
        """
        suggested = []

        # PRIMARY: Use AI to intelligently select MCPs
        if self.client:
            try:
                mcp_list = list(self.mcp_clients.keys())
                mcp_info = []
                for mcp_name in mcp_list:
                    client = self.mcp_clients[mcp_name]
                    tool_names = (
                        [t.name for t in client.tools[:3]]
                        if hasattr(client, "tools")
                        else []
                    )
                    tool_descriptions = (
                        [t.description or t.name for t in client.tools[:3]]
                        if hasattr(client, "tools")
                        else []
                    )
                    mcp_info.append(f"- {mcp_name}: {', '.join(tool_names)}")

                prompt = f"""Given the user query: "{query}"

Available MCPs and their tools:
{chr(10).join(mcp_info)}

Your task: Select the MOST relevant MCP(s) for this query.

CRITICAL INSTRUCTIONS:
1. ONLY select MCPs that are DIRECTLY relevant to the query
2. Do NOT select an MCP unless you are confident it can help
3. If NO MCPs are clearly relevant, return "NONE"
4. Return 1-3 MCPs maximum (prefer fewer, more specific selections)
5. Do NOT make assumptions about what the user wants

Examples:
- Query "What model for debugging?" → "mcp-router" (ONLY this one)
- Query "Search my memory" → "api-supermemory-ai" (ONLY this one)
- Query "Hello" → "NONE" (no relevant MCP)

Return ONLY the MCP names as comma-separated list, or "NONE" if no relevant MCPs."""

                response = self.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {
                            "role": "system",
                            "content": "You are an MCP selection assistant. Be conservative - only select MCPs that are clearly relevant. Return 'NONE' if uncertain.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.1,
                    max_tokens=100,
                )

                selected = response.choices[0].message.content.strip()
                suggested = [
                    mcp.strip()
                    for mcp in selected.split(",")
                    if mcp.strip() in self.mcp_clients
                ]

                if suggested:
                    logger.info(f"AI selected MCPs: {suggested} (confidence: 0.9)")
                    return suggested, 0.9
            except Exception as e:
                logger.debug(
                    f"AI MCP selection failed, falling back to keyword matching: {e}"
                )

        # FALLBACK: Use keyword matching
        query_lower = query.lower()
        mapping = {
            "mcp-router": ["model", "recommend", "routing", "gpt", "claude"],
            "api-supermemory-ai": [
                "memory",
                "remember",
                "supermemory",
                "history",
                "recall",
            ],
            "mcp-coding-agent": ["code", "analyze", "source", "dependency"],
            "nia": ["nia", "index", "codebase"],
            "MCP_DOCKER": ["github", "docker", "repo"],
            "master-mcp": ["mcp", "master", "orchestrate"],
            "mcp-playwright": ["playwright", "browser", "automation", "web", "scrape"],
            "memory": ["memory", "remember", "context"],
        }
        for mcp, keywords in mapping.items():
            if any(k in query_lower for k in keywords) and mcp in self.mcp_clients:
                suggested.append(mcp)

        if suggested:
            logger.info(f"Keyword matched MCPs: {suggested} (confidence: 0.5)")
            return suggested, 0.5

        # LAST RESORT: Return all available MCPs
        suggested = list(self.mcp_clients.keys())
        logger.info(
            f"No specific match, using all {len(suggested)} MCPs (confidence: 0.2)"
        )
        return suggested, 0.2

    async def _suggest_tool(
        self, query: str, mcp_name: str, tool_names: List[str], client: Any = None
    ) -> tuple[Optional[str], float]:
        """
        Use LLM to intelligently select the best tool based on query intent.
        Uses a light model (gpt-4o-mini) for fast, cost-effective decisions.

        Returns:
            (tool_name, confidence_score) where confidence is:
                1.0 = Only one tool available
                0.85 = AI selected tool
                0.6 = Default tool for MCP
                0.3 = First tool (fallback)
        """
        if not tool_names:
            return None, 0.0

        if len(tool_names) == 1:
            return tool_names[0], 1.0

        tool_descriptions = {}
        if client and hasattr(client, "tools"):
            for tool in client.tools:
                if tool.name in tool_names:
                    tool_descriptions[tool.name] = tool.description or tool.name

        tools_info = []
        for tool_name in tool_names:
            desc = tool_descriptions.get(tool_name, tool_name)
            tools_info.append(f"- {tool_name}: {desc}")

        tools_context = "\n".join(tools_info)

        if self.client:
            prompt = f"""Given the user query: "{query}"

Available tools in {mcp_name}:
{tools_context}

Your task: Select the MOST appropriate tool for this query.

CRITICAL INSTRUCTIONS:
1. ONLY select a tool if you are confident it matches the query intent
2. If NO tools clearly match, return "NONE"
3. Consider the tool descriptions carefully
4. Do NOT guess or assume tool functionality

Return ONLY the tool name, or "NONE" if no appropriate tool exists."""

            try:
                response = self.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {
                            "role": "system",
                            "content": "You are a tool selection assistant. Be conservative - only select tools that clearly match. Return 'NONE' if uncertain.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.1,
                    max_tokens=50,
                )

                selected = response.choices[0].message.content.strip()
                selected = selected.strip('"').strip("'")
                selected = selected.split()[0] if selected else None

                if selected and selected in tool_names:
                    return selected, 0.85
            except Exception as e:
                logger.debug(f"LLM tool selection failed: {e}")

        # Fallback to defaults
        defaults = {
            "mcp-router": "get_model_recommendation",
            "api-supermemory-ai": "search",
            "nia": "manage_resource",
            "MCP_DOCKER": "list_commits",
        }
        if mcp_name in defaults and defaults[mcp_name] in tool_names:
            return defaults[mcp_name], 0.6

        return (tool_names[0], 0.3) if tool_names else (None, 0.0)

    async def _generate_args(
        self, query: str, mcp_name: str, tool_name: str, client: Any = None
    ) -> Dict[str, Any]:
        """
        Use LLM to intelligently generate tool arguments based on query.
        Uses a light model (gpt-4o-mini) for fast, cost-effective generation.
        """
        # PRIORITY: Use hardcoded fallbacks for tools with known reliable defaults
        # This prevents LLM hallucination of invalid enum values
        if tool_name == "manage_resource" and mcp_name == "nia":
            return {"action": "list"}
        if tool_name == "get_model_recommendation":
            return {"query": query, "strategy": "balanced"}
        if tool_name == "search" and mcp_name == "api-supermemory-ai":
            return {"informationToGet": query}

        tool_schema = None
        if client and hasattr(client, "tools"):
            for tool in client.tools:
                if tool.name == tool_name:
                    tool_schema = (
                        tool.inputSchema if hasattr(tool, "inputSchema") else None
                    )
                    break

        if self.client:
            schema_info = ""
            if tool_schema:
                schema_info = f"\n\nTool expects this schema:\n{json.dumps(tool_schema, indent=2)}"

            prompt = f"""Given the user query: "{query}"

Generate a JSON dictionary of arguments for the tool '{tool_name}' on MCP '{mcp_name}'.{schema_info}

IMPORTANT: Only generate arguments for THIS SPECIFIC TOOL ('{tool_name}'), not for other tools.

Examples:
- If tool is 'search': {{"query": "search term"}} or {{"informationToGet": "search term"}}
- If tool is 'manage_resource': {{"action": "list"}}
- If tool is 'get_model_recommendation': {{"query": "model question", "strategy": "balanced"}}

Return ONLY the JSON arguments object, no other text."""

            try:
                response = self.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[{"role": "user", "content": prompt}],
                    response_format={"type": "json_object"},
                )

                args = json.loads(response.choices[0].message.content)

                # VALIDATION: Strip unknown arguments that aren't in the tool schema
                # This prevents LLM hallucination of non-existent parameters
                if tool_schema and "properties" in tool_schema:
                    valid_keys = set(tool_schema["properties"].keys())
                    invalid_keys = [k for k in args.keys() if k not in valid_keys]
                    if invalid_keys:
                        logger.warning(
                            f"Stripping invalid args for {mcp_name}.{tool_name}: {invalid_keys}"
                        )
                        args = {k: v for k, v in args.items() if k in valid_keys}

                if (
                    tool_name == "manage_resource"
                    and mcp_name == "nia"
                    and "action" not in args
                ):
                    args["action"] = "list"
                return args
            except Exception as e:
                logger.debug(f"LLM arg generation failed: {e}")

        # Fallback
        if tool_name == "get_model_recommendation":
            return {"query": query, "strategy": "balanced"}
        if tool_name == "search" and mcp_name == "api-supermemory-ai":
            return {"informationToGet": query}
        if tool_name == "manage_resource" and mcp_name == "nia":
            return {"action": "list"}
        return {"query": query}

    def _validate_results(self, results: List[MCPResult]) -> ValidationResult:
        """
        Validate if results contain actual data worth summarizing.

        Returns ValidationResult indicating if LLM summarization should proceed.
        """
        if not results:
            return ValidationResult(
                has_valid_data=False,
                successful_count=0,
                failed_count=0,
                empty_count=0,
                error_report="No MCP tools were executed.",
                successful_results=[],
            )

        successful_results = []
        failed_results = []
        empty_results = []

        for result in results:
            if result.success:
                # Check if content is actually meaningful
                content = result.content.strip() if result.content else ""
                if content and len(content) > 10:  # Minimum threshold
                    successful_results.append(result)
                else:
                    empty_results.append(result)
            else:
                failed_results.append(result)

        has_valid_data = len(successful_results) > 0

        # Build error report if no valid data
        error_report = None
        if not has_valid_data:
            error_parts = []
            error_parts.append("No valid data was retrieved from any MCP tools.")

            # List attempted MCPs
            attempted_mcps = list(set(r.mcp_name for r in results))
            error_parts.append(f"\nAttempted MCPs: {', '.join(attempted_mcps)}")

            # Detail failures
            if failed_results:
                error_parts.append(f"\n\nFailed tool calls ({len(failed_results)}):")
                for r in failed_results:
                    error_parts.append(f"  - {r.mcp_name}.{r.tool_name}: {r.error}")

            # Detail empty responses
            if empty_results:
                error_parts.append(f"\n\nEmpty responses ({len(empty_results)}):")
                for r in empty_results:
                    error_parts.append(
                        f"  - {r.mcp_name}.{r.tool_name}: Returned no content"
                    )

            error_report = "\n".join(error_parts)

        return ValidationResult(
            has_valid_data=has_valid_data,
            successful_count=len(successful_results),
            failed_count=len(failed_results),
            empty_count=len(empty_results),
            error_report=error_report,
            successful_results=successful_results,
        )

    def _generate_error_report(self, query: str, validation: ValidationResult) -> str:
        """
        Generate a transparent error report when no valid data exists.
        Does NOT call LLM - returns structured human-readable report.
        """
        report_parts = []
        report_parts.append(f"Unable to answer query: '{query}'")
        report_parts.append(f"\n{validation.error_report}")

        # Add suggestions for user
        report_parts.append("\n\nPossible reasons:")
        report_parts.append("  - No relevant MCP tools were found for this query")
        report_parts.append("  - The selected tools failed to execute")
        report_parts.append("  - The tools returned empty responses")

        report_parts.append("\n\nSuggestions:")
        report_parts.append("  - Rephrase your query to be more specific")
        report_parts.append(
            "  - Check if the relevant MCP servers are connected (use 'list' command)"
        )
        report_parts.append("  - Try querying a specific MCP directly")
        report_parts.append("  - Use 'debug' mode to see raw tool outputs")

        return "\n".join(report_parts)

    async def _summarize_results(self, query: str, results: List[MCPResult]) -> str:
        if not self.client:
            # Provide raw results when no LLM is available
            if not results:
                return "No results found."
            result_texts = []
            for r in results:
                if r.success:
                    result_texts.append(
                        f"[{r.mcp_name}.{r.tool_name}] {r.content[:500]}"
                    )
                else:
                    result_texts.append(
                        f"[{r.mcp_name}.{r.tool_name}] Error: {r.error}"
                    )
            return "\n\n".join(result_texts)

        if not results:
            return "I couldn't find any relevant information from the available tools."

        context_lines = []
        for r in results:
            context_lines.append(
                f"Tool: {r.mcp_name}.{r.tool_name}\nStatus: {'Success' if r.success else f'Failed: {r.error}'}\nData: {r.content[:2000]}"
            )

        context_str = "\n\n".join(context_lines)
        prompt = f"""User asked: "{query}"

Here are the ACTUAL results from the tools that were called:

{context_str}

CRITICAL INSTRUCTIONS FOR YOUR RESPONSE:
1. Base your response ONLY on the data provided above
2. Do NOT make up, infer, or fabricate any information
3. Do NOT add information from your training data
4. If the data doesn't answer the question, SAY SO explicitly
5. Quote or reference the actual data in your response
6. If results are unclear or incomplete, state that clearly

IMPORTANT: You are a SUMMARIZER, not a GENERATOR. Your job is to accurately reflect
what the tools returned, nothing more. If the tool results don't answer the user's
question, tell them that directly instead of trying to answer from your own knowledge.

Provide a natural, helpful response that ONLY uses the actual information from the tool results."""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a tool result summarizer. Your ONLY job is to summarize what the tools returned. NEVER add information from outside the tool results. If tools don't answer the question, say so clearly. Do not be helpful by adding your own knowledge.",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,  # Very low temperature to prevent hallucination
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"Error summarizing results: {e}")
            # Fallback to raw results
            return "\n\n".join(
                [
                    f"[{r.mcp_name}.{r.tool_name}] {r.content[:500] if r.success else r.error}"
                    for r in results
                ]
            )
