# Workflow Engine - Temporal Orchestration

Production-grade Temporal workflow orchestration service for durable, long-running business processes.

**Location:** `services/data-plane/workflow-engine/`  
**Port:** 8004  
**Type:** FastAPI + Temporal Python SDK  
**Language:** Python 3.11+

---

## Overview

The Workflow Engine provides:
- **Durable Workflows** — Survive crashes and restarts
- **Activity Orchestration** — Coordinate complex multi-step processes
- **Retry Policies** — Automatic retries with exponential backoff
- **Long-Running Tasks** — Support for multi-hour operations with progress tracking
- **Human Approval** — Integrate human decision-making in workflows
- **Complex Orchestration** — Parallel execution, dependencies, compensation

---

## Architecture

### Components

**Workflows** (src/workflows/):
- `SimpleDataProcessingWorkflow` — Basic data processing with retries
- `LongRunningWorkflow` — Long-duration tasks with heartbeats
- `HumanApprovalWorkflow` — Approval gates and human decisions
- `ComplexOrchestrationWorkflow` — Parallel execution and dependencies

**Activities** (src/activities/):
- `process_data` — Data processing task
- `send_notification` — Email/notification sending
- `validate_input` — Input validation
- `save_result` — Persist results to database
- `fetch_external_data` — External API calls
- `send_approval_request` — Send human approval request
- `execute_long_task` — Long-running operations

**Client** (src/client/):
- `WorkflowClient` — Start and manage workflows
- Workflow result retrieval
- Status checking
- Approval response handling

**Worker** (src/worker/):
- `TemporalWorker` — Process workflows and activities
- Task queue management
- Telemetry integration

**API** (src/main.py):
- RESTful endpoints for workflow management
- Health checks
- Metrics export

---

## Workflows

### Simple Data Processing Workflow

Basic workflow with data validation, processing, and result storage.

```
Input Validation → Process Data → Save Result → Complete
     ↓
  (Failed) → Error Return
```

**Features:**
- Input validation
- Automatic retries (3 attempts, 1s-60s backoff)
- Result persistence
- Error handling

**Usage:**
```bash
curl -X POST http://localhost:8004/workflows/simple \
  -H "Content-Type: application/json" \
  -d '{
    "workflow_id": "wf-simple-001",
    "input_data": {"name": "John", "email": "john@example.com"}
  }'
```

### Long-Running Workflow

Workflow for operations that take hours with progress tracking.

```
Start Long Task (with heartbeats) → Send Notification → Complete
       ↓ (heartbeat every 1s)
    Progress: 0% → 25% → 50% → 75% → 100%
```

**Features:**
- Automatic heartbeats (every 1 second)
- Progress tracking
- Configurable duration
- Timeout handling

**Usage:**
```bash
curl -X POST http://localhost:8004/workflows/long-running \
  -H "Content-Type: application/json" \
  -d '{
    "workflow_id": "wf-long-001",
    "task_id": "task-123",
    "duration_seconds": 120
  }'
```

### Human Approval Workflow

Workflow that pauses for human decision-making with timeout.

```
Send Approval Request → Wait for Response (with timeout) → Process or Reject
       ↓
    Approved? → Yes → Process Data → Complete
       ↓
       No → Record Rejection → Complete
```

**Features:**
- Approval request sending
- Configurable timeout (default 1 hour)
- Signal-based response handling
- Approval tracking

**Usage:**
```bash
# Start approval workflow
curl -X POST http://localhost:8004/workflows/approval \
  -H "Content-Type: application/json" \
  -d '{
    "workflow_id": "wf-approval-001",
    "approval_id": "apr-001",
    "title": "Deploy to Production",
    "description": "Deploy version 1.2.3 to production environment",
    "approvers": ["admin@example.com"],
    "timeout_seconds": 3600
  }'

# Submit approval response
curl -X POST http://localhost:8004/workflows/wf-approval-001/approve \
  -H "Content-Type: application/json" \
  -d '{
    "workflow_id": "wf-approval-001",
    "approval_id": "apr-001",
    "approved": true,
    "approver_id": "admin@example.com",
    "comment": "Approved for production"
  }'
```

### Complex Orchestration Workflow

Multi-phase workflow with parallel execution and dependencies.

```
Phase 1: Validate Input
    ↓
Phase 2: Parallel Execution
    ├─ Process Data
    └─ Fetch External Data
    ↓
Phase 3: Dependent Activity (uses Phase 2 results)
    ├─ Save Combined Result
    ↓
Phase 4: Notification
    └─ Send Completion Email
```

**Features:**
- Multi-phase orchestration
- Parallel activity execution
- Dependency management
- Combined result handling

**Usage:**
```bash
curl -X POST http://localhost:8004/workflows/complex \
  -H "Content-Type: application/json" \
  -d '{
    "workflow_id": "wf-complex-001",
    "input_data": {
      "name": "John",
      "email": "john@example.com",
      "items": [1, 2, 3]
    }
  }'
```

---

## Retry Policies

All workflows use configurable retry policies for resilience.

### Strategy

```
Attempt 1 (immediate) → Fail
    ↓ (wait 1 second)
Attempt 2 → Fail
    ↓ (wait 2 seconds)
Attempt 3 → Fail
    ↓ (wait 4 seconds)
Attempt 4 → Fail
    ↓ (exceeded max attempts)
Return Error
```

### Configuration

```python
retry_policy = TemporalRetryPolicy(
    initial_interval=timedelta(seconds=1),    # First wait
    backoff_coefficient=2.0,                   # Multiply by 2 each time
    maximum_interval=timedelta(seconds=60),    # Max wait
    maximum_attempts=3,                        # Total attempts
)
```

