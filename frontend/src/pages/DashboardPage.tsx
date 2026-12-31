import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../services/api";
import { DashboardMetrics } from "../types";
import { Card } from "../components/ui";

export const DashboardPage: React.FC = () => {
  const { data } = useQuery<DashboardMetrics>({
    queryKey: ["dashboard-metrics"],
    queryFn: async () => (await api.get("/dashboard/metrics")).data,
  });

  const kpis = [
    { label: "Total Incidents", value: data?.total_incidents ?? 0 },
    { label: "Open Incidents", value: data?.open_incidents ?? 0 },
    { label: "Resolved Incidents", value: data?.resolved_incidents ?? 0 },
    { label: "Critical Incidents", value: data?.critical_incidents ?? 0 },
    { label: "Avg Resolution (hrs)", value: data?.average_resolution_hours ?? 0 },
    { label: "Agent Success Rate", value: `${data?.agent_success_rate ?? 0}%` },
    { label: "Indexed Documents", value: data?.document_count ?? 0 },
  ];

  const chartData = [
    { name: "Open", count: data?.open_incidents ?? 0 },
    { name: "Resolved", count: data?.resolved_incidents ?? 0 },
    { name: "Critical", count: data?.critical_incidents ?? 0 },
  ];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Operations Dashboard</h1>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {kpis.map((k) => (
          <Card key={k.label}>
            <div className="text-xs text-slate-500">{k.label}</div>
            <div className="text-2xl font-bold mt-1">{k.value}</div>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <h2 className="text-sm font-semibold mb-4">Incident Breakdown</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <XAxis dataKey="name" />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" fill="#6366f1" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <h2 className="text-sm font-semibold mb-4">Recent Activity</h2>
          <div className="space-y-2.5 max-h-64 overflow-y-auto">
            {(data?.recent_activity ?? []).map((act) => (
              <div key={act.id} className="flex justify-between text-xs border-b border-slate-100 dark:border-slate-800 pb-2">
                <span className="font-medium">{act.action}</span>
                <span className="text-slate-500">{new Date(act.created_at).toLocaleString()}</span>
              </div>
            ))}
            {(!data?.recent_activity || data.recent_activity.length === 0) && (
              <div className="text-xs text-slate-500">No recent activity recorded yet.</div>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
};
