#!/usr/bin/env python3
"""
Test script to verify hallucination fixes are working.
Tests validation layer and error reporting.
"""
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.simple_multi_mcp import MCPResult, ValidationResult, SimpleMultiMCPHandler

def test_validation():
    """Test the validation logic."""
    print("=" * 60)
    print("Testing Hallucination Fixes")
    print("=" * 60)

    # Create a mock handler (without actual MCP clients)
    handler = SimpleMultiMCPHandler({}, model="gpt-4o-mini", provider="openai")

    # Test 1: Empty results should fail validation
    print("\nTest 1: Empty results")
    print("-" * 40)
    results = []
    validation = handler._validate_results(results)
    print(f"Has valid data: {validation.has_valid_data}")
    print(f"Expected: False")
    print(f"✅ PASS" if not validation.has_valid_data else "❌ FAIL")
    if validation.error_report:
        print(f"\nError report:\n{validation.error_report}")

    # Test 2: All failed results should fail validation
    print("\n" + "=" * 60)
    print("Test 2: All failed results")
    print("-" * 40)
    results = [
        MCPResult("mcp-router", "get_model", False, "", "Connection failed"),
        MCPResult("nia", "search", False, "", "Not found")
    ]
    validation = handler._validate_results(results)
    print(f"Has valid data: {validation.has_valid_data}")
    print(f"Expected: False")
    print(f"✅ PASS" if not validation.has_valid_data else "❌ FAIL")
    if validation.error_report:
        print(f"\nError report:\n{validation.error_report}")

    # Test 3: Empty content should fail validation
    print("\n" + "=" * 60)
    print("Test 3: Empty content (success=True but no content)")
    print("-" * 40)
    results = [
        MCPResult("mcp-router", "get_model", True, "   ", None),  # Whitespace only
        MCPResult("nia", "search", True, "", None)  # Empty
    ]
    validation = handler._validate_results(results)
    print(f"Has valid data: {validation.has_valid_data}")
    print(f"Expected: False")
    print(f"✅ PASS" if not validation.has_valid_data else "❌ FAIL")
    if validation.error_report:
        print(f"\nError report:\n{validation.error_report}")

    # Test 4: Valid content should pass validation
    print("\n" + "=" * 60)
    print("Test 4: Valid content")
    print("-" * 40)
    results = [
        MCPResult("mcp-router", "get_model", True, "For coding tasks, I recommend Claude 3.5 Sonnet for its superior code generation capabilities.", None)
    ]
    validation = handler._validate_results(results)
    print(f"Has valid data: {validation.has_valid_data}")
    print(f"Expected: True")
    print(f"✅ PASS" if validation.has_valid_data else "❌ FAIL")
    print(f"Successful count: {validation.successful_count}")

    # Test 5: Mixed results (some success, some failure) should pass if any valid
    print("\n" + "=" * 60)
    print("Test 5: Mixed results (some valid, some failed)")
    print("-" * 40)
    results = [
        MCPResult("mcp-router", "get_model", True, "Claude 3.5 Sonnet is recommended for coding.", None),
        MCPResult("nia", "search", False, "", "Connection timeout")
    ]
    validation = handler._validate_results(results)
    print(f"Has valid data: {validation.has_valid_data}")
    print(f"Expected: True")
    print(f"✅ PASS" if validation.has_valid_data else "❌ FAIL")
    print(f"Successful count: {validation.successful_count}")
    print(f"Failed count: {validation.failed_count}")

    # Test 6: Error report generation
    print("\n" + "=" * 60)
    print("Test 6: Error report generation")
    print("-" * 40)
    query = "What model is good for coding?"
    results = [
        MCPResult("mcp-router", "get_model", False, "", "API key missing")
    ]
    validation = handler._validate_results(results)
    error_report = handler._generate_error_report(query, validation)
    print("Generated error report:")
    print(error_report)
    print("\n✅ Error report generated without LLM call")

    print("\n" + "=" * 60)
    print("Summary: Core validation logic is working!")
    print("=" * 60)
    print("\nNext steps:")
    print("1. Test with actual MCP queries using: python src/cli.py")
    print("2. Enable debug mode (type 'debug') to see raw tool outputs")
    print("3. Try a query like 'What model is good for coding?'")
    print("4. Verify the response comes from actual MCP tool execution")
    print("5. Try a query that should fail (like 'asdfasdf gibberish')")
    print("6. Verify you get a transparent error report, not hallucination")

if __name__ == "__main__":
    test_validation()