### Per-Workflow Defaults

- **Simple Workflow:** 3 attempts, 1s-60s
- **Long-Running:** 2 attempts, 2s-120s
- **Approval:** No retry (human decision)
- **Complex:** 3 attempts, 1s-60s

---

## API Endpoints

### Start Workflows

**POST /workflows/simple** — Start simple workflow
```json
{
  "workflow_id": "string",
  "input_data": {}
}
```

**POST /workflows/long-running** — Start long-running workflow
```json
{
  "workflow_id": "string",
  "task_id": "string",
  "duration_seconds": 30
}
```

**POST /workflows/approval** — Start approval workflow
```json
{
  "workflow_id": "string",
  "approval_id": "string",
  "title": "string",
  "description": "string",
  "approvers": ["string"],
  "timeout_seconds": 3600
}
```

**POST /workflows/complex** — Start complex workflow
```json
{
  "workflow_id": "string",
  "input_data": {}
}
```

### Query Workflows

**GET /workflows/{workflow_id}** — Get workflow status
```json
{
  "workflow_id": "string",
  "workflow_type": "string",
  "status": "RUNNING|COMPLETED|FAILED|TIMEOUT",
  "start_time": "2026-07-05T...",
  "close_time": "2026-07-05T..."
}
```

**GET /workflows/{workflow_id}/result** — Get workflow result
```json
{
  "workflow_id": "string",
  "result": {},
  "found": true
}
```

### Approve Workflows

**POST /workflows/{workflow_id}/approve** — Submit approval
```json
{
  "workflow_id": "string",
  "approval_id": "string",
  "approved": true,
  "approver_id": "string",
  "comment": "optional"
}
```

### Cancel Workflows

**DELETE /workflows/{workflow_id}** — Cancel workflow
```json
{
  "workflow_id": "string",
  "cancelled": true
}
```

### Health & Metrics

**GET /health/live** — Liveness probe  
**GET /health/ready** — Readiness (checks Temporal)  
**GET /metrics** — Prometheus metrics  
**GET /config** — Service configuration

---

## Running the Service

### Start Temporal Server

```bash
# Using Docker Compose (from platform root)
docker compose --profile platform up -d temporal

# Verify Temporal is running
curl http://localhost:7233
```

### Start Workflow Worker

```bash
# Run worker in background
python -m src.worker &

# Or with proper async handling
python -c "
import asyncio
from src.worker import run_worker
asyncio.run(run_worker())
"
```

### Start API Server

```bash
# Development
uvicorn src.main:app --reload --port 8004

# Production
uvicorn src.main:app --host 0.0.0.0 --port 8004 --workers 4
```

### Docker Compose

```yaml
# Add to docker-compose.yml
workflow-engine:
  build: ./services/data-plane/workflow-engine
  ports:
    - "8004:8004"
  environment:
    TEMPORAL_HOST: temporal
    TEMPORAL_PORT: 7233
    TEMPORAL_NAMESPACE: default
  depends_on:
    temporal:
      condition: service_healthy
```

---

## Example: Production Deployment Workflow

```python
# Start deployment with approval
POST /workflows/approval
{
  "workflow_id": "deploy-prod-001",
  "approval_id": "apr-deploy-001",
  "title": "Deploy v1.2.3 to Production",
  "description": "Deploy version 1.2.3 to production environment",
  "approvers": ["devops-lead@company.com"],
  "timeout_seconds": 3600
}

# Response:
{
  "workflow_id": "deploy-prod-001",
  "started": true,
  "workflow_type": "HumanApprovalWorkflow"
}

# Check status
GET /workflows/deploy-prod-001
# Returns: status = RUNNING, waiting for approval

# Submit approval
POST /workflows/deploy-prod-001/approve
{
  "workflow_id": "deploy-prod-001",
  "approval_id": "apr-deploy-001",
  "approved": true,
  "approver_id": "devops-lead@company.com",
  "comment": "Approved for production"
}

# Workflow continues with deployment...
# Check final result
GET /workflows/deploy-prod-001/result
```

---

## Monitoring

### Temporal UI

Access Temporal Web UI: http://localhost:8080

Shows:
- All running/completed workflows
- Execution history
- Activity details
- Stack traces on failures

### Prometheus Metrics

```
workflow_starts_total{workflow_type="simple"} 5
workflow_starts_total{workflow_type="approval"} 2
workflow_completions_total{workflow_type="simple",status="completed"} 4
workflow_completions_total{workflow_type="simple",status="failed"} 1
workflow_duration_seconds{workflow_type="simple"} [histogram]
```

### Jaeger Distributed Tracing

Traces available at: http://localhost:16686

Shows:
- Request flow through workflow engine
- Activity execution times
- Network latency
- Error traces

---

## Configuration

Environment variables:

```
TEMPORAL_HOST=localhost       # Temporal server host
TEMPORAL_PORT=7233            # Temporal gRPC port
TEMPORAL_NAMESPACE=default    # Workflow namespace
PORT=8004                     # API server port
LOG_LEVEL=INFO                # Logging level
```

---

## Development

### Testing

```bash
# Run tests
pytest

# With coverage
pytest --cov=src

# Specific workflow test
pytest tests/test_workflows.py::test_simple_workflow
```

### Type Checking

```bash
mypy src/
```

### Linting

```bash
ruff check src/
ruff format src/
```

---

## Status

✅ Simple workflows  
✅ Long-running operations  
✅ Human approval gates  
✅ Complex orchestration  
✅ Retry policies  
✅ API endpoints  
✅ Monitoring & metrics  
✅ Distributed tracing  

---

**Last Updated:** July 5, 2026  
**Version:** 0.1.0  
**Maintained By:** Engineering Team
