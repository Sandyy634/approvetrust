import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Search } from "lucide-react";
import { api } from "../api";

export default function AuditLog() {
  const [filter, setFilter] = useState("");
  const { data } = useQuery({
    queryKey: ["audit", filter],
    queryFn: async () => (await api.get(`/admin/audit${filter ? `?action=${filter}` : ""}`)).data.entries,
  });

  const entries = data ?? [];

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Audit log</h1>
        <p className="text-slate-500">Authentications, registrations, signatures, verifications and revocations.</p>
      </div>

      <div className="card p-4">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
          <input
            className="input pl-9"
            placeholder="Filter by action prefix (e.g. login, request, cert)"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          />
        </div>
      </div>

      <div className="card overflow-hidden">
        <table className="w-full">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="text-left font-medium px-4 py-2.5">When</th>
              <th className="text-left font-medium px-4 py-2.5">Actor</th>
              <th className="text-left font-medium px-4 py-2.5">Action</th>
              <th className="text-left font-medium px-4 py-2.5">Target</th>
              <th className="text-left font-medium px-4 py-2.5">Detail</th>
              <th className="text-left font-medium px-4 py-2.5">IP</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {entries.map((e: any) => (
              <tr key={e.id} className="hover:bg-slate-50">
                <td className="px-4 py-2.5 text-sm text-slate-700 whitespace-nowrap">
                  {new Date(e.timestamp).toLocaleString()}
                </td>
                <td className="px-4 py-2.5 text-sm text-slate-700">{e.actor?.username ?? "—"}</td>
                <td className="px-4 py-2.5 text-sm font-mono text-slate-800">{e.action}</td>
                <td className="px-4 py-2.5 text-sm text-slate-700">{e.target ?? "—"}</td>
                <td className="px-4 py-2.5 text-xs text-slate-500">{e.detail ?? "—"}</td>
                <td className="px-4 py-2.5 text-xs text-slate-500 font-mono">{e.ip ?? "—"}</td>
              </tr>
            ))}
            {!entries.length && (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-slate-500 text-sm">
                  No log entries.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
