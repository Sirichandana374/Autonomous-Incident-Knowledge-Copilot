import React from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../services/api";
import { AgentRun } from "../types";
import { Badge, Card } from "../components/ui";

export const AgentHistoryPage: React.FC = () => {
  const { data: runs = [] } = useQuery<AgentRun[]>({
    queryKey: ["agent-runs"],
    queryFn: async () => (await api.get("/agent-runs")).data,
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Agent Execution History</h1>
      <Card className="overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
            <tr>
              <th className="py-2 pr-4">Run ID</th>
              <th className="py-2 pr-4">Incident ID</th>
              <th className="py-2 pr-4">Current Node</th>
              <th className="py-2 pr-4">Iterations</th>
              <th className="py-2 pr-4">Status</th>
              <th className="py-2">Started</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {runs.map((r) => (
              <tr key={r.id}>
                <td className="py-3 pr-4 font-mono text-xs">{r.id.slice(0, 8)}...</td>
                <td className="py-3 pr-4 font-mono text-xs">{r.incident_id.slice(0, 8)}...</td>
                <td className="py-3 pr-4">{r.current_node ?? "-"}</td>
                <td className="py-3 pr-4">{r.iteration_count}</td>
                <td className="py-3 pr-4">
                  <Badge tone={r.status === "completed" ? "success" : r.status === "failed" ? "danger" : "warning"}>
                    {r.status}
                  </Badge>
                </td>
                <td className="py-3 text-xs text-slate-500">{new Date(r.started_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
};
