export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  organization_id: string;
  roles: string[];
  permissions: string[];
}

export interface Incident {
  id: string;
  organization_id: string;
  title: string;
  description: string;
  severity: "critical" | "high" | "medium" | "low";
  status: string;
  category?: string | null;
  assigned_to?: string | null;
  external_ticket_id?: string | null;
  created_at: string;
  updated_at: string;
  resolved_at?: string | null;
}

export interface IncidentReport {
  id: string;
  incident_id: string;
  agent_run_id: string;
  root_cause: string;
  resolution_summary: string;
  evidence_citations: Array<{
    index: number;
    filename: string;
    page_number?: number | null;
    score: number;
  }>;
  confidence_score: number;
  report_markdown: string;
  created_at: string;
}

export interface ApprovalRequest {
  id: string;
  agent_run_id: string;
  incident_id: string;
  tool_name: string;
  mcp_server: string;
  proposed_action: string;
  tool_args: Record<string, unknown>;
  reason: string;
  evidence: Array<Record<string, unknown>>;
  expected_impact: string;
  risk_level: "low" | "medium" | "high" | "critical";
  status: string;
  created_at: string;
}

export interface DocumentItem {
  id: string;
  filename: string;
  content_type: string;
  file_size_bytes: number;
  version: number;
  status: string;
  doc_type: string;
  chunk_count: number;
  error_message?: string | null;
  indexed_at?: string | null;
  created_at: string;
}

export interface DocumentStats {
  total_documents: number;
  processing_documents: number;
  indexed_documents: number;
  failed_documents: number;
  last_ingestion_at?: string | null;
}

export interface AgentRun {
  id: string;
  incident_id: string;
  status: string;
  current_node?: string | null;
  iteration_count: number;
  error_message?: string | null;
  started_at: string;
  completed_at?: string | null;
}

export interface DashboardMetrics {
  total_incidents: number;
  open_incidents: number;
  resolved_incidents: number;
  critical_incidents: number;
  average_resolution_hours: number;
  agent_success_rate: number;
  document_count: number;
  recent_activity: Array<{
    id: string;
    action: string;
    resource_type: string;
    resource_id?: string;
    created_at: string;
  }>;
}
