# Dockerfile for Batch MCP Sandbox Environment
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy the application code
COPY . /app/batch_mcp_sandbox

# Set Python path
ENV PYTHONPATH=/app:$PYTHONPATH

# Create directories for batch execution
RUN mkdir -p /app/workdir /app/results

# Install Python dependencies (if any)
# RUN pip install --no-cache-dir -r requirements.txt

# Default command runs the test suite
CMD ["python", "/app/batch_mcp_sandbox/tests/test_batch_processing.py"]
