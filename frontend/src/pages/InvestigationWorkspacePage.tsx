import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../services/api";
import { Incident, IncidentReport } from "../types";
import { Badge, Button, Card } from "../components/ui";

export const InvestigationWorkspacePage: React.FC = () => {
  const [params] = useSearchParams();
  const [selectedId, setSelectedId] = useState(params.get("incidentId") || "");
  const [events, setEvents] = useState<string[]>([]);

  const { data: incidents = [] } = useQuery<Incident[]>({
    queryKey: ["incidents-list"],
    queryFn: async () => (await api.get("/incidents")).data,
  });

  const { data: report, refetch: refetchReport } = useQuery<IncidentReport | null>({
    queryKey: ["incident-report", selectedId],
    enabled: Boolean(selectedId),
    queryFn: async () => {
      try {
        return (await api.get(`/incidents/${selectedId}/report`)).data;
      } catch {
        return null;
      }
    },
  });

  const investigateMutation = useMutation({
    mutationFn: async () => (await api.post(`/incidents/${selectedId}/investigate`)).data,
    onSuccess: (res) => {
      setEvents((prev) => [...prev, `Started agent run ${res.run_id} (${res.status})`]);
    },
  });

  useEffect(() => {
    if (!selectedId) return;
    const token = localStorage.getItem("access_token");
    if (!token) return;
    const es = new EventSource(`/api/v1/incidents/${selectedId}/stream`);
    es.onmessage = (e) => {
      setEvents((prev) => [...prev, e.data]);
      refetchReport();
    };
    es.onerror = () => es.close();
    return () => es.close();
  }, [selectedId, refetchReport]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-bold">AI Investigation Workspace</h1>
        <div className="flex gap-2">
          <select
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
          >
            <option value="">Select an Incident...</option>
            {incidents.map((i) => (
              <option key={i.id} value={i.id}>
                {i.title} ({i.severity})
              </option>
            ))}
          </select>
          <Button onClick={() => investigateMutation.mutate()} disabled={!selectedId}>
            Start Autonomous Investigation
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <h2 className="text-sm font-semibold mb-3">Live Agent Execution Stream</h2>
          <div className="space-y-2 text-xs font-mono bg-slate-950 text-emerald-400 p-4 rounded-lg min-h-[220px] max-h-80 overflow-y-auto">
            {events.length === 0 ? "Select an incident and start investigation to view live LangGraph progress." : events.map((ev, i) => <div key={i}>{ev}</div>)}
          </div>
        </Card>

        <Card>
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold">Root Cause & Citations</h2>
            {report && <Badge tone="info">Confidence: {Math.round(report.confidence_score * 100)}%</Badge>}
          </div>
          {report ? (
            <div className="space-y-3 text-sm">
              <div>
                <div className="text-xs font-semibold text-slate-500">Root Cause</div>
                <p className="mt-1">{report.root_cause}</p>
              </div>
              <div>
                <div className="text-xs font-semibold text-slate-500">Recommended Resolution</div>
                <p className="mt-1 whitespace-pre-line">{report.resolution_summary}</p>
              </div>
              <div>
                <div className="text-xs font-semibold text-slate-500">Citations ({report.evidence_citations.length})</div>
                <ul className="list-disc pl-5 text-xs mt-1 space-y-1">
                  {report.evidence_citations.map((c) => (
                    <li key={c.index}>
                      {c.filename} (p.{c.page_number ?? "n/a"}, score={c.score})
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          ) : (
            <div className="text-xs text-slate-500">No investigation report generated yet.</div>
          )}
        </Card>
      </div>
    </div>
  );
};
