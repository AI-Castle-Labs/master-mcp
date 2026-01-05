# Learning Router 🧠

The Learning Router is an intelligent enhancement to the Master MCP system that learns from user feedback and usage patterns to continuously improve routing decisions.

## Overview

The Learning Router extends the AI Router with machine learning capabilities:

- **Feedback Collection**: Records user satisfaction and success metrics
- **Pattern Recognition**: Identifies successful routing patterns
- **Adaptive Routing**: Adjusts recommendations based on learned patterns
- **Performance Tracking**: Monitors improvement over time
- **Data Export**: Provides analytics and backup capabilities

## Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   User Query    │───▶│  Learning Router │───▶│  Enhanced       │
│                 │    │                  │    │  Routing        │
└─────────────────┘    └──────────────────┘    │  Decision       │
                                ▲               └─────────────────┘
                                │
                       ┌──────────────────┐
                       │  Feedback Loop   │
                       │  - Success Rate  │
                       │  - Satisfaction  │
                       │  - Usage Patterns│
                       └──────────────────┘
```

### Core Components

1. **LearningRouter**: Main class extending AIRouter
2. **LearningDatabase**: SQLite storage for feedback and patterns
3. **RoutingFeedback**: Data structure for user feedback
4. **RoutingPattern**: Learned routing patterns
5. **LearningMetrics**: Performance analytics

## Features

### 🎯 **Intelligent Pattern Learning**

The system automatically identifies successful routing patterns:

```python
# Example learned pattern
pattern = RoutingPattern(
    query_keywords=["model", "debugging", "code"],
    intent="model_selection",
    preferred_mcps=["mcp-router"],
    preferred_tools=["mcp-router:get_model_recommendation"],
    confidence=0.85,
    success_rate=0.92,
    usage_count=15
)
```

### 📊 **Feedback-Driven Improvement**

Users can provide feedback to improve routing:

```python
# Record feedback
router.record_feedback(
    query="What model for debugging?",
    suggested_mcps=["mcp-router"],
    actual_mcps_used=["mcp-router"],
    success=True,
    user_satisfaction=0.9,
    response_quality=0.8
)
```

### 🔄 **Adaptive Confidence Scoring**

Confidence scores adjust based on historical performance:

- **Base AI Confidence**: From LLM analysis
- **Pattern Boost**: Added for matching learned patterns
- **Success Rate Factor**: Based on historical success
- **Recency Weight**: Recent feedback weighted higher

### 📈 **Performance Analytics**

Comprehensive metrics track learning progress:

```python
metrics = router.get_learning_metrics()
# Returns: total_queries, success_rate, improvement_rate, top_patterns
```

## Usage

### Basic Setup

```python
from src.learning_router import LearningRouter

# Initialize with learning enabled
router = LearningRouter(
    model="gpt-4o-mini",
    provider="openai",
    learning_enabled=True
)

# Use like regular AIRouter
analysis = router.analyze(query, available_mcps, available_tools)
```

### Recording Feedback

```python
# Automatic feedback (built into MasterMCPServer)
# Records success/failure automatically

# Manual feedback for fine-tuning
router.record_feedback(
    query="Search my memory for AI conversations",
    suggested_mcps=["api-supermemory-ai"],
    actual_mcps_used=["api-supermemory-ai"],
    success=True,
    user_satisfaction=0.85,
    response_quality=0.8,
    intent="memory_management"
)
```

### Getting Metrics

```python
# Get learning performance metrics
metrics = router.get_learning_metrics()

print(f"Success Rate: {metrics.success_rate:.1%}")
print(f"Average Satisfaction: {metrics.average_satisfaction:.2f}")
print(f"Improvement Rate: {metrics.improvement_rate:+.1%}")

# Show top learned patterns
for pattern in metrics.top_patterns:
    print(f"Pattern: {pattern.intent} -> {pattern.preferred_mcps}")
    print(f"Success: {pattern.success_rate:.1%} ({pattern.usage_count} uses)")
```

### Data Export

```python
# Export learning data for analysis
router.export_learning_data("learning_backup.json")

# Data includes:
# - All feedback entries
# - Learned patterns
# - Performance metrics
# - Timestamps and metadata
```

## Integration with Master MCP

### Environment Variables

```bash
# Enable learning router
export MASTER_MCP_ENABLE_LEARNING=true

# Other MCP settings
export MASTER_MCP_USE_AI=true
export MASTER_MCP_AI_MODEL=gpt-4o-mini
export OPENAI_API_KEY=your_key_here
```

### MCP Tools

The Learning Router adds these tools to Master MCP:

1. **record_feedback**: Record user feedback
2. **get_learning_metrics**: View learning statistics
3. **export_learning_data**: Export learning data

### CLI Commands

Enhanced CLI includes learning features:

```bash
# Show learning metrics
learning

# Record feedback on last response
feedback good
feedback bad
feedback excellent

