import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { api } from "../services/api";
import { Incident } from "../types";
import { Badge, Button, Card } from "../components/ui";

export const IncidentsPage: React.FC = () => {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [severity, setSeverity] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [newSeverity, setNewSeverity] = useState("high");

  const { data: incidents = [] } = useQuery<Incident[]>({
    queryKey: ["incidents", search, severity],
    queryFn: async () =>
      (await api.get("/incidents", { params: { q: search || undefined, severity: severity || undefined } })).data,
  });

  const createMutation = useMutation({
    mutationFn: async () =>
      (await api.post("/incidents", { title, description, severity: newSeverity })).data,
    onSuccess: () => {
      setTitle("");
      setDescription("");
      qc.invalidateQueries({ queryKey: ["incidents"] });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-bold">Incident Management</h1>
        <div className="flex gap-2">
          <input
            placeholder="Search incidents..."
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
          >
            <option value="">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>
      </div>

      <Card>
        <h2 className="text-sm font-semibold mb-3">Report New Incident</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <input
            placeholder="Incident title (e.g., Login API HTTP 500)"
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
          <input
            placeholder="Detailed symptoms..."
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <div className="flex gap-2">
            <select
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
              value={newSeverity}
              onChange={(e) => setNewSeverity(e.target.value)}
            >
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
            <Button onClick={() => createMutation.mutate()} disabled={!title || !description}>
              Create
            </Button>
          </div>
        </div>
      </Card>

      <Card className="overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
            <tr>
              <th className="py-2 pr-4">Title</th>
              <th className="py-2 pr-4">Severity</th>
              <th className="py-2 pr-4">Status</th>
              <th className="py-2 pr-4">Created</th>
              <th className="py-2">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {incidents.map((inc) => (
              <tr key={inc.id}>
                <td className="py-3 pr-4 font-medium">{inc.title}</td>
                <td className="py-3 pr-4">
                  <Badge tone={inc.severity === "critical" ? "danger" : inc.severity === "high" ? "warning" : "info"}>
                    {inc.severity}
                  </Badge>
                </td>
                <td className="py-3 pr-4">{inc.status}</td>
                <td className="py-3 pr-4 text-xs text-slate-500">
                  {new Date(inc.created_at).toLocaleString()}
                </td>
                <td className="py-3">
                  <Button variant="outline" onClick={() => navigate(`/investigate?incidentId=${inc.id}`)}>
                    Investigate
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
};
