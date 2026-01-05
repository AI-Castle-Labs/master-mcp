#!/usr/bin/env python3
"""
Learning Router - AI-powered router that learns from user feedback and success patterns.

This router builds on top of AIRouter and adds:
- User feedback learning
- Success pattern recognition
- Personalized routing preferences
- Adaptive confidence scoring
- Historical performance tracking
"""

import json
import os
import time
from typing import List, Dict, Optional, Any, Tuple
from dataclasses import dataclass, asdict
from pathlib import Path
import logging
import sqlite3
from collections import defaultdict, Counter
import statistics

from src.ai_router import AIRouter
from src.query_analyzer import QueryIntent, QueryAnalysis

logger = logging.getLogger(__name__)


@dataclass
class RoutingFeedback:
    """User feedback on routing decisions."""
    query: str
    suggested_mcps: List[str]
    suggested_tools: List[str]
    actual_mcps_used: List[str]
    actual_tools_used: List[str]
    user_satisfaction: float  # 0.0 to 1.0
    success: bool
    response_quality: float  # 0.0 to 1.0
    timestamp: float
    intent: str
    reasoning: str = ""


@dataclass
class RoutingPattern:
    """Learned routing pattern."""
    query_keywords: List[str]
    intent: str
    preferred_mcps: List[str]
    preferred_tools: List[str]
    confidence: float
    success_rate: float
    usage_count: int
    last_used: float


@dataclass
class LearningMetrics:
    """Metrics for learning performance."""
    total_queries: int
    feedback_count: int
    average_satisfaction: float
    success_rate: float
    improvement_rate: float  # How much better we're getting over time
    top_patterns: List[RoutingPattern]


