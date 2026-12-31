# MCP Tool Gateway

Centralized tool execution gateway (Port `8003`) enforcing:
- Server-side allowlisting of MCP servers and tool names
- Mandatory `approval_request_id` verification (`status == 'approved'` + tenant match) for all write tools
- Read-only SQL validation before forwarding to `mcp-database-reader`
- Full audit logging in `tool_executions`
