# Cloud Logging Integration for Agent Engine

This document explains how Cloud Logging is configured for this agent to work with Google Cloud's Vertex AI Agent Engine.

## Overview

The agent integrates with Google Cloud Logging to provide structured, searchable logs when deployed to Agent Engine. Logs are automatically sent to Cloud Logging on Agent Engine, while local development uses console logging.

## Configuration

### Dependencies

The following dependency is required in `pyproject.toml`:
```toml
"google-cloud-logging>=3.11.0"
```

### Settings

Cloud Logging configuration is managed in `oauth_search/settings.py`:
- `project_id`: GCP Project ID (from `GOOGLE_CLOUD_PROJECT` env var)
- `location`: GCP location (from `GOOGLE_CLOUD_LOCATION` env var)
- `log_name`: Log name/ID in Cloud Logging (default: "agent_log")

### Environment Variables

Required environment variables in `.env`:
```bash
GOOGLE_CLOUD_PROJECT=your-project-id
GOOGLE_CLOUD_LOCATION=us-central1
AGENT_LOG_NAME=agent_log  # Optional, defaults to "agent_log"
LOG_LEVEL=INFO  # Optional, defaults to INFO
```

## How It Works

The logging system uses a dual-backend approach with automatic detection:

### Local Development

When running locally (e.g., `adk web`):
- Cloud Logging is **automatically disabled**
- Detection: Checks for `GOOGLE_CLOUD_AGENT_ENGINE_ID` environment variable
- Logs appear in console (stdout/stderr) using Python's standard logging
- All logs include the `###agent_name###` prefix
- Uses `CloudLogger` wrapper that falls back to Python logging

Example:
```
2025-10-14 18:00:00,123 - INFO - oauth_search.agent - ###oauth_search### Agent created successfully
```

### Deployed on Agent Engine

When deployed to Agent Engine:
- Cloud Logging is **automatically enabled**
- Detection: Presence of `GOOGLE_CLOUD_AGENT_ENGINE_ID` environment variable
- Logs are sent to Cloud Logging with proper resource attribution
- Logs are tagged with Vertex AI Reasoning Engine resource type
- All logs include the `###agent_name###` prefix
- Uses `CloudLogger` wrapper with Cloud Logging client backend

### CloudLogger Wrapper

The `CloudLogger` class provides a unified interface that automatically uses the appropriate backend:

```python
from oauth_search.logging_config import get_logger

logger = get_logger(__name__)

# Works both locally and on Agent Engine
logger.info("Processing request")
logger.warning("Potential issue detected")
logger.error("An error occurred")

# Supports structured logging with additional fields
logger.info("User query processed", user_id="123", duration_ms=456)
```

**Key Features:**
- Automatic backend selection (Cloud Logging vs Python logging)
- Consistent API regardless of environment
- Structured logging support with keyword arguments
- Thread-safe configuration
- Agent name filtering on all log messages

## Viewing Logs

### Using Logs Explorer

1. Go to [Logs Explorer](https://console.cloud.google.com/logs/query) in Google Cloud Console
2. Select your project
3. Filter by **Resource Type**: `Vertex AI Reasoning Engine`
4. Filter by **Log Name**: `projects/YOUR_PROJECT_ID/logs/agent_log`

### Example Queries

**All logs from your agent:**
```
resource.type="aiplatform.googleapis.com/ReasoningEngine"
logName="projects/YOUR_PROJECT_ID/logs/agent_log"
```

**Logs from a specific reasoning engine:**
```
resource.labels.reasoning_engine_id="YOUR_REASONING_ENGINE_ID"
```

**Recent errors:**
```
resource.type="aiplatform.googleapis.com/ReasoningEngine"
severity>=ERROR
timestamp>="2025-01-14T00:00:00Z"
```

## Log Entry Structure

Log entries in Cloud Logging have this structure:

```json
{
  "insertId": "unique-id",
  "jsonPayload": {
    "message": "###oauth_search### Your log message here"
  },
  "resource": {
    "type": "aiplatform.googleapis.com/ReasoningEngine",
    "labels": {
      "location": "us-central1",
      "resource_container": "your-project-id",
      "reasoning_engine_id": "your-engine-id"
    }
  },
  "timestamp": "2025-01-14T12:00:00.000Z",
  "severity": "INFO",
  "labels": {
    "python_logger": "oauth_search.agent"
  },
  "logName": "projects/YOUR_PROJECT_ID/logs/agent_log",
  "receiveTimestamp": "2025-01-14T12:00:00.000Z"
}
```

## Using Logs in Your Code

### Basic Logging

Use the `get_logger()` function to get a logger instance:

```python
from oauth_search.logging_config import get_logger

logger = get_logger(__name__)

# These work both locally and on Agent Engine
logger.info("Processing request")
logger.warning("Potential issue detected")
logger.error("An error occurred")
logger.debug("Debug information")
```

### Structured Logging

The `CloudLogger` wrapper supports structured logging with keyword arguments:

```python
from oauth_search.logging_config import get_logger

logger = get_logger(__name__)

# Add structured data as keyword arguments
logger.info(
    "User query processed",
    user_id="123",
    query_type="search",
    duration_ms=456,
    results_count=10
)

# On Agent Engine, this creates a structured log entry:
# {
#   "message": "###oauth_search### User query processed",
#   "logger": "oauth_search.agent",
#   "user_id": "123",
#   "query_type": "search",
#   "duration_ms": 456,
#   "results_count": 10
# }
```

### Advanced: Direct Cloud Logging Client

For advanced use cases, you can access the Cloud Logging client directly:

```python
from oauth_search.logging_config import get_cloud_logger

cloud_logger = get_cloud_logger()

if cloud_logger:
    # Running on Agent Engine - use Cloud Logging client
    cloud_logger.log_struct(
        {
            "message": "###oauth_search### Custom structured log",
            "event": "user_query",
            "query": "example",
            "metadata": {"key": "value"}
        },
        severity="INFO",
        labels={"user_id": "123", "request_type": "query"}
    )
else:
    # Running locally - fall back to standard logging
    import logging
    logging.info("Custom structured log")
```

## Best Practices

1. **Use appropriate log levels**:
   - `DEBUG`: Detailed diagnostic information
   - `INFO`: General informational messages
   - `WARNING`: Warning messages for potentially harmful situations
   - `ERROR`: Error messages for serious problems
   - `CRITICAL`: Critical messages for very serious errors

2. **Include context**: Add relevant information to log messages
   ```python
   logger.info(f"Processing query for user {user_id}")
   ```

3. **Use structured logging**: For complex data, use JSON payloads
   ```python
   logger.info(json.dumps({"event": "query", "duration_ms": 123}))
   ```

4. **Avoid logging sensitive data**: Don't log passwords, API keys, or PII

## References

- [Google Cloud Logging Documentation](https://cloud.google.com/logging/docs)
- [Agent Engine Logging Guide](https://cloud.google.com/vertex-ai/generative-ai/docs/agent-engine/manage/logging)
- [Logs Explorer](https://console.cloud.google.com/logs/query)
- [Logging Query Language](https://cloud.google.com/logging/docs/view/logging-query-language)
