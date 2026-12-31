import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../services/api";
import { DocumentItem, DocumentStats } from "../types";
import { useAuth } from "../context/AuthContext";
import { Badge, Button, Card } from "../components/ui";

export const KnowledgeBasePage: React.FC = () => {
  const qc = useQueryClient();
  const { hasPermission } = useAuth();
  const [file, setFile] = useState<File | null>(null);
  const [docType, setDocType] = useState("runbook");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<any[]>([]);

  const { data: stats } = useQuery<DocumentStats>({
    queryKey: ["doc-stats"],
    queryFn: async () => (await api.get("/documents/stats")).data,
  });

  const { data: docs = [] } = useQuery<DocumentItem[]>({
    queryKey: ["documents"],
    queryFn: async () => (await api.get("/documents")).data,
  });

  const uploadMutation = useMutation({
    mutationFn: async () => {
      if (!file) return;
      const fd = new FormData();
      fd.append("file", file);
      fd.append("doc_type", docType);
      return (await api.post("/documents/upload", fd, { headers: { "Content-Type": "multipart/form-data" } })).data;
    },
    onSuccess: () => {
      setFile(null);
      qc.invalidateQueries({ queryKey: ["documents"] });
      qc.invalidateQueries({ queryKey: ["doc-stats"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: async (id: string) => api.delete(`/documents/${id}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["documents"] });
      qc.invalidateQueries({ queryKey: ["doc-stats"] });
    },
  });

  const runSearch = async () => {
    if (!searchQuery.trim()) return;
    const res = await api.post("/documents/search", { query: searchQuery, top_k: 5 });
    setSearchResults(res.data.results || []);
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Knowledge Base & Ingestion</h1>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Card><div className="text-xs text-slate-500">Total Docs</div><div className="text-2xl font-bold">{stats?.total_documents ?? 0}</div></Card>
        <Card><div className="text-xs text-slate-500">Processing</div><div className="text-2xl font-bold">{stats?.processing_documents ?? 0}</div></Card>
        <Card><div className="text-xs text-slate-500">Indexed</div><div className="text-2xl font-bold text-emerald-500">{stats?.indexed_documents ?? 0}</div></Card>
        <Card><div className="text-xs text-slate-500">Failed</div><div className="text-2xl font-bold text-rose-500">{stats?.failed_documents ?? 0}</div></Card>
      </div>

      {hasPermission("doc:upload") && (
        <Card className="flex flex-wrap items-center gap-3">
          <input type="file" onChange={(e) => setFile(e.target.files?.[0] || null)} className="text-sm" />
          <select
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
            value={docType}
            onChange={(e) => setDocType(e.target.value)}
          >
            <option value="runbook">Runbook</option>
            <option value="api_doc">API Doc</option>
            <option value="postmortem">Postmortem</option>
          </select>
          <Button onClick={() => uploadMutation.mutate()} disabled={!file}>
            Upload & Index
          </Button>
        </Card>
      )}

      <Card className="space-y-3">
        <div className="flex gap-2">
          <input
            placeholder="Hybrid RAG search across runbooks & API docs..."
            className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          <Button onClick={runSearch}>Search</Button>
        </div>
        {searchResults.map((r, i) => (
          <div key={i} className="p-3 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs space-y-1">
            <div className="font-semibold">{r.filename} (p.{r.page_number ?? "n/a"}, score={r.score})</div>
            <div>{r.content}</div>
          </div>
        ))}
      </Card>

      <Card className="overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
            <tr>
              <th className="py-2 pr-4">Filename</th>
              <th className="py-2 pr-4">Type</th>
              <th className="py-2 pr-4">Version</th>
              <th className="py-2 pr-4">Chunks</th>
              <th className="py-2 pr-4">Status</th>
              <th className="py-2">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {docs.map((d) => (
              <tr key={d.id}>
                <td className="py-3 pr-4 font-medium">{d.filename}</td>
                <td className="py-3 pr-4">{d.doc_type}</td>
                <td className="py-3 pr-4">v{d.version}</td>
                <td className="py-3 pr-4">{d.chunk_count}</td>
                <td className="py-3 pr-4">
                  <Badge tone={d.status === "indexed" ? "success" : d.status === "failed" ? "danger" : "warning"}>
                    {d.status}
                  </Badge>
                </td>
                <td className="py-3">
                  {hasPermission("doc:delete") && (
                    <Button variant="danger" onClick={() => deleteMutation.mutate(d.id)}>
                      Delete
                    </Button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
};