# View status (includes learning info)
status
```

## Learning Process

### 1. Initial State
- No learned patterns
- Relies on base AI routing
- Records all interactions

### 2. Pattern Formation
- Collects feedback over time
- Identifies successful routing combinations
- Creates patterns when sufficient data exists (min 3 feedback entries)

### 3. Pattern Application
- Matches new queries against learned patterns
- Blends AI suggestions with learned preferences
- Boosts confidence for pattern matches

### 4. Continuous Improvement
- Updates patterns with new feedback
- Adjusts success rates using exponential moving average
- Removes or demotes unsuccessful patterns

## Database Schema

### Feedback Table
```sql
CREATE TABLE routing_feedback (
    id INTEGER PRIMARY KEY,
    query TEXT NOT NULL,
    suggested_mcps TEXT NOT NULL,
    actual_mcps_used TEXT NOT NULL,
    user_satisfaction REAL NOT NULL,
    success INTEGER NOT NULL,
    timestamp REAL NOT NULL,
    intent TEXT NOT NULL
);
```

### Patterns Table
```sql
CREATE TABLE routing_patterns (
    id INTEGER PRIMARY KEY,
    query_keywords TEXT NOT NULL,
    intent TEXT NOT NULL,
    preferred_mcps TEXT NOT NULL,
    confidence REAL NOT NULL,
    success_rate REAL NOT NULL,
    usage_count INTEGER NOT NULL,
    last_used REAL NOT NULL
);
```

## Configuration

### Learning Parameters

```python
router = LearningRouter(
    model="gpt-4o-mini",
    provider="openai",
    learning_enabled=True,
    db_path="custom_learning.db"  # Optional custom database path
)

# Adjust learning parameters
router.min_feedback_for_pattern = 3      # Min feedback to create pattern
router.pattern_confidence_threshold = 0.7 # Min confidence to use pattern
router.learning_rate = 0.1               # How quickly to adapt
router.recency_weight = 0.8              # Weight for recent vs old feedback
```

### Database Location

Default: `~/.master-mcp/learning.db`

Custom: Specify `db_path` parameter or set environment variable

## Performance Considerations

### Memory Usage
- Patterns cached for 5 minutes (configurable)
- Database queries optimized with indexes
- Automatic cleanup of old feedback (configurable retention)

### Learning Speed
- Patterns form after 3+ similar feedback entries
- Exponential moving average for quick adaptation
- Recent feedback weighted higher (80% vs 20%)

### Confidence Calculation
```python
# Blended confidence
pattern_boost = pattern.success_rate * similarity * 0.3
final_confidence = min(1.0, base_confidence + pattern_boost)

# Pattern matching
similarity = keyword_overlap / total_keywords
use_pattern = similarity > 0.3 and pattern.confidence > 0.7
```

## Testing

Run the test suite to see learning in action:

```bash
python test_learning_router.py
```

This demonstrates:
- Initial routing without learning data
- Feedback recording and pattern formation
- Improved routing after learning
- Performance metrics and analytics
- Pattern matching for similar queries

## Best Practices

### 1. Feedback Quality
- Provide honest satisfaction scores
- Record feedback for both successes and failures
- Include context in comments when possible

### 2. Pattern Recognition
- Use consistent terminology in queries
- Allow time for patterns to form (3+ similar queries)
- Monitor metrics to track improvement

### 3. Data Management
- Export learning data regularly for backup
- Monitor database size and performance
- Clean up old feedback if needed

### 4. Performance Monitoring
- Check learning metrics periodically
- Look for improvement trends over time
- Adjust learning parameters if needed

## Troubleshooting

### Learning Not Working
1. Check if learning is enabled: `MASTER_MCP_ENABLE_LEARNING=true`
2. Verify database permissions and path
3. Ensure sufficient feedback data (3+ entries per pattern)
4. Check API keys for AI routing

### Poor Pattern Quality
1. Increase `min_feedback_for_pattern` threshold
2. Provide more detailed feedback
3. Use consistent query terminology
4. Monitor and adjust learning parameters

### Performance Issues
1. Check database size and indexes
2. Adjust cache TTL settings
3. Clean up old feedback data
4. Monitor memory usage

## Future Enhancements

### Planned Features
- **Cross-User Learning**: Share patterns across users (privacy-preserving)
- **Intent Detection**: Automatic intent classification improvement
- **A/B Testing**: Compare routing strategies
- **Advanced Analytics**: Detailed performance dashboards
- **Pattern Visualization**: Visual representation of learned patterns

### Integration Opportunities
- **Reinforcement Learning**: More sophisticated learning algorithms
- **Federated Learning**: Distributed pattern learning
- **Real-time Adaptation**: Immediate pattern updates
- **Contextual Learning**: Consider user context and preferences

## Contributing

To contribute to the Learning Router:

1. **Add New Metrics**: Extend `LearningMetrics` class
2. **Improve Pattern Matching**: Enhance similarity algorithms
3. **Add Learning Algorithms**: Implement new learning strategies
4. **Enhance Analytics**: Add visualization and reporting
5. **Optimize Performance**: Improve database and caching

## License

Same as Master MCP project license.

---

The Learning Router represents a significant advancement in MCP orchestration, providing adaptive intelligence that improves with use. By learning from user feedback and usage patterns, it delivers increasingly accurate and personalized routing decisions over time.