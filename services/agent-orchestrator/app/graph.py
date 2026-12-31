"""LangGraph conditional StateGraph with HITL interrupt and checkpoint resume."""

from langgraph.graph import END, START, StateGraph

from app import nodes
from app.state import IncidentAgentState


def _route_after_tool_selection(state: IncidentAgentState) -> str:
    if state.get("approval_status") == "rejected":
        return "final_report_generation"
    if state.get("approval_status") == "approved":
        return "action_execution"
    selected = state.get("selected_tool")
    if selected and selected.get("is_write_operation"):
        return "human_approval"
    return "final_report_generation"


def _route_after_human_approval(state: IncidentAgentState) -> str:
    if state.get("paused_for_approval"):
        return END
    if state.get("approval_status") == "approved":
        return "action_execution"
    return "final_report_generation"


def _route_after_verification(state: IncidentAgentState) -> str:
    if state.get("verification_passed"):
        return "final_report_generation"
    if int(state.get("iteration_count", 0)) >= int(state.get("max_iterations", 10)):
        return "final_report_generation"
    return "final_report_generation"


def build_investigation_graph():
    """Construct and compile the 14-node LangGraph investigation workflow."""
    graph = StateGraph(IncidentAgentState)

    graph.add_node("incident_intake", nodes.incident_intake)
    graph.add_node("intent_classification", nodes.intent_classification)
    graph.add_node("severity_assessment", nodes.severity_assessment)
    graph.add_node("query_understanding", nodes.query_understanding)
    graph.add_node("knowledge_retrieval", nodes.knowledge_retrieval)
    graph.add_node("log_investigation", nodes.log_investigation)
    graph.add_node("historical_incident_search", nodes.historical_incident_search)
    graph.add_node("root_cause_analysis", nodes.root_cause_analysis)
    graph.add_node("resolution_recommendation", nodes.resolution_recommendation)
    graph.add_node("tool_selection", nodes.tool_selection)
    graph.add_node("human_approval", nodes.human_approval)
    graph.add_node("action_execution", nodes.action_execution)
    graph.add_node("verification", nodes.verification)
    graph.add_node("final_report_generation", nodes.final_report_generation)

    graph.add_edge(START, "incident_intake")
    graph.add_edge("incident_intake", "intent_classification")
    graph.add_edge("intent_classification", "severity_assessment")
    graph.add_edge("severity_assessment", "query_understanding")

    # Parallel investigation branches
    graph.add_edge("query_understanding", "knowledge_retrieval")
    graph.add_edge("query_understanding", "log_investigation")
    graph.add_edge("query_understanding", "historical_incident_search")

    graph.add_edge("knowledge_retrieval", "root_cause_analysis")
    graph.add_edge("log_investigation", "root_cause_analysis")
    graph.add_edge("historical_incident_search", "root_cause_analysis")

    graph.add_edge("root_cause_analysis", "resolution_recommendation")
    graph.add_edge("resolution_recommendation", "tool_selection")

    graph.add_conditional_edges(
        "tool_selection",
        _route_after_tool_selection,
        {
            "human_approval": "human_approval",
            "action_execution": "action_execution",
            "final_report_generation": "final_report_generation",
        },
    )
    graph.add_conditional_edges(
        "human_approval",
        _route_after_human_approval,
        {
            END: END,
            "action_execution": "action_execution",
            "final_report_generation": "final_report_generation",
        },
    )
    graph.add_edge("action_execution", "verification")
    graph.add_conditional_edges(
        "verification",
        _route_after_verification,
        {"final_report_generation": "final_report_generation"},
    )
    graph.add_edge("final_report_generation", END)

    return graph.compile()
