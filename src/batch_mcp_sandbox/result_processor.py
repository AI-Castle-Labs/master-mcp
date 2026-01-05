"""
Result aggregation and agent interface for batch MCP processing
"""
from typing import Any, Dict, List
from collections import defaultdict
from .batch_models import (
    AggregatedResults, AgentContext, CallResult, BatchResults
)


class ResultAggregator:
    """
    Aggregates and processes batch execution results
    """

    def aggregate_results(self, raw_results: Dict[str, Any]) -> AggregatedResults:
        """Process and correlate results from batch execution"""

        # Extract execution summary and detailed results
        execution_summary = raw_results.get("execution_summary", {})
        detailed_results = raw_results.get("detailed_results", {})

        # Convert to CallResult objects
        call_results = []
        for call_id, result_data in detailed_results.items():
            call_results.append(CallResult(
                call_id=call_id,
                success=result_data.get("success", False),
                result=result_data.get("result"),
                error=result_data.get("error"),
                execution_time=result_data.get("execution_time", 0.0)
            ))

        # Group results by MCP
        results_by_mcp = self._group_by_mcp(detailed_results)

        # Extract key findings
        key_findings = self._extract_key_findings(call_results, execution_summary)

        # Identify patterns and correlations
        correlations = self._identify_correlations(call_results)

        # Generate recommendations
        recommendations = self._generate_recommendations(
            call_results,
            execution_summary
        )

        # Generate summary
        summary = self._generate_summary(execution_summary, key_findings)

        return AggregatedResults(
            summary=summary,
            key_findings=key_findings,
            results_by_mcp=results_by_mcp,
            correlations=correlations,
            recommendations=recommendations
        )

    def _group_by_mcp(
        self,
        detailed_results: Dict[str, Any]
    ) -> Dict[str, List[CallResult]]:
        """Group results by MCP server"""
        grouped = defaultdict(list)

        for call_id, result_data in detailed_results.items():
            call_info = result_data.get("call", {})
            mcp_name = call_info.get("mcp_name", "unknown")

            call_result = CallResult(
                call_id=call_id,
                success=result_data.get("success", False),
                result=result_data.get("result"),
                error=result_data.get("error")
            )

            grouped[mcp_name].append(call_result)

        return dict(grouped)

    def _extract_key_findings(
        self,
        call_results: List[CallResult],
        execution_summary: Dict[str, Any]
    ) -> List[str]:
        """Extract key findings from results"""
        findings = []

        total_calls = execution_summary.get("total_calls", 0)
        successful_calls = execution_summary.get("successful_calls", 0)
        failed_calls = execution_summary.get("failed_calls", 0)
        success_rate = execution_summary.get("success_rate", 0)

        findings.append(
            f"Executed {total_calls} tool calls with {success_rate:.1f}% success rate"
        )

        if failed_calls > 0:
            findings.append(f"{failed_calls} calls failed and require attention")

        # Analyze errors
        error_types = defaultdict(int)
        for result in call_results:
            if not result.success and result.error:
                error_types[result.error] += 1

        if error_types:
            most_common_error = max(error_types.items(), key=lambda x: x[1])
            findings.append(
                f"Most common error: '{most_common_error[0]}' ({most_common_error[1]} occurrences)"
            )

        return findings

    def _identify_correlations(
        self,
        call_results: List[CallResult]
    ) -> List[Dict[str, Any]]:
        """Identify patterns and correlations in results"""
        correlations = []

        # Check for patterns in successful vs failed calls
        successful = [r for r in call_results if r.success]
        failed = [r for r in call_results if not r.success]

        if len(successful) > 0 and len(failed) > 0:
            correlations.append({
                "type": "success_pattern",
                "description": f"{len(successful)} calls succeeded while {len(failed)} failed",
                "insight": "Review failed calls for common issues"
            })

        return correlations

    def _generate_recommendations(
        self,
        call_results: List[CallResult],
        execution_summary: Dict[str, Any]
    ) -> List[str]:
        """Generate actionable recommendations"""
        recommendations = []

        failed_calls = execution_summary.get("failed_calls", 0)
        success_rate = execution_summary.get("success_rate", 0)

        if success_rate < 100:
            recommendations.append(
                "Review failed calls and implement error handling improvements"
            )

        if failed_calls > len(call_results) * 0.5:
            recommendations.append(
                "High failure rate detected - investigate MCP connectivity and configuration"
            )

        return recommendations

    def _generate_summary(
        self,
        execution_summary: Dict[str, Any],
        key_findings: List[str]
    ) -> str:
        """Generate executive summary"""
        total_calls = execution_summary.get("total_calls", 0)
        successful_calls = execution_summary.get("successful_calls", 0)
        execution_time = execution_summary.get("execution_time", "unknown")
        strategy = execution_summary.get("strategy", "unknown")

        summary_parts = [
            f"Batch execution completed using {strategy} strategy.",
            f"Processed {total_calls} calls in {execution_time}.",
            f"Successfully completed {successful_calls} calls."
        ]

        return " ".join(summary_parts)


