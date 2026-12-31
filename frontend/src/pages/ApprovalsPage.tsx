import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../services/api";
import { ApprovalRequest } from "../types";
import { useAuth } from "../context/AuthContext";
import { Badge, Button, Card } from "../components/ui";

export const ApprovalsPage: React.FC = () => {
  const qc = useQueryClient();
  const { hasPermission } = useAuth();
  const canDecide = hasPermission("approval:decide");

  const { data: approvals = [] } = useQuery<ApprovalRequest[]>({
    queryKey: ["approvals"],
    queryFn: async () => (await api.get("/approvals")).data,
  });

  const decideMutation = useMutation({
    mutationFn: async ({ id, decision }: { id: string; decision: "approve" | "reject" | "request_modification" }) =>
      (await api.post(`/approvals/${id}/decision`, { decision, comment: `Decided via UI (${decision})` })).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["approvals"] }),
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Human-in-the-Loop Approvals</h1>
      <div className="space-y-4">
        {approvals.map((req) => (
          <Card key={req.id} className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-semibold">{req.proposed_action}</div>
              <div className="flex gap-2">
                <Badge tone={req.risk_level === "critical" || req.risk_level === "high" ? "danger" : "warning"}>
                  Risk: {req.risk_level}
                </Badge>
                <Badge tone={req.status === "approved" ? "success" : req.status === "rejected" ? "danger" : "info"}>
                  {req.status}
                </Badge>
              </div>
            </div>
            <div className="text-xs text-slate-500">
              Incident: {req.incident_id} | Tool: <code>{req.mcp_server}.{req.tool_name}</code>
            </div>
            <div className="text-sm">
              <span className="font-medium">Reason:</span> {req.reason}
            </div>
            <div className="text-sm">
              <span className="font-medium">Expected Impact:</span> {req.expected_impact}
            </div>

            {req.status === "pending" && canDecide && (
              <div className="flex gap-2 pt-2">
                <Button onClick={() => decideMutation.mutate({ id: req.id, decision: "approve" })}>
                  Approve & Resume
                </Button>
                <Button variant="danger" onClick={() => decideMutation.mutate({ id: req.id, decision: "reject" })}>
                  Reject
                </Button>
                <Button variant="outline" onClick={() => decideMutation.mutate({ id: req.id, decision: "request_modification" })}>
                  Request Changes
                </Button>
              </div>
            )}
          </Card>
        ))}
        {approvals.length === 0 && (
          <Card>
            <div className="text-sm text-slate-500">No approval requests in queue.</div>
          </Card>
        )}
      </div>
    </div>
  );
};
