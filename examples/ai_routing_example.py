#!/usr/bin/env python3
"""
Example: AI-Powered Routing

Demonstrates how the AI router makes intelligent routing decisions.
"""

import os
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.ai_router import AIRouter

def main():
    """Example of AI routing."""
    
    # Check for API key
    if not os.environ.get("OPENAI_API_KEY") and not os.environ.get("ANTHROPIC_API_KEY"):
        print("⚠️  No API key found. Set OPENAI_API_KEY or ANTHROPIC_API_KEY")
        print("   Falling back to rule-based routing...")
        return
    
    # Initialize AI router
    provider = "openai" if os.environ.get("OPENAI_API_KEY") else "anthropic"
    model = "gpt-4o-mini" if provider == "openai" else "claude-3-5-haiku"
    
    print(f"🤖 Initializing AI Router ({provider}/{model})...")
    router = AIRouter(model=model, provider=provider)
    
    # Example queries
    queries = [
        "What model should I use for debugging code?",
        "Analyze my Flask application's dependencies",
        "Remember that I prefer Python over JavaScript",
        "Help me understand my codebase structure"
    ]
    
    # Available MCPs and tools (simulated)
    available_mcps = ["mcp-router", "mcp-coding-agent", "ai-shortterm-memory"]
    available_tools = {
        "mcp-router": ["route_query", "get_model_recommendation", "list_models"],
        "mcp-coding-agent": ["analyze_codebase", "generate_dependency_graph"],
        "ai-shortterm-memory": ["remember", "recall"]
    }
    
    print("\n" + "="*70)
    print("AI Routing Examples")
    print("="*70 + "\n")
    
    for i, query in enumerate(queries, 1):
        print(f"Query {i}: {query}")
        print("-" * 70)
        
        # Analyze query
        analysis = router.analyze(query, available_mcps, available_tools)
        
        print(f"Intent: {analysis.intent.value}")
        print(f"Confidence: {analysis.confidence:.1%}")
        print(f"Suggested MCPs: {', '.join(analysis.suggested_mcps)}")
        print(f"Suggested Tools: {', '.join(analysis.suggested_tools)}")
        print(f"Reasoning: {analysis.reasoning}")
        print()

if __name__ == "__main__":
    main()