class AgentInterface:
    """
    Provides processed results to coding agents in optimal format
    """

    def __init__(self, aggregator: ResultAggregator = None):
        self.aggregator = aggregator or ResultAggregator()

    def provide_context(
        self,
        agent_type: str,
        raw_results: Dict[str, Any]
    ) -> AgentContext:
        """Format results specifically for the agent type"""

        # First aggregate the results
        aggregated = self.aggregator.aggregate_results(raw_results)

        # Format based on agent type
        if agent_type == "coding":
            return self._format_for_coding_agent(aggregated)
        elif agent_type == "analysis":
            return self._format_for_analysis_agent(aggregated)
        elif agent_type == "testing":
            return self._format_for_testing_agent(aggregated)
        else:
            return self._format_generic(aggregated)

    def _format_for_coding_agent(
        self,
        aggregated: AggregatedResults
    ) -> AgentContext:
        """Format results for coding agents with focus on code-related information"""

        formatted_results = {
            "summary": aggregated.summary,
            "successful_calls": self._extract_successful_results(aggregated),
            "failed_calls": self._extract_failed_results(aggregated),
            "by_mcp": {
                mcp_name: [
                    {"call_id": r.call_id, "result": r.result}
                    for r in results
                ]
                for mcp_name, results in aggregated.results_by_mcp.items()
            }
        }

        actionable_insights = [
            "All MCP results are available for code generation and analysis",
            *aggregated.recommendations
        ]

        return AgentContext(
            agent_type="coding",
            formatted_results=formatted_results,
            summary=aggregated.summary,
            actionable_insights=actionable_insights,
            metadata={"correlations": aggregated.correlations}
        )

    def _format_for_analysis_agent(
        self,
        aggregated: AggregatedResults
    ) -> AgentContext:
        """Format results for analysis agents with focus on insights"""

        formatted_results = {
            "summary": aggregated.summary,
            "key_findings": aggregated.key_findings,
            "correlations": aggregated.correlations,
            "results_by_mcp": {
                mcp_name: len(results)
                for mcp_name, results in aggregated.results_by_mcp.items()
            }
        }

        actionable_insights = [
            f"Analyzed {len(aggregated.key_findings)} key findings",
            *aggregated.recommendations
        ]

        return AgentContext(
            agent_type="analysis",
            formatted_results=formatted_results,
            summary=aggregated.summary,
            actionable_insights=actionable_insights
        )

    def _format_for_testing_agent(
        self,
        aggregated: AggregatedResults
    ) -> AgentContext:
        """Format results for testing agents with focus on validation"""

        formatted_results = {
            "summary": aggregated.summary,
            "successful_calls": len(self._extract_successful_results(aggregated)),
            "failed_calls": len(self._extract_failed_results(aggregated)),
            "failures": self._extract_failed_results(aggregated)
        }

        actionable_insights = [
            "Review test coverage based on MCP call results",
            *aggregated.recommendations
        ]

        return AgentContext(
            agent_type="testing",
            formatted_results=formatted_results,
            summary=aggregated.summary,
            actionable_insights=actionable_insights
        )

    def _format_generic(self, aggregated: AggregatedResults) -> AgentContext:
        """Generic formatting for unknown agent types"""

        formatted_results = {
            "summary": aggregated.summary,
            "key_findings": aggregated.key_findings,
            "recommendations": aggregated.recommendations
        }

        return AgentContext(
            agent_type="generic",
            formatted_results=formatted_results,
            summary=aggregated.summary,
            actionable_insights=aggregated.recommendations
        )

    def _extract_successful_results(
        self,
        aggregated: AggregatedResults
    ) -> List[Dict[str, Any]]:
        """Extract successful call results"""
        successful = []

        for mcp_name, results in aggregated.results_by_mcp.items():
            for result in results:
                if result.success:
                    successful.append({
                        "mcp": mcp_name,
                        "call_id": result.call_id,
                        "result": result.result
                    })

        return successful

    def _extract_failed_results(
        self,
        aggregated: AggregatedResults
    ) -> List[Dict[str, Any]]:
        """Extract failed call results"""
        failed = []

        for mcp_name, results in aggregated.results_by_mcp.items():
            for result in results:
                if not result.success:
                    failed.append({
                        "mcp": mcp_name,
                        "call_id": result.call_id,
                        "error": result.error
                    })

        return failed
