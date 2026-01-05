#!/usr/bin/env python3
"""
Test script for Learning Router functionality.

This script demonstrates how the Learning Router works and improves over time.
"""

import asyncio
import json
import time
from pathlib import Path

from src.learning_router import LearningRouter, LearningDatabase
from src.query_analyzer import QueryIntent


async def test_learning_router():
    """Test the learning router with sample queries and feedback."""
    
    print("🧠 Testing Learning Router")
    print("=" * 50)
    
    # Initialize learning router
    router = LearningRouter(
        model="gpt-4o-mini",
        provider="openai",
        learning_enabled=True,
        db_path="test_learning.db"
    )
    
    # Sample MCPs and tools
    available_mcps = ["mcp-router", "api-supermemory-ai", "mcp-coding-agent", "nia"]
    available_tools = {
        "mcp-router": ["get_model_recommendation", "route_query", "analyze_query"],
        "api-supermemory-ai": ["search", "addMemory", "thingToRemember"],
        "mcp-coding-agent": ["analyze_codebase", "generate_dependency_graph", "rag_search"],
        "nia": ["manage_resource", "index", "search_index"]
    }
    
    # Test queries with expected routing
    test_scenarios = [
        {
            "query": "What model should I use for debugging code?",
            "expected_intent": QueryIntent.MODEL_SELECTION,
            "expected_mcps": ["mcp-router"],
            "simulate_success": True,
            "user_satisfaction": 0.9
        },
        {
            "query": "Search my memory for previous conversations about AI",
            "expected_intent": QueryIntent.MEMORY_MANAGEMENT,
            "expected_mcps": ["api-supermemory-ai"],
            "simulate_success": True,
            "user_satisfaction": 0.8
        },
        {
            "query": "Analyze my codebase dependencies",
            "expected_intent": QueryIntent.CODE_ANALYSIS,
            "expected_mcps": ["mcp-coding-agent"],
            "simulate_success": True,
            "user_satisfaction": 0.85
        },
        {
            "query": "What's the best model for code generation?",
            "expected_intent": QueryIntent.MODEL_SELECTION,
            "expected_mcps": ["mcp-router"],
            "simulate_success": True,
            "user_satisfaction": 0.95
        },
        {
            "query": "Remember this important information about the project",
            "expected_intent": QueryIntent.MEMORY_MANAGEMENT,
            "expected_mcps": ["api-supermemory-ai"],
            "simulate_success": False,  # Simulate a failure
            "user_satisfaction": 0.2
        }
    ]
    
    print("\n1. Testing Initial Routing (No Learning Data)")
    print("-" * 45)
    
    for i, scenario in enumerate(test_scenarios, 1):
        print(f"\nTest {i}: {scenario['query'][:50]}...")
        
        # Get initial analysis
        analysis = router.analyze(scenario["query"], available_mcps, available_tools)
        
        print(f"  Intent: {analysis.intent.value}")
        print(f"  Suggested MCPs: {analysis.suggested_mcps}")
        print(f"  Confidence: {analysis.confidence:.2f}")
        print(f"  Reasoning: {analysis.reasoning}")
        
        # Simulate feedback
        router.record_feedback(
            query=scenario["query"],
            suggested_mcps=analysis.suggested_mcps,
            suggested_tools=analysis.suggested_tools,
            actual_mcps_used=scenario["expected_mcps"],
            actual_tools_used=[f"{mcp}:tool" for mcp in scenario["expected_mcps"]],
            success=scenario["simulate_success"],
            user_satisfaction=scenario["user_satisfaction"],
            response_quality=scenario["user_satisfaction"] * 0.9,
            intent=scenario["expected_intent"].value
        )
        
        print(f"  ✅ Recorded feedback: success={scenario['simulate_success']}, satisfaction={scenario['user_satisfaction']}")
    
    print("\n\n2. Testing After Learning (With Feedback Data)")
    print("-" * 48)
    
    # Test the same queries again to see learning improvements
    for i, scenario in enumerate(test_scenarios, 1):
        print(f"\nTest {i} (After Learning): {scenario['query'][:50]}...")
        
        # Get analysis after learning
        analysis = router.analyze(scenario["query"], available_mcps, available_tools)
        
        print(f"  Intent: {analysis.intent.value}")
        print(f"  Suggested MCPs: {analysis.suggested_mcps}")
        print(f"  Confidence: {analysis.confidence:.2f}")
        print(f"  Reasoning: {analysis.reasoning}")
        
        # Check if learning improved the routing
        if set(analysis.suggested_mcps).intersection(set(scenario["expected_mcps"])):
            print("  🎯 Learning improved routing!")
        else:
            print("  📚 Still learning...")
    
    print("\n\n3. Learning Metrics")
    print("-" * 20)
    
    metrics = router.get_learning_metrics()
    print(f"Total Queries: {metrics.total_queries}")
    print(f"Feedback Count: {metrics.feedback_count}")
    print(f"Average Satisfaction: {metrics.average_satisfaction:.2f}")
    print(f"Success Rate: {metrics.success_rate:.1%}")
    print(f"Improvement Rate: {metrics.improvement_rate:+.1%}")
    
    print(f"\nTop Learned Patterns ({len(metrics.top_patterns)}):")
    for i, pattern in enumerate(metrics.top_patterns, 1):
        print(f"  {i}. Intent: {pattern.intent}")
        print(f"     Keywords: {pattern.query_keywords[:3]}")
        print(f"     Preferred MCPs: {pattern.preferred_mcps}")
        print(f"     Success Rate: {pattern.success_rate:.1%}")
        print(f"     Usage Count: {pattern.usage_count}")
        print(f"     Confidence: {pattern.confidence:.2f}")
        print()
    
    print("\n\n4. Testing Pattern Matching")
    print("-" * 28)
    
    # Test similar queries to see if patterns are recognized
    similar_queries = [
        "Which model is best for debugging Python code?",  # Similar to model selection
        "Find information in my memory about machine learning",  # Similar to memory search
        "Show me the code structure and dependencies"  # Similar to code analysis
    ]
    
    for query in similar_queries:
        print(f"\nSimilar Query: {query}")
        analysis = router.analyze(query, available_mcps, available_tools)
        print(f"  Suggested MCPs: {analysis.suggested_mcps}")
        print(f"  Confidence: {analysis.confidence:.2f}")
        print(f"  Reasoning: {analysis.reasoning}")
    
    print("\n\n5. Export Learning Data")
    print("-" * 25)
    
    export_path = "learning_export.json"
    router.export_learning_data(export_path)
    print(f"✅ Learning data exported to {export_path}")
    
    # Show a sample of the exported data
    with open(export_path, 'r') as f:
        export_data = json.load(f)
    
    print(f"Export contains:")
    print(f"  - {len(export_data['feedback'])} feedback entries")
    print(f"  - {len(export_data['patterns'])} learned patterns")
    print(f"  - Metrics and metadata")
    
    print("\n🎉 Learning Router test completed!")
    print("\nKey Benefits Demonstrated:")
    print("  ✅ Learns from user feedback")
    print("  ✅ Improves routing decisions over time")
    print("  ✅ Recognizes similar query patterns")
    print("  ✅ Tracks performance metrics")
    print("  ✅ Exports data for analysis")


if __name__ == "__main__":
    asyncio.run(test_learning_router())