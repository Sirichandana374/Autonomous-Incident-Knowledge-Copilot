# Agentic AI Workflow (LangGraph)

## 1. Conditional State Graph Architecture
The **Agent Orchestrator** implements a durable, cyclic, conditional state graph in LangGraph with PostgreSQL checkpoint persistence (`agent_checkpoints`).

```mermaid
flowchart TD
    Start([Incident Intake]) --> Classify[Intent Classification]
    Classify --> Severity[Incident Severity Assessment]
    Severity --> Query[Query Understanding]

    Query --> ParallelStart{Parallel Investigation}
    ParallelStart --> RAG[Knowledge Retrieval\nHybrid + Rerank]
    ParallelStart --> Logs[Log Investigation\nMCP Log Lookup]
    ParallelStart --> Hist[Historical Incident Search\nEpisodic Memory]

    RAG --> RCA[Root Cause Analysis]
    Logs --> RCA
    Hist --> RCA

    RCA --> Resolution[Resolution Recommendation]
    Resolution --> ToolSel[Tool Selection]

    ToolSel -->|No Write Tool Needed| Report[Final Report Generation]
    ToolSel -->|Read-Only Tool| ExecRead[Action Execution - Read]
    ExecRead --> RCA

    ToolSel -->|Sensitive Write Tool| Approval[Human Approval\nHITL Interrupt]
    Approval -->|Approved| ExecWrite[Action Execution - Write]
    Approval -->|Modification Requested| Resolution
    Approval -->|Rejected| Report

    ExecWrite --> Verify[Verification]
    Verify -->|Verified| Report
    Verify -->|Failed & Retries < Max| RCA
    Verify -->|Max Retries Exceeded| Report

    Report --> End([End])
```

## 2. Typed Agent State (`IncidentAgentState`)
- `run_id`: UUID of the `agent_runs` record
- `incident_id`, `organization_id`, `correlation_id`
- `incident_title`, `incident_description`
- `intent_category`: `auth | database | cache | network | deployment | rate_limit | unknown`
- `severity`: `critical | high | medium | low`
- `search_queries`: list of decomposed sub-queries
- `retrieved_docs`: list of reranked chunks with `doc_name`, `page`, `score`, `content`
- `log_findings`: structured log entries & error traces from `mcp-log-lookup`
- `historical_matches`: similar past incidents from `historical_incidents`
- `root_causes`: ranked hypotheses with supporting evidence & confidence
- `recommended_resolution`: step-by-step remediation plan
- `selected_tool`: `{mcp_server, tool_name, args, is_write_operation, risk_level}`
- `approval_request_id`, `approval_status`: `pending | approved | rejected | modification_requested`
- `execution_result`, `verification_passed`: bool
- `final_report`: structured markdown + JSON citations
- `iteration_count`, `max_iterations` (default 10), `errors`: list of non-fatal tool/LLM errors

## 3. Human-in-the-Loop (HITL) Interrupt & Resume Protocol
1. When `Tool Selection` selects any mutating tool (e.g., `create_ticket`, `update_ticket`, `assign_ticket`, or a simulated service restart), the graph routes to `Human Approval`.
2. The `Human Approval` node persists the current `IncidentAgentState` to `agent_checkpoints`, creates an `approval_requests` row with:
   - Proposed action & tool name
   - Reason & supporting evidence citations
   - Expected impact & risk level (`low | medium | high | critical`)
3. Execution **interrupts** and emits an SSE `APPROVAL_REQUIRED` event. The run status becomes `paused_approval`.
4. Only an authenticated **Admin** or **Incident Manager** in the same organization can call `POST /api/v1/approvals/{id}/decision`.
5. On `approve` (or `request_modification` with updated parameters), the API Gateway validates RBAC, records `approval_decisions`, and calls the Agent Orchestrator to resume from the saved checkpoint.
6. The `Tool Gateway` independently verifies that `approval_request_id` exists, belongs to the same `organization_id`, and has status `approved` before invoking the MCP server. The LLM cannot bypass this check.
