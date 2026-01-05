# Batch MCP Sandbox - Test Suite

Comprehensive test suite for the Batch MCP Sandbox Environment with dummy MCP servers and Docker support.

## Test Structure

```
tests/
├── README.md                      # This file
├── test_batch_processing.py       # Main test suite
├── dummy_mcps/                    # Dummy MCP implementations
│   ├── __init__.py
│   ├── filesystem_mcp.py         # Filesystem operations MCP
│   ├── database_mcp.py           # Database operations MCP
│   └── code_analysis_mcp.py      # Code analysis MCP
├── integration/                   # Integration tests (future)
└── unit/                          # Unit tests (future)
```

## Dummy MCP Servers

### 1. FilesystemMCP
Simulates file system operations:
- **read_file**: Read file contents
- **write_file**: Write to file
- **list_directory**: List directory contents
- **search_files**: Search for files

### 2. DatabaseMCP
Simulates database operations:
- **query**: Query database tables
- **insert**: Insert records
- **update**: Update records
- **delete**: Delete records

### 3. CodeAnalysisMCP
Simulates code analysis tools:
- **analyze_complexity**: Analyze code complexity
- **find_bugs**: Find potential bugs
- **suggest_refactoring**: Suggest improvements
- **get_metrics**: Get project metrics

## Running Tests

### Local Execution

```bash
# From the tests directory
cd src/batch_mcp_sandbox/tests
python test_batch_processing.py
```

### Docker Execution

```bash
# From the batch_mcp_sandbox directory
cd src/batch_mcp_sandbox

# Build and run with Docker Compose
docker-compose up --build

# Or build and run manually
docker build -t batch-mcp-sandbox .
docker run --rm batch-mcp-sandbox
```

## Test Cases

### Test 1: Basic Single-File Execution
Tests basic single-file batch execution with filesystem MCP.
- **Validates**: Call collection, script generation, execution

### Test 2: Multiple MCPs in Single Batch
Tests execution with multiple different MCP servers.
- **Validates**: Multi-MCP coordination, grouping, execution

### Test 3: Parallel Execution Fallback
Tests the parallel execution fallback strategy.
- **Validates**: Fallback mechanism, parallel processing

### Test 4: Result Aggregation
Tests result aggregation and agent-specific formatting.
- **Validates**: Result processing, agent interface

### Test 5: Query Analysis Workflow
Tests the complete query analysis workflow with agents.
- **Validates**: Generalist agent, specialist agent, planning

### Test 6: Coding Agent Integration
Tests integration with coding agent workflows.
- **Validates**: Coding agent formatting, actionable insights

### Test 7: Error Handling
Tests error handling and recovery mechanisms.
- **Validates**: Error resilience, graceful degradation

### Test 8: Call Deduplication
Tests handling of duplicate calls.
- **Validates**: Deduplication logic, optimization

## Test Output

Tests produce detailed output showing:
- ✅ Pass/Fail status for each test
- Execution details and metrics
- Summary statistics
- Failed test details

Example output:
```
**********************************************************************
BATCH MCP SANDBOX - COMPREHENSIVE TEST SUITE
**********************************************************************

======================================================================
TEST 1: Basic Single-File Execution
======================================================================
Generated script: batch_execution_20240104_140530.py
Executing batch: 2 calls in 1 groups
...
✅ PASS - Test 1: Basic Single-File Execution
    Executed 2 calls

======================================================================
TEST SUMMARY
======================================================================
Total Tests: 8
✅ Passed: 8
❌ Failed: 0
Success Rate: 100.0%
```

## Docker Configuration

### Dockerfile
- Base image: `python:3.11-slim`
- Sets up Python environment
- Configures working directories
- Runs test suite by default

### docker-compose.yml
Includes:
- **batch-mcp-sandbox**: Main test service
- Volume mounts for results and working directory
- Network configuration for MCP servers
- Example placeholders for real MCP services

## Extending Tests

### Adding New Test Cases

```python
async def test_9_custom_test(self):
    """Test 9: Custom test description"""
    print("\n" + "=" * 70)
    print("TEST 9: Custom Test")
    print("=" * 70)

    try:
        # Test implementation
        processor = BatchMCPProcessor()
        # ... test logic ...

        success = True  # Validation logic

        self.log_test(
            "Custom Test",
            success,
            "Test details"
        )
    except Exception as e:
        self.log_test("Custom Test", False, f"Exception: {str(e)}")
```

### Creating New Dummy MCPs

```python
class CustomMCP:
    """Custom dummy MCP"""

    def __init__(self, name: str = "custom"):
        self.name = name
        self.connected = False

    async def connect(self):
        """Connect to MCP"""
        self.connected = True

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]):
        """Execute tool"""
        # Implementation
        return {"status": "success", "result": "..."}

    def get_capabilities(self):
        """Get capabilities"""
        return {
            "name": self.name,
            "tools": [...]
        }
```

## Integration with Real MCPs

To test with real MCP servers:

1. **Update docker-compose.yml**:
```yaml
services:
  real-mcp-server:
    image: your-mcp-image:latest
    networks:
      - mcp-network
```

2. **Update test to use real MCP**:
```python
# Instead of dummy MCP
processor.register_mcp(MCPCapabilities(
    name="real-mcp",
    connection_info={"host": "real-mcp-server", "port": 8080},
    ...
))
```

## Performance Benchmarks

Tests track execution time for:
- Single-file vs parallel execution
- Multi-MCP coordination overhead
- Result aggregation performance

## CI/CD Integration

### GitHub Actions Example

```yaml
name: Test Batch MCP Sandbox

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Build and test
        run: |
          cd src/batch_mcp_sandbox
          docker-compose up --abort-on-container-exit
```

## Troubleshooting

### Common Issues

**1. Import Errors**
```bash
# Ensure Python path is set correctly
export PYTHONPATH=/path/to/master-mcp/src:$PYTHONPATH
```

**2. Docker Permission Issues**
```bash
# Add user to docker group
sudo usermod -aG docker $USER
```

**3. Port Conflicts**
```bash
# Check and modify ports in docker-compose.yml
docker-compose ps
```

## Future Enhancements

- [ ] Unit tests for individual components
- [ ] Integration tests with real MCP servers
- [ ] Performance benchmarking suite
- [ ] Load testing for parallel execution
- [ ] Coverage reporting
- [ ] Automated regression tests

## Contributing

To add new tests:
1. Create test method in `TestBatchProcessing` class
2. Add test to `run_all_tests()` method
3. Update this README with test description
4. Ensure test follows existing patterns

## License

See LICENSE file in root directory.