class LearningDatabase:
    """SQLite database for storing learning data."""
    
    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = str(Path.home() / ".master-mcp" / "learning.db")
        
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_database()
    
    def _init_database(self):
        """Initialize the learning database."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS routing_feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT NOT NULL,
                    suggested_mcps TEXT NOT NULL,
                    suggested_tools TEXT NOT NULL,
                    actual_mcps_used TEXT NOT NULL,
                    actual_tools_used TEXT NOT NULL,
                    user_satisfaction REAL NOT NULL,
                    success INTEGER NOT NULL,
                    response_quality REAL NOT NULL,
                    timestamp REAL NOT NULL,
                    intent TEXT NOT NULL,
                    reasoning TEXT
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS routing_patterns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query_keywords TEXT NOT NULL,
                    intent TEXT NOT NULL,
                    preferred_mcps TEXT NOT NULL,
                    preferred_tools TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    success_rate REAL NOT NULL,
                    usage_count INTEGER NOT NULL,
                    last_used REAL NOT NULL,
                    UNIQUE(query_keywords, intent)
                )
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_feedback_timestamp 
                ON routing_feedback(timestamp)
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_patterns_intent 
                ON routing_patterns(intent)
            """)
    
    def store_feedback(self, feedback: RoutingFeedback):
        """Store routing feedback."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO routing_feedback (
                    query, suggested_mcps, suggested_tools, actual_mcps_used,
                    actual_tools_used, user_satisfaction, success, response_quality,
                    timestamp, intent, reasoning
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                feedback.query,
                json.dumps(feedback.suggested_mcps),
                json.dumps(feedback.suggested_tools),
                json.dumps(feedback.actual_mcps_used),
                json.dumps(feedback.actual_tools_used),
                feedback.user_satisfaction,
                int(feedback.success),
                feedback.response_quality,
                feedback.timestamp,
                feedback.intent,
                feedback.reasoning
            ))
    
    def get_recent_feedback(self, days: int = 30) -> List[RoutingFeedback]:
        """Get recent feedback for learning."""
        cutoff = time.time() - (days * 24 * 3600)
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT * FROM routing_feedback 
                WHERE timestamp > ? 
                ORDER BY timestamp DESC
            """, (cutoff,))
            
            feedback_list = []
            for row in cursor.fetchall():
                feedback_list.append(RoutingFeedback(
                    query=row[1],
                    suggested_mcps=json.loads(row[2]),
                    suggested_tools=json.loads(row[3]),
                    actual_mcps_used=json.loads(row[4]),
                    actual_tools_used=json.loads(row[5]),
                    user_satisfaction=row[6],
                    success=bool(row[7]),
                    response_quality=row[8],
                    timestamp=row[9],
                    intent=row[10],
                    reasoning=row[11] or ""
                ))
            
            return feedback_list
    
    def store_pattern(self, pattern: RoutingPattern):
        """Store or update a routing pattern."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO routing_patterns (
                    query_keywords, intent, preferred_mcps, preferred_tools,
                    confidence, success_rate, usage_count, last_used
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                json.dumps(sorted(pattern.query_keywords)),
                pattern.intent,
                json.dumps(pattern.preferred_mcps),
                json.dumps(pattern.preferred_tools),
                pattern.confidence,
                pattern.success_rate,
                pattern.usage_count,
                pattern.last_used
            ))
    
    def get_patterns_for_intent(self, intent: str) -> List[RoutingPattern]:
        """Get routing patterns for a specific intent."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT * FROM routing_patterns 
                WHERE intent = ? 
                ORDER BY success_rate DESC, usage_count DESC
            """, (intent,))
            
            patterns = []
            for row in cursor.fetchall():
                patterns.append(RoutingPattern(
                    query_keywords=json.loads(row[1]),
                    intent=row[2],
                    preferred_mcps=json.loads(row[3]),
                    preferred_tools=json.loads(row[4]),
                    confidence=row[5],
                    success_rate=row[6],
                    usage_count=row[7],
                    last_used=row[8]
                ))
            
            return patterns


class LearningRouter(AIRouter):
    """
    Learning Router that adapts based on user feedback and success patterns.
    
    Extends AIRouter with:
    - Feedback collection and learning
    - Pattern recognition and storage
    - Personalized routing decisions
    - Confidence adjustment based on historical performance
    """
    
    def __init__(self, model: str = "gpt-4o-mini", provider: str = "openai", 
                 learning_enabled: bool = True, db_path: str = None):
        """
        Initialize Learning Router.
        
        Args:
            model: Model to use for AI routing
            provider: Provider ("openai" or "anthropic")
            learning_enabled: Whether to enable learning features
            db_path: Path to learning database
        """
        super().__init__(model, provider)
        
        self.learning_enabled = learning_enabled
        self.db = LearningDatabase(db_path) if learning_enabled else None
        
        # Learning parameters
        self.min_feedback_for_pattern = 3  # Minimum feedback to create a pattern
        self.pattern_confidence_threshold = 0.7  # Minimum confidence for pattern usage
        self.learning_rate = 0.1  # How quickly to adapt
        self.recency_weight = 0.8  # Weight for recent feedback vs historical
        
        # Cache for patterns (refreshed periodically)
        self._pattern_cache: Dict[str, List[RoutingPattern]] = {}
        self._cache_timestamp = 0
        self._cache_ttl = 300  # 5 minutes
        
        logger.info(f"Learning Router initialized (learning={'enabled' if learning_enabled else 'disabled'})")
    
    def analyze(
        self, 
        query: str, 
        available_mcps: List[str], 
        available_tools: Dict[str, List[str]]
    ) -> QueryAnalysis:
        """
        Analyze query with learning-enhanced routing.
        
        Process:
        1. Get base AI analysis
        2. Check for learned patterns
        3. Adjust recommendations based on learning
        4. Boost confidence if patterns match
        """
        # Get base analysis from AI router
        base_analysis = super().analyze(query, available_mcps, available_tools)
        
        if not self.learning_enabled:
            return base_analysis
        
        # Apply learning enhancements
        enhanced_analysis = self._apply_learning(base_analysis, query, available_mcps, available_tools)
        
        return enhanced_analysis
    
    def _apply_learning(
        self, 
        base_analysis: QueryAnalysis, 
        query: str, 
        available_mcps: List[str], 
        available_tools: Dict[str, List[str]]
    ) -> QueryAnalysis:
        """Apply learning to enhance routing analysis."""
        
        # Get learned patterns for this intent
        patterns = self._get_patterns_for_intent(base_analysis.intent.value)
        
        if not patterns:
            # No learned patterns, return base analysis with learning note
            base_analysis.reasoning += " (No learned patterns available)"
            return base_analysis
        
        # Find matching patterns
        query_keywords = set(word.lower() for word in query.split() if len(word) > 2)
        matching_patterns = []
        
        for pattern in patterns:
            pattern_keywords = set(pattern.query_keywords)
            overlap = len(query_keywords.intersection(pattern_keywords))
            total_keywords = len(query_keywords.union(pattern_keywords))
            
            if total_keywords > 0:
                similarity = overlap / total_keywords
                if similarity > 0.3:  # 30% keyword overlap threshold
                    matching_patterns.append((pattern, similarity))
        
        if not matching_patterns:
            base_analysis.reasoning += " (No matching learned patterns)"
            return base_analysis
        
        # Sort by similarity and success rate
        matching_patterns.sort(key=lambda x: (x[1], x[0].success_rate), reverse=True)
        best_pattern = matching_patterns[0][0]
        similarity = matching_patterns[0][1]
        
        # Apply pattern if confidence is high enough
        if best_pattern.confidence >= self.pattern_confidence_threshold:
            # Filter pattern suggestions by available MCPs/tools
            learned_mcps = [mcp for mcp in best_pattern.preferred_mcps if mcp in available_mcps]
            learned_tools = []
            
            for tool in best_pattern.preferred_tools:
                if ":" in tool:
                    mcp_name, tool_name = tool.split(":", 1)
                    if mcp_name in available_tools and tool_name in available_tools[mcp_name]:
                        learned_tools.append(tool)
            
            if learned_mcps:
                # Blend AI suggestions with learned patterns
                blended_mcps = self._blend_suggestions(
                    base_analysis.suggested_mcps, 
                    learned_mcps, 
                    similarity
                )
                
                blended_tools = self._blend_suggestions(
                    base_analysis.suggested_tools, 
                    learned_tools, 
                    similarity
                )
                
                # Adjust confidence based on pattern success rate
                pattern_boost = best_pattern.success_rate * similarity * 0.3
                adjusted_confidence = min(1.0, base_analysis.confidence + pattern_boost)
                
                # Create enhanced analysis
                enhanced_analysis = QueryAnalysis(
                    intent=base_analysis.intent,
                    keywords=base_analysis.keywords,
                    suggested_mcps=blended_mcps,
                    suggested_tools=blended_tools,
                    confidence=adjusted_confidence,
                    reasoning=f"{base_analysis.reasoning} + Learned pattern (similarity: {similarity:.2f}, success: {best_pattern.success_rate:.2f}, uses: {best_pattern.usage_count})"
                )
                
                return enhanced_analysis
        
        # Pattern confidence too low, return base analysis with note
        base_analysis.reasoning += f" (Pattern found but low confidence: {best_pattern.confidence:.2f})"
        return base_analysis
    
    def _blend_suggestions(
        self, 
        ai_suggestions: List[str], 
        learned_suggestions: List[str], 
        similarity: float
    ) -> List[str]:
        """Blend AI suggestions with learned patterns based on similarity."""
        
        # Weight for learned suggestions (higher similarity = more weight)
        learned_weight = similarity * 0.7
        ai_weight = 1.0 - learned_weight
        
        # Create weighted suggestion list
        blended = []
        
        # Add learned suggestions first (weighted by similarity)
        for suggestion in learned_suggestions:
            if suggestion not in blended:
                blended.append(suggestion)
        
        # Add AI suggestions that aren't already included
        for suggestion in ai_suggestions:
            if suggestion not in blended:
                blended.append(suggestion)
        
        return blended[:5]  # Limit to top 5
    
    def _get_patterns_for_intent(self, intent: str) -> List[RoutingPattern]:
        """Get cached patterns for intent, refresh if needed."""
        current_time = time.time()
        
        if (current_time - self._cache_timestamp) > self._cache_ttl:
            # Refresh cache
            self._pattern_cache = {}
            self._cache_timestamp = current_time
        
        if intent not in self._pattern_cache:
            self._pattern_cache[intent] = self.db.get_patterns_for_intent(intent)
        
        return self._pattern_cache[intent]
    
    def record_feedback(
        self,
        query: str,
        suggested_mcps: List[str],
        suggested_tools: List[str],
        actual_mcps_used: List[str],
        actual_tools_used: List[str],
        success: bool,
        user_satisfaction: float = None,
        response_quality: float = None,
        intent: str = "general"
    ):
        """
        Record feedback on routing decisions.
        
        Args:
            query: Original user query
            suggested_mcps: MCPs that were suggested by router
            suggested_tools: Tools that were suggested by router
            actual_mcps_used: MCPs that were actually used
            actual_tools_used: Tools that were actually used
            success: Whether the routing was successful
            user_satisfaction: User satisfaction score (0.0-1.0)
            response_quality: Quality of response (0.0-1.0)
            intent: Query intent
        """
        if not self.learning_enabled:
            return
        
        # Default values for satisfaction and quality if not provided
        if user_satisfaction is None:
            user_satisfaction = 1.0 if success else 0.3
        
        if response_quality is None:
            response_quality = 0.8 if success else 0.2
        
        feedback = RoutingFeedback(
            query=query,
            suggested_mcps=suggested_mcps,
            suggested_tools=suggested_tools,
            actual_mcps_used=actual_mcps_used,
            actual_tools_used=actual_tools_used,
            user_satisfaction=user_satisfaction,
            success=success,
            response_quality=response_quality,
            timestamp=time.time(),
            intent=intent,
            reasoning=""
        )
        
        # Store feedback
        self.db.store_feedback(feedback)
        
        # Update patterns asynchronously
        self._update_patterns_from_feedback(feedback)
        
        logger.info(f"Recorded feedback: success={success}, satisfaction={user_satisfaction:.2f}")
    
    def _update_patterns_from_feedback(self, feedback: RoutingFeedback):
        """Update routing patterns based on new feedback."""
        
        # Extract keywords from query
        keywords = [word.lower() for word in feedback.query.split() if len(word) > 2]
        
        if not keywords:
            return
        
        # Get existing patterns for this intent
        existing_patterns = self._get_patterns_for_intent(feedback.intent)
        
        # Find matching pattern or create new one
        matching_pattern = None
        for pattern in existing_patterns:
            pattern_keywords = set(pattern.query_keywords)
            feedback_keywords = set(keywords)
            overlap = len(pattern_keywords.intersection(feedback_keywords))
            
            if overlap >= len(feedback_keywords) * 0.5:  # 50% overlap
                matching_pattern = pattern
                break
        
        if matching_pattern:
            # Update existing pattern
            self._update_existing_pattern(matching_pattern, feedback)
        else:
            # Create new pattern if we have enough feedback
            recent_feedback = self.db.get_recent_feedback(days=7)
            similar_feedback = [
                f for f in recent_feedback 
                if f.intent == feedback.intent and 
                len(set(f.query.lower().split()).intersection(set(keywords))) >= len(keywords) * 0.3
            ]
            
            if len(similar_feedback) >= self.min_feedback_for_pattern:
                self._create_new_pattern(keywords, feedback.intent, similar_feedback)
    
    def _update_existing_pattern(self, pattern: RoutingPattern, feedback: RoutingFeedback):
        """Update an existing routing pattern with new feedback."""
        
        # Update usage count
        pattern.usage_count += 1
        pattern.last_used = feedback.timestamp
        
        # Update success rate with exponential moving average
        if feedback.success:
            new_success_rate = pattern.success_rate + self.learning_rate * (1.0 - pattern.success_rate)
        else:
            new_success_rate = pattern.success_rate + self.learning_rate * (0.0 - pattern.success_rate)
        
        pattern.success_rate = new_success_rate
        
        # Update preferred MCPs/tools if feedback shows better alternatives
        if feedback.success and feedback.user_satisfaction > 0.7:
            # Blend in successful MCPs/tools
            for mcp in feedback.actual_mcps_used:
                if mcp not in pattern.preferred_mcps:
                    pattern.preferred_mcps.append(mcp)
            
            for tool in feedback.actual_tools_used:
                if tool not in pattern.preferred_tools:
                    pattern.preferred_tools.append(tool)
            
            # Limit to top 3 MCPs and 5 tools
            pattern.preferred_mcps = pattern.preferred_mcps[:3]
            pattern.preferred_tools = pattern.preferred_tools[:5]
        
        # Update confidence based on recent performance
        pattern.confidence = min(1.0, pattern.success_rate * 0.8 + 0.2)
        
        # Store updated pattern
        self.db.store_pattern(pattern)
        
        # Invalidate cache
        self._pattern_cache.pop(pattern.intent, None)
    
    def _create_new_pattern(self, keywords: List[str], intent: str, similar_feedback: List[RoutingFeedback]):
        """Create a new routing pattern from similar feedback."""
        
        # Analyze successful feedback to determine preferred MCPs/tools
        successful_feedback = [f for f in similar_feedback if f.success and f.user_satisfaction > 0.5]
        
        if not successful_feedback:
            return  # Not enough successful feedback
        
        # Count MCP and tool usage in successful cases
        mcp_counter = Counter()
        tool_counter = Counter()
        
        for feedback in successful_feedback:
            for mcp in feedback.actual_mcps_used:
                mcp_counter[mcp] += 1
            for tool in feedback.actual_tools_used:
                tool_counter[tool] += 1
        
        # Get most common MCPs and tools
        preferred_mcps = [mcp for mcp, count in mcp_counter.most_common(3)]
        preferred_tools = [tool for tool, count in tool_counter.most_common(5)]
        
        # Calculate success rate
        success_rate = len(successful_feedback) / len(similar_feedback)
        
        # Create pattern
        pattern = RoutingPattern(
            query_keywords=keywords,
            intent=intent,
            preferred_mcps=preferred_mcps,
            preferred_tools=preferred_tools,
            confidence=min(1.0, success_rate * 0.8 + 0.2),
            success_rate=success_rate,
            usage_count=len(similar_feedback),
            last_used=time.time()
        )
        
        # Store pattern
        self.db.store_pattern(pattern)
        
        # Invalidate cache
        self._pattern_cache.pop(intent, None)
        
        logger.info(f"Created new routing pattern for intent '{intent}' with {len(keywords)} keywords")
    
    def get_learning_metrics(self) -> LearningMetrics:
        """Get metrics about learning performance."""
        if not self.learning_enabled:
            return LearningMetrics(0, 0, 0.0, 0.0, 0.0, [])
        
        # Get recent feedback
        recent_feedback = self.db.get_recent_feedback(days=30)
        
        if not recent_feedback:
            return LearningMetrics(0, 0, 0.0, 0.0, 0.0, [])
        
        # Calculate metrics
        total_queries = len(recent_feedback)
        feedback_count = len([f for f in recent_feedback if f.user_satisfaction is not None])
        
        if feedback_count > 0:
            average_satisfaction = statistics.mean([f.user_satisfaction for f in recent_feedback])
            success_rate = len([f for f in recent_feedback if f.success]) / total_queries
        else:
            average_satisfaction = 0.0
            success_rate = 0.0
        
        # Calculate improvement rate (compare recent vs older feedback)
        cutoff = time.time() - (15 * 24 * 3600)  # 15 days ago
        recent = [f for f in recent_feedback if f.timestamp > cutoff]
        older = [f for f in recent_feedback if f.timestamp <= cutoff]
        
        if recent and older:
            recent_success = len([f for f in recent if f.success]) / len(recent)
            older_success = len([f for f in older if f.success]) / len(older)
            improvement_rate = recent_success - older_success
        else:
            improvement_rate = 0.0
        
        # Get top patterns
        all_patterns = []
        for intent in ["model_selection", "code_analysis", "memory_management", "general"]:
            patterns = self._get_patterns_for_intent(intent)
            all_patterns.extend(patterns)
        
        # Sort by success rate and usage
        top_patterns = sorted(
            all_patterns, 
            key=lambda p: (p.success_rate, p.usage_count), 
            reverse=True
        )[:5]
        
        return LearningMetrics(
            total_queries=total_queries,
            feedback_count=feedback_count,
            average_satisfaction=average_satisfaction,
            success_rate=success_rate,
            improvement_rate=improvement_rate,
            top_patterns=top_patterns
        )
    
    def export_learning_data(self, filepath: str):
        """Export learning data for analysis or backup."""
        if not self.learning_enabled:
            return
        
        feedback = self.db.get_recent_feedback(days=365)  # Last year
        patterns = []
        
        for intent in ["model_selection", "code_analysis", "memory_management", "general"]:
            patterns.extend(self._get_patterns_for_intent(intent))
        
        export_data = {
            "feedback": [asdict(f) for f in feedback],
            "patterns": [asdict(p) for p in patterns],
            "metrics": asdict(self.get_learning_metrics()),
            "export_timestamp": time.time()
        }
        
        with open(filepath, 'w') as f:
            json.dump(export_data, f, indent=2)
        
        logger.info(f"Exported learning data to {filepath}")