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
        query_analyzer: Any = None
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

    async def process_query(self, query: str, target_mcps: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Process a multi-MCP query by coordinating between different MCPs.
        """
        mcps_to_call = target_mcps
        if not mcps_to_call:
            mcps_to_call = self._suggest_mcps(query)
            
        if not mcps_to_call:
            return {
                "success": False,
                "error": "No relevant MCPs found.",
                "summary": "I'm sorry, I couldn't find any relevant tools."
            }

        results = []
        for mcp_name in mcps_to_call:
            if mcp_name not in self.mcp_clients:
                continue
                
            client = self.mcp_clients[mcp_name]
            tool_name = await self._suggest_tool(query, mcp_name, [t.name for t in client.tools], client)
            if not tool_name:
                continue
                
            args = await self._generate_args(query, mcp_name, tool_name, client)
            
            try:
                response = await client.call_tool(tool_name, args)
                results.append(MCPResult(
                    mcp_name=mcp_name,
                    tool_name=tool_name,
                    success=response.success,
                    content=response.content if response.success else "",
                    error=response.error if not response.success else None
                ))
            except Exception as e:
                results.append(MCPResult(mcp_name, tool_name, False, "", str(e)))

        summary = await self._summarize_results(query, results)
        
        return {
            "success": any(r.success for r in results) if results else False,
            "mode": "simple_multi_mcp",
            "mcps_called": mcps_to_call,
            "results": [
                {"mcp": r.mcp_name, "tool": r.tool_name, "success": r.success, "content": r.content} 
                for r in results
            ],
            "summary": summary
        }

    def _suggest_mcps(self, query: str) -> List[str]:
        query_lower = query.lower()
        suggested = []
        mapping = {
            "mcp-router": ["model", "recommend", "routing", "gpt", "claude"],
            "api-supermemory-ai": ["memory", "remember", "supermemory", "history", "recall"],
            "mcp-coding-agent": ["code", "analyze", "source", "dependency"],
            "nia": ["nia", "index", "codebase"],
            "MCP_DOCKER": ["github", "docker", "repo"]
        }
        for mcp, keywords in mapping.items():
            if any(k in query_lower for k in keywords) and mcp in self.mcp_clients:
                suggested.append(mcp)
        return suggested

    async def _suggest_tool(self, query: str, mcp_name: str, tool_names: List[str], client: Any = None) -> Optional[str]:
        """
        Use LLM to intelligently select the best tool based on query intent.
        Uses a light model (gpt-4o-mini) for fast, cost-effective decisions.
        """
        if not tool_names:
            return None
        
        if len(tool_names) == 1:
            return tool_names[0]
        
        tool_descriptions = {}
        if client and hasattr(client, 'tools'):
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

Select the MOST appropriate tool for this query. Return ONLY the tool name, nothing else."""
            
            try:
                response = self.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": "You are a tool selection assistant. Return only the tool name."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.1,
                    max_tokens=50
                )
                
                selected = response.choices[0].message.content.strip()
                selected = selected.strip('"').strip("'")
                selected = selected.split()[0] if selected else None
                
                if selected and selected in tool_names:
                    return selected
            except Exception as e:
                logger.debug(f"LLM tool selection failed: {e}")
        
        # Fallback to defaults
        defaults = {
            "mcp-router": "get_model_recommendation",
            "api-supermemory-ai": "search",
            "nia": "manage_resource",
            "MCP_DOCKER": "list_commits"
        }
        if mcp_name in defaults and defaults[mcp_name] in tool_names:
            return defaults[mcp_name]
        
        return tool_names[0] if tool_names else None

    async def _generate_args(self, query: str, mcp_name: str, tool_name: str, client: Any = None) -> Dict[str, Any]:
        """
        Use LLM to intelligently generate tool arguments based on query.
        Uses a light model (gpt-4o-mini) for fast, cost-effective generation.
        """
        tool_schema = None
        if client and hasattr(client, 'tools'):
            for tool in client.tools:
                if tool.name == tool_name:
                    tool_schema = tool.inputSchema if hasattr(tool, 'inputSchema') else None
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
                    response_format={"type": "json_object"}
                )
                
                args = json.loads(response.choices[0].message.content)
                if tool_name == "manage_resource" and mcp_name == "nia" and "action" not in args:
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

    async def _summarize_results(self, query: str, results: List[MCPResult]) -> str:
        if not self.client: 
            return "I processed your request but cannot summarize without an LLM."
        
        context_lines = []
        for r in results:
            context_lines.append(f"Source: {r.mcp_name}, Status: {'OK' if r.success else r.error}\nContent: {r.content[:1000]}")
        
        context_str = "\n\n".join(context_lines)
        prompt = f"""User asked: "{query}"

Tools gathered:
{context_str}

Provide a natural, human-like response. Synthesize the info. Don't mention tool names unless necessary."""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": "You are a helpful assistant."},
                          {"role": "user", "content": prompt}]
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            return f"Error summarizing: {e}"

