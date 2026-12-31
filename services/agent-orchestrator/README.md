# Agent Orchestrator Service (LangGraph)

Stateful 14-node autonomous incident investigation agent (Port `8002`) with:
- Conditional LangGraph `StateGraph` and parallel investigation branches
- Durable PostgreSQL checkpoint persistence (`agent_checkpoints`)
- Human-in-the-Loop (HITL) interrupts before write tool execution
- Hybrid RAG + Cross-Encoder Reranking (`/internal/rag/search`)
- SSE live investigation event streaming
