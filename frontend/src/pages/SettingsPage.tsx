import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../services/api";
import { UserProfile } from "../types";
import { useAuth } from "../context/AuthContext";
import { Badge, Card } from "../components/ui";

export const SettingsPage: React.FC = () => {
  const qc = useQueryClient();
  const { hasPermission } = useAuth();
  const isAdmin = hasPermission("user:manage");

  const { data: users = [] } = useQuery<UserProfile[]>({
    queryKey: ["users"],
    enabled: isAdmin,
    queryFn: async () => (await api.get("/users")).data,
  });

  const { data: llmSettings } = useQuery({
    queryKey: ["llm-settings"],
    enabled: isAdmin,
    queryFn: async () => (await api.get("/settings/llm-providers")).data,
  });

  const roleMutation = useMutation({
    mutationFn: async ({ userId, role }: { userId: string; role: string }) =>
      api.patch(`/users/${userId}/role`, { role_name: role }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["users"] }),
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Settings & Administration</h1>

      {llmSettings && (
        <Card className="space-y-3">
          <h2 className="text-sm font-semibold">LLM Provider Status</h2>
          <div className="text-xs text-slate-500">
            Primary: <strong>{llmSettings.primary_provider}</strong> | Mock Mode:{" "}
            <strong>{String(llmSettings.mock_llm_mode)}</strong>
          </div>
          <div className="flex flex-wrap gap-3">
            {Object.entries(llmSettings.providers).map(([name, info]: [string, any]) => (
              <Badge key={name} tone={info.configured ? "success" : "neutral"}>
                {name} ({info.model}) — {info.configured ? "Configured" : "Not Configured"}
              </Badge>
            ))}
          </div>
        </Card>
      )}

      {isAdmin ? (
        <Card className="overflow-x-auto">
          <h2 className="text-sm font-semibold mb-3">User & Role Management</h2>
          <table className="w-full text-sm text-left">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="py-2 pr-4">Name</th>
                <th className="py-2 pr-4">Email</th>
                <th className="py-2">Role</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="py-3 pr-4">{u.full_name}</td>
                  <td className="py-3 pr-4">{u.email}</td>
                  <td className="py-3">
                    <select
                      className="rounded border border-slate-300 dark:border-slate-700 bg-transparent px-2 py-1 text-xs"
                      value={u.roles[0] || "Viewer"}
                      onChange={(e) => roleMutation.mutate({ userId: u.id, role: e.target.value })}
                    >
                      <option value="Admin">Admin</option>
                      <option value="Incident Manager">Incident Manager</option>
                      <option value="Support Engineer">Support Engineer</option>
                      <option value="Viewer">Viewer</option>
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      ) : (
        <Card>
          <div className="text-sm text-slate-500">Admin privileges are required to manage users and LLM settings.</div>
        </Card>
      )}
    </div>
  );
};
